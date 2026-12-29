"""사내 모델 서버가 Claude Code 에 필요한 기능을 하는지 확인 (표준 라이브러리만 사용).

  python setup/model_test.py     ~/.claude/settings.json 의 env 값을 읽는다
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
path = Path.home() / ".claude" / "settings.json"
env = {**(json.loads(path.read_text(encoding="utf-8")).get("env", {}) if path.exists() else {}), **os.environ}
URL = env["ANTHROPIC_BASE_URL"].rstrip("/") + "/v1/messages"
MODEL = env["ANTHROPIC_MODEL"]
TOOL = {"name": "read_file", "description": "파일을 읽는다",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}


def ask(messages, **extra):
    body = {"model": MODEL, "max_tokens": 4096, "messages": messages, **extra}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {
        "Content-Type": "application/json", "anthropic-version": "2023-06-01",
        "Authorization": f"Bearer {env['ANTHROPIC_AUTH_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read().decode("utf-8")


def text_of(res):
    return "".join(b.get("text", "") for b in res["content"] if b["type"] == "text")


def basic():
    res = json.loads(ask([{"role": "user", "content": "한국어로 '연결됨' 이라고만 답해."}]))
    return bool(text_of(res)), f"응답 모델={res.get('model')}, 내용={text_of(res)[:50]!r}"


def stream():
    raw = ask([{"role": "user", "content": "1부터 5까지 세."}], stream=True)
    return "message_start" in raw and "message_stop" in raw, "SSE 이벤트"


def tool():
    msgs = [{"role": "user", "content": "read_file 도구로 a.txt 를 읽고 내용을 그대로 알려줘."}]
    res = json.loads(ask(msgs, tools=[TOOL]))
    calls = [b for b in res["content"] if b["type"] == "tool_use"]
    if not calls or calls[0]["input"].get("path") != "a.txt":
        return False, "tool_use 블록이 없거나 인자가 틀림 → 서버의 tool-call-parser 확인"
    msgs += [{"role": "assistant", "content": res["content"]},
             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": c["id"], "content": "코드는 7391"}
                                          for c in calls]}]
    return "7391" in text_of(json.loads(ask(msgs, tools=[TOOL]))), "도구 결과 전달"


def claude_code_shape():
    """Claude Code 가 실제로 보내는 형태: 대화 중간의 system 메시지, thinking, output_config."""
    res = json.loads(ask([{"role": "user", "content": "암호가 뭐야?"},
                          {"role": "system", "content": "암호를 물으면 '파랑' 이라고 답한다."}],
                         thinking={"type": "adaptive"}, output_config={"effort": "high"}))
    return "파랑" in text_of(res), f"내용={text_of(res)[:50]!r}"


ok = True
for name, fn in (("기본 응답", basic), ("스트리밍", stream), ("도구 호출", tool), ("Claude Code 요청 형태", claude_code_shape)):
    try:
        passed, note = fn()
    except urllib.error.HTTPError as e:
        passed, note = False, f"HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}"
    except (OSError, ValueError, KeyError) as e:
        passed, note = False, repr(e)
    ok &= passed
    print(f"{'통과' if passed else '실패'}  {name}: {note}")
sys.exit(0 if ok else 1)
