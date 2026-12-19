#!/usr/bin/env python3
"""생성기 결과(gen_cds.py + gen_ui.py)를 Z5U 에 배포하고 한 번에 활성화한다.

  python tools/spec-gen/deploy_gen.py <out 폴더> --package ZCIH_GSCM_BOM [--obsolete-prefix ZI_CIH_GG]

  - <out>/*.ddls.asddls  → DDLS (I 레벨 뷰, 집계 뷰)
  - <out>/ui/*.ddls.asddls, *.ddlx.asddlxs → 소비 뷰 + DDLX
  - 전부 저장 후 한 번에 활성화 (의존 순서는 ADT 가 정함). 오류 수로 종료 코드.
  - --obsolete-prefix: 이 접두어로 시작하는 패키지 안 DDLS 중 이번 생성에 없는 것(설계 변경으로 사라진 레벨)을 삭제
"""
import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "adt"))
from adt_deploy import Adt, HOST  # noqa: E402


def label(src, name):
    m = re.search(r"@EndUserText\.label:\s*'([^']*)'", src)
    return (m.group(1) if m else name)[:60]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--package", required=True)
    ap.add_argument("--obsolete-prefix")
    a = ap.parse_args()
    m = json.load(open(os.path.join(a.out, "manifest.json"), encoding="utf-8"))
    adt = Adt()
    try:
        run(a, m, adt)
    finally:
        adt.close()


def run(a, m, adt):
    objs = []
    for n in m["views"]:
        src = open(os.path.join(a.out, n.lower() + ".ddls.asddls"), encoding="utf-8").read()
        adt.deploy("ddls", n, label(src, n), a.package, src)
        objs.append(("ddls", n))
    for f in sorted(glob.glob(os.path.join(a.out, "ui", "*.ddls.asddls"))):
        n = os.path.basename(f).split(".")[0].upper()
        src = open(f, encoding="utf-8").read()
        adt.deploy("ddls", n, label(src, n), a.package, src)
        objs.append(("ddls", n))
    for f in sorted(glob.glob(os.path.join(a.out, "ui", "*.ddlx.asddlxs"))):
        n = os.path.basename(f).split(".")[0].upper()
        adt.deploy("ddlx", n, f"UI {n}"[:60], a.package, open(f, encoding="utf-8").read())
        objs.append(("ddlx", n))
    # 컬럼이 레벨 사이를 옮겨 가면(설계서 변경) 한 번의 일괄 활성화가 "inconsistent in active version" 으로
    # 실패할 수 있다 — 일부가 활성화된 뒤 다시 하면 풀린다 (v1.4 실측: 1차 오류 88 → 2차 0)
    for attempt in range(1, 4):
        msgs = adt.activate(objs)
        err = sum(1 for x in msgs if x[0] == "E")
        print(f"activation pass {attempt}: errors {err}")
        if not err:
            break
    for x in msgs:
        print(x)
    print(f"deployed {len(objs)} objects, activation errors {err}")
    if a.obsolete_prefix and err == 0:
        keep = {n.upper() for n in m["views"]}
        r = adt.s.get(f"{HOST}/sap/bc/adt/repository/informationsystem/search",
                      params={"operation": "quickSearch", "query": a.obsolete_prefix + "*", "maxResults": "500",
                              "objectType": "DDLS/DF"})
        # quickSearch 결과에는 패키지가 없음 → 남는 후보만 객체 메타데이터로 패키지 확인 (v1.4: 예전엔 한 번도 안 지워졌음)
        for name in re.findall(r'adtcore:name="([^"]+)"', r.text):
            if name.upper() in keep:
                continue
            meta = adt.s.get(HOST + adt.uri("ddls", name), headers={"Accept": "application/vnd.sap.adt.ddlSource+xml"}).text
            pkg = re.search(r'<adtcore:packageRef [^>]*adtcore:name="([^"]+)"', meta)
            if pkg and pkg.group(1) == a.package:
                print("delete obsolete", name, adt.delete("ddls", name))
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
