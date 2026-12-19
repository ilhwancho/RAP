#!/usr/bin/env python3
"""실데이터 grain 검사: 설계서가 선언한 테이블 grain(키 컬럼)이 시스템의 최종 뷰에서 정말 유일한가.

설계서 검사기(check_spec.py)는 경로의 N:1 을 '선언'으로 믿는다 (UNIQUE_BY_RULE = 업무 규칙상 1건).
그 업무 규칙이 실데이터에서 깨지면 행이 조용히 중복된다 (GSCM BOM v1.4 UAT F4: 최신본 2건 → 역방향 행 중복).
이 도구는 그 가정을 운영 데이터로 감시한다 — UAT·정기 점검용.

  python3 tools/spec-gen/grain_check.py spec.json --manifest manifest.json [--report out.md]

중복이 있으면 테이블별로 중복 키 예시와, 원인 후보(그 테이블에서 출발하는 N:1 UNIQUE_BY_RULE 경로)를 보여 주고 exit 1.
ADT freestyle SQL 은 결과 컬럼명 28자 제한이 있어 긴 이름의 키는 GROUP BY 에만 쓰고 출력하지 않는다.
"""
import tobe_map
import argparse, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "adt"))
from adt_login import HOST, csrf_token, login  # noqa: E402


def sql(s, q, rows=1000):
    r = s.post(f"{HOST}/sap/bc/adt/datapreview/freestyle", params={"rowNumber": rows},
               headers={"Accept": "application/xml, application/vnd.sap.adt.datapreview.table.v1+xml",
                        "Content-Type": "text/plain"}, data=q.encode())
    if r.status_code != 200:
        raise RuntimeError(re.sub(r"<[^>]+>", " ", r.text)[:400])
    cols = re.findall(r"<dataPreview:columns>(.*?)</dataPreview:columns>", r.text, re.S)
    data = [re.findall(r"<dataPreview:data>(.*?)</dataPreview:data>", c, re.S) for c in cols]
    names = [re.search(r'dataPreview:name="([^"]+)"', c).group(1) for c in cols]
    return names, list(zip(*data)) if data else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    spec = tobe_map.load(a.spec)
    m = json.load(open(a.manifest, encoding="utf-8"))
    sh = spec["sheets"]
    s = login()
    s.headers["x-csrf-token"] = csrf_token(s)
    L, bad = ["# 실데이터 grain 검사", "", "| 테이블 | 뷰 | grain | 전체 행 | 중복 키 | 원인 후보 (N:1 UNIQUE_BY_RULE) |", "|---|---|---|---|---|---|"], 0
    detail = []
    for t, view in m["finals"].items():
        keys = [r["column"] for r in sh["5_컬럼"] if r["table_id"] == t and r.get("key_flag") == "Y"]
        els = [m["elements"][f"{t}.{k}"] for k in keys]
        shown = [e for e in els if len(e) <= 28] or els[:1]
        _, tot = sql(s, f"SELECT COUNT(*) AS n FROM {view}")
        q = (f"SELECT {', '.join(shown)}, COUNT(*) AS n FROM {view}\nGROUP BY {', '.join(els)}\nHAVING COUNT(*) > 1")
        names, dup = sql(s, q)
        base = next(r["base_alias"] for r in sh["3_테이블"] if r["table_id"] == t)
        # 경로 출발점은 테이블 ID 또는 기준 소스 별칭 (예: T03 의 _T03Hdr 는 SD 에서 출발)
        suspects = [p["path_id"] for p in sh["4_경로"]
                    if p.get("from") in (t, base) and p.get("cardinality") == "N:1" and p.get("multi_match") == "UNIQUE_BY_RULE"]
        L.append(f"| {t} | {view} | {', '.join(keys)} | {tot[0][0].strip() if tot else '?'} | "
                 f"{'**' + str(len(dup)) + '**' if dup else 0} | {', '.join(suspects) or '-'} |")
        if dup:
            bad += 1
            detail += ["", f"## {t} 중복 예시 (최대 10)", "", "| " + " | ".join(names) + " |", "|" + "---|" * len(names)]
            detail += ["| " + " | ".join(x.strip() for x in r) + " |" for r in dup[:10]]
    L += detail
    L += ["", f"결과: {'FAIL — 설계서의 유일성 가정이 실데이터에서 깨짐' if bad else 'PASS'}"]
    out = "\n".join(L) + "\n"
    print(out)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(out)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
