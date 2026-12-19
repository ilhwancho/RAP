#!/usr/bin/env python3
"""돌연변이 테스트: 생성 테스트가 실제로 실수를 잡는지 증명한다.

mutants.json 의 각 항목 = 일부러 넣는 '그럴듯한 개발 실수' (뷰 소스의 old → new 치환 1개).
돌연변이마다: 뷰 소스 바꿔 활성화 → ABAP Unit 실행 → 실패가 나와야 DETECTED → 원래 소스로 복구.
하나라도 NOT DETECTED 면 exit 1 (테스트 생성기가 놓치는 유형 → gen_aunit.py 보완 대상).

  python3 tools/spec-gen/mutation.py docs/projects/gscm-bom/mutants.json \\
      --src ABAP/ZCIH_GSCM_BOM/generated --test-class ZCL_CIH_GSBOM_SPEC_UT --report out.md
복구는 finally 로 항상 수행하고, 마지막에 원본 상태에서 테스트를 한 번 더 돌려 전부 통과하는지 확인한다.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "adt"))
from adt_deploy import Adt  # noqa: E402


def put(a, v, src):
    a.write("ddls", v, src)
    err = [m for t, m in a.activate([("ddls", v)]) if t in "EA"]
    if err:
        raise RuntimeError(f"{v} 활성화 실패: {err[:2]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mutants")
    ap.add_argument("--src", required=True, help="원본 뷰 소스 폴더 (<view>.ddls.asddls)")
    ap.add_argument("--test-class", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    ms = json.load(open(a.mutants, encoding="utf-8"))
    res = []
    with Adt() as adt:
        for m in ms:
            v = m["view"].lower()
            src = open(os.path.join(a.src, v + ".ddls.asddls"), encoding="utf-8").read()
            if src.count(m["old"]) != 1:
                sys.exit(f"{m['id']}: old 문자열이 {v} 에 정확히 1번 있어야 함")
            try:
                put(adt, v, src.replace(m["old"], m["new"]))
                _, al = adt.aunit(a.test_class)
            finally:
                put(adt, v, src)
            fails = [t for t, _ in al]
            res.append((m, fails))
            print(m["id"], "DETECTED" if fails else "NOT DETECTED", fails[:3])
        _, al = adt.aunit(a.test_class)
        print("원본 복구 후 테스트:", "PASS" if not al else f"FAIL {al[:2]}")
    missed = [m["id"] for m, f in res if not f]
    if a.report:
        L = [f"# 돌연변이 테스트 — {len(res) - len(missed)}/{len(res)} 검출", "",
             "| ID | 뷰 | 넣은 실수 | 결과 | 잡은 테스트 |", "|---|---|---|---|---|"]
        L += [f"| {m['id']} | {m['view']} | {m['why']} | {'검출' if f else '**놓침**'} | {', '.join(f[:2])} |" for m, f in res]
        L += ["", f"원본 복구 후 테스트: {'PASS' if not al else 'FAIL'}"]
        open(a.report, "w", encoding="utf-8").write("\n".join(L) + "\n")
    sys.exit(1 if missed or al else 0)


if __name__ == "__main__":
    main()
