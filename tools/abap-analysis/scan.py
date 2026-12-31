"""ABAP 소스에서 사실(테이블·함수·클래스·화면 요소)만 정규식으로 뽑는다. AI 분석의 누락 검사 기준.

사용법: python tools/abap-analysis/scan.py <소스 폴더>
"""
import json
import os
import re
import sys

RULES = [
    # (종류, 정규식, CRUD)
    ("table", r"\b(?:FROM|JOIN)\s+([a-z/]\w[\w/]*)", "R"),
    ("table", r"^\s*INSERT\s+(?:INTO\s+)?([a-z/]\w[\w/]*)\s+(?:FROM|VALUES)\b", "C"),
    ("table", r"^\s*UPDATE\s+([a-z/]\w[\w/]*)\s+(?:SET|FROM)\b", "U"),
    ("table", r"^\s*MODIFY\s+([a-z/]\w[\w/]*)\s+FROM\b", "CU"),
    ("table", r"^\s*DELETE\s+(?:FROM\s+)?([a-z/]\w[\w/]*)\s+(?:FROM|WHERE)\b", "D"),
    ("function", r"\bCALL\s+FUNCTION\s+'([^']+)'", ""),
    ("class", r"\b((?:cl|zcl|ycl)_\w+)\s*(?:=>|->)", ""),
    ("transaction", r"\bCALL\s+TRANSACTION\s+'([^']+)'", ""),
    ("submit", r"\bSUBMIT\s+(\w+)", ""),
    ("authority", r"\bAUTHORITY-CHECK\s+OBJECT\s+'([^']+)'", ""),
    ("screen", r"\bCALL\s+SCREEN\s+'?(\d+)", ""),
    ("status", r"\bSET\s+PF-STATUS\s+'([^']+)'", ""),
    ("commit", r"\b(COMMIT\s+WORK|ROLLBACK\s+WORK)\b", ""),
]


def load(src):
    """{파일 키: 줄 목록}. 키는 파일명에서 첫 '.' 앞부분(대문자)."""
    return {f.split(".")[0].upper(): open(os.path.join(src, f), encoding="utf-8").read().splitlines()
            for f in sorted(os.listdir(src)) if f.endswith((".abap", ".txt"))}


def statements(lines):
    """주석을 지우고 (시작 줄, 문장) 단위로 자른다. 문자열 안의 마침표는 무시."""
    buf, start = "", None
    for no, raw in enumerate(lines, 1):
        if raw.startswith("*"):
            continue
        for part in re.findall(r"'(?:[^']|'')*'|`[^`]*`|\".*$|\.(?=\s|$)|.", raw):
            if part.startswith('"'):
                break
            if part == ".":
                yield start or no, buf.strip()
                buf, start = "", None
                continue
            if start is None and part.strip():
                start = no
            buf += part
        buf += " "


def scan(files):
    facts, itabs = {}, set()
    allst = [(f, no, st) for f, ls in files.items() for no, st in statements(ls)]
    for _, _, st in allst:                      # 내부 테이블·구조 이름은 DB 테이블이 아니다
        if re.match(r"(?:DATA|TYPES|STATICS|CONSTANTS|TABLES)\b", st, re.I) and not re.match(r"TABLES", st, re.I):
            itabs |= {n.lower() for n in re.findall(r"(?:^\w+\s*:?|,)\s*(\w+)", st)}
    for f, no, st in allst:
        for kind, rx, crud in RULES:
            if kind == "table" and crud == "R" and not re.match(r"SELECT|OPEN\s+CURSOR|WITH", st, re.I):
                continue
            for name in re.findall(rx, st, re.I):
                if kind == "table" and (name.lower() in itabs or name.lower() in ("table", "adjacent", "lines")):
                    continue
                x = facts.setdefault((kind, re.sub(r"\s+", " ", name.upper())), {"crud": set(), "refs": []})
                x["crud"] |= set(crud)
                x["refs"].append(f"{f}:{no}")
    return [{"kind": k, "name": n, "crud": "".join(c for c in "CRUD" if c in v["crud"]),
             "refs": sorted(set(v["refs"]))} for (k, n), v in sorted(facts.items())]


if __name__ == "__main__":
    for x in scan(load(sys.argv[1])):
        print(json.dumps(x, ensure_ascii=False))
