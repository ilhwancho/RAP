"""Claude Code 훅: start | guard | edited | stop. 입력은 stdin JSON."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "adt"))
import adt  # noqa: E402

MAX_BLOCKS = 3
WRITE = re.compile(r"python tools/adt/adt\.py (deploy --tr [A-Z0-9]{3}K\d{6}|create --tr [A-Z0-9]{3}K\d{6} --package \w+)( src/[\w#.]+)+")


def src_files():
    return {p.name: p for p in sorted(adt.SRC.glob("*")) if any(p.name.lower().endswith(e) for e in adt.KINDS)}


def hashes():
    return {n: adt.digest(p.read_text(encoding="utf-8")) for n, p in src_files().items()}


def run_check(paths):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "adt" / "adt.py"), "check", *map(str, paths)],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()[-4000:]


def block(message):
    print(message, file=sys.stderr)
    return 2


def say(message):
    print(json.dumps({"systemMessage": message}, ensure_ascii=False))
    return 0


def session_state(data):
    name = "session-" + re.sub(r"\W", "_", str(data.get("session_id", "unknown"))) + ".json"
    return name, adt.load_state(name)


def start(data):
    """세션 시작 시점의 src/ 를 기억한다. 재개한 세션이면 처음 기록을 유지."""
    name, st = session_state(data)
    if not st:
        adt.save_state(name, {"start": hashes(), "blocks": 0})
    return 0


def guard(data):
    """실수 방지용. 우회를 완전히 막는 보안 경계는 SAP 권한과 방화벽이다."""
    cmd = str(data.get("tool_input", {}).get("command", ""))
    low = cmd.lower().replace("\\", "/")
    if "sap/bc/" in low or "sap/opu/" in low:
        return block("SAP 를 직접 호출하지 마세요. tools/adt/adt.py 를 사용하세요.")
    if ".harness" in low or "adt_password" in low or "adt_user" in low:
        return block("하네스 설정·검증 기록·계정 정보는 다룰 수 없습니다.")
    if "adt.py" in low and re.search(r"\b(deploy|create)\b", low) and not WRITE.fullmatch(cmd.strip()):
        return block("이 형식만 됩니다. 한 명령만 단독으로 실행하세요:\n"
                     "python tools/adt/adt.py create --tr DEVK900123 --package ZCIH_SD src/파일 ...\n"
                     "python tools/adt/adt.py deploy --tr DEVK900123 src/파일 ...")
    return 0


def edited(data):
    path = Path(str(data.get("tool_input", {}).get("file_path", "")))
    if path.name not in src_files() or path.resolve().parent != adt.SRC.resolve():
        return 0
    code, out = run_check([path])
    if code == 1:
        return block("문법 체크 실패. 수정하세요. 아직 배포하지 않은 다른 객체를 참조해서 난 오류라면 "
                     f"고치지 말고 그 객체와 함께 deploy 하세요.\n{out}")
    if code == 2:
        return block(f"문법 체크를 실행하지 못했습니다. 통과로 간주하지 말고 사용자에게 알리세요.\n{out}")
    return 0


def stop(data):
    name, st = session_state(data)
    if not st:
        return say("⚠️ 세션 시작 기록이 없어 자동 검증을 하지 못했습니다.")
    now = hashes()
    changed = [n for n, h in now.items() if st["start"].get(n) != h]
    if not changed:
        return 0

    def record(n):
        rec = adt.load_state("verified.json").get(n.lower(), {})
        return rec if rec.get("hash") == now[n] else {}

    problem = ""
    todo = [n for n in changed if not record(n).get("check")]
    if todo:
        code, out = run_check([src_files()[n] for n in todo])
        if code == 2:
            return say(f"⚠️ 검증 안 됨: SAP 체크를 실행하지 못했습니다.\n{out}")
        if code == 1:
            problem = f"문법 체크를 통과하지 못했습니다.\n{out}"
    failed = [n for n in changed if record(n).get("deploy") is False]
    if not problem and failed:
        problem = f"배포 후 활성화·Unit·ATC 를 통과하지 못했습니다: {', '.join(failed)}"
    if problem:
        st["blocks"] += 1
        if st["blocks"] > MAX_BLOCKS:
            st["blocks"] = 0
            adt.save_state(name, st)
            return say(f"⛔ {MAX_BLOCKS}회 재시도 후에도 실패해 중단했습니다. 사람이 확인하세요.\n{problem}")
        adt.save_state(name, st)
        return block(f"아직 완료가 아닙니다 ({st['blocks']}/{MAX_BLOCKS}). {problem}")
    st["blocks"] = 0
    adt.save_state(name, st)
    waiting = [n for n in changed if not record(n).get("deploy")]
    if waiting:
        return say(f"문법 체크만 통과, 미배포(Unit·ATC 안 함): {', '.join(waiting)}")
    return say("✅ 문법·활성화·Unit·ATC 통과")


if __name__ == "__main__":
    for s in (sys.stdin, sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    action = {"start": start, "guard": guard, "edited": edited, "stop": stop}[sys.argv[1]]
    sys.exit(action(json.load(sys.stdin)))
