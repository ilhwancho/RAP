#!/usr/bin/env python3
"""왕복 검증: Z5U 에 활성화된 소비 뷰(ZC_) + DDLX 가 설계서와 같은지 비교한다.

생성기로 만들었든 손으로 고쳤든 상관없이 "시스템이 지금 설계서대로인가" 만 본다.
누가 시스템에서 직접 고쳤거나(드리프트), 설계서만 고치고 재생성을 안 했으면 FAIL.

  python tools/spec-gen/roundtrip.py spec.json [--manifest manifest.json] [--report rt.md]

검사 (ID | 수준):
  RT01 E  설계서 테이블의 tobe_entity 가 시스템에 없음
  RT02 E  설계서 컬럼의 tobe_element 가 뷰에 없음
  RT03 E  뷰에 설계서에 없는 요소가 있음 (association 제외)
  RT04 E  key 여부가 설계서 key_flag 와 다름
  RT05 W  @EndUserText.label 이 설계서 label 과 다름
  RT06 E  수량·금액 참조 요소가 설계서 ref_column 과 다름
  RT07 E  @UI.lineItem 유무·position 이 설계서 placement/position 과 다름
  RT08 E  criticality 가 설계서 CRITICALITY 컬럼과 다름
  RT09 E  @UI.fieldGroup qualifier 가 설계서 op_section 과 다름
  RT10 E  @UI.selectionField 유무가 6_선택필드와 다름
  RT11 E  @UI.facet 섹션 ID 집합이 7_OP레이아웃과 다름
  RT12 E  NAVIGATION 업무규칙 주석이 요소에 없음
  RT13 W  select from 대상이 생성기 최종 뷰가 아님 (--manifest 줄 때)
  RT14 E  요소의 ABAP 타입 종류가 설계서 data_type 과 다름 (데이터 미리보기 메타데이터: C/N/D/P/I …)
          — H5 에서 STLKN·STPOZ 를 CHAR 로 적었는데 실제 NUMC 인 것을 아무 검사도 못 잡은 데서 추가
"""
import tobe_map
import argparse, json, re, sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "adt"))


def fetch(s, host, kind, name):
    r = s.get(f"{host}/sap/bc/adt/ddic/{kind}/sources/{name.lower()}/source/main", headers={"Accept": "text/plain"})
    return r.text if r.status_code == 200 else None


def strip_comments(src):
    return re.sub(r"//[^\n]*", "", src)


def parse_body(src):
    """{ ... } 안을 요소 단위로: [(name, is_key, [annotation text...])]. association 줄은 따로."""
    src = strip_comments(src)
    head, _, body = src.partition("{")
    body = body.rsplit("}", 1)[0]
    elems, ann, buf = [], [], ""
    for raw in body.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if buf or line.startswith("@"):
            buf += " " + line
            # 괄호 균형이 맞으면 주석 하나 끝
            if buf.count("[") == buf.count("]") and buf.count("{") == buf.count("}"):
                ann.append(buf.strip()); buf = ""
            continue
        m = re.match(r"^(key\s+)?([A-Za-z_][\w.]*)(?:\s+as\s+(\w+))?\s*[,;]?\s*$", line, re.I)
        if m:
            name = m.group(3) or m.group(2).split(".")[-1]
            elems.append((name, bool(m.group(1)), ann)); ann = []
    return head, elems


KIND = {"CHAR": {"C"}, "UNIT": {"C"}, "CUKY": {"C"}, "LANG": {"C"}, "NUMC": {"N"}, "DATS": {"D"}, "TIMS": {"T"},
        "INT": {"I", "b", "s", "8"}, "QUAN": {"P"}, "CURR": {"P"}, "DEC": {"P"}}


def col_kinds(s, host, ent):
    r = s.post(f"{host}/sap/bc/adt/datapreview/freestyle", params={"rowNumber": 1},
               headers={"Accept": "application/xml, application/vnd.sap.adt.datapreview.table.v1+xml",
                        "Content-Type": "text/plain"}, data=f"SELECT * FROM {ent.lower()}".encode())
    if r.status_code != 200:
        raise RuntimeError(f"RT14 타입 조회 실패 {ent}: HTTP {r.status_code}")
    return {n.upper(): k for n, k in re.findall(r'dataPreview:name="([^"]+)"\s+dataPreview:type="([^"]*)"', r.text)}


def ann_get(anns, key):
    return [a for a in anns if a.startswith(key)]


class RT:
    def __init__(self, spec, manifest, s, host):
        self.sh = spec["sheets"]; self.m = manifest; self.s = s; self.host = host
        self.f = []

    def add(self, rid, lvl, where, msg):
        self.f.append((rid, lvl, where, msg))

    def run(self):
        sh = self.sh
        el = {f'{c["table_id"]}.{c["column"]}': c["tobe_element"] for c in sh["5_컬럼"]}
        for tb in sh["3_테이블"]:
            t, ent = tb["table_id"], tb["tobe_entity"]
            cols = [c for c in sh["5_컬럼"] if c["table_id"] == t]
            v = fetch(self.s, self.host, "ddl", ent)
            if v is None:
                self.add("RT01", "E", ent, f"{t} 의 To-Be 엔티티가 시스템에 없음"); continue
            vhead, velems = parse_body(v)
            x = fetch(self.s, self.host, "ddlx", ent) or ""
            xhead, xelems = parse_body(x) if x else ("", [])
            vmap = {n: (k, a) for n, k, a in velems}
            xmap = {n: a for n, k, a in xelems}
            if self.m:
                fin = self.m["finals"][t]
                if not re.search(rf"select\s+from\s+{fin}\b", vhead, re.I):
                    self.add("RT13", "W", ent, f"select from 이 생성 최종 뷰 {fin} 가 아님")
            spec_el = {c["tobe_element"]: c for c in cols}
            assoc = set(re.findall(r"\bas\s+(_\w+)", vhead))
            for n in vmap:
                if n not in spec_el and n not in assoc:
                    self.add("RT03", "E", f"{ent}.{n}", "설계서에 없는 요소 (시스템 직접 수정 또는 설계서 누락)")
            crit_of = {c["crit_target"]: c["tobe_element"] for c in cols if c["derivation"] == "CRITICALITY"}
            sfs = {s["target_column"] for s in sh["6_선택필드"] if s["table_id"] == t and s["tobe_impl"] in ("FILTER_FIELD", "MANDATORY_FILTER")}
            kinds = col_kinds(self.s, self.host, ent) or {}
            for c in cols:
                e, w = c["tobe_element"], f'{ent}.{c["tobe_element"]} ({t}.{c["column"]})'
                if e not in vmap:
                    self.add("RT02", "E", w, "설계서 컬럼이 뷰에 없음"); continue
                k, want_k = kinds.get(e.upper()), KIND.get(c["data_type"])
                if k is not None and want_k and k not in want_k:
                    self.add("RT14", "E", w, f"시스템 타입 종류 {k} ≠ 설계서 {c['data_type']}({c['length']})")
                isk, va = vmap[e]
                if isk != (c["key_flag"] == "Y"):
                    self.add("RT04", "E", w, f"key={isk}, 설계서 key_flag={c['key_flag']}")
                lab = [re.search(r"'(.*)'", a).group(1) for a in ann_get(va, "@EndUserText.label")]
                if lab and lab[0].replace("''", "'") != c["label"]:
                    self.add("RT05", "W", w, f"라벨 '{lab[0]}' ≠ 설계서 '{c['label']}'")
                if c["ref_column"] not in ("", "-"):
                    ref = el[f'{t}.{c["ref_column"]}']
                    sem = [a for a in va if a.startswith("@Semantics.quantity.unitOfMeasure") or a.startswith("@Semantics.amount.currencyCode")]
                    if not sem or f"'{ref}'" not in sem[0]:
                        self.add("RT06", "E", w, f"참조 단위·통화 요소가 {ref} 가 아님: {sem[0] if sem else '주석 없음'}")
                xa = xmap.get(e, [])
                li = ann_get(xa, "@UI.lineItem")
                if c["placement"] in ("SHOW", "SHOW_AND_OP"):
                    pos = re.search(r"position\s*:\s*(\d+)", li[0]) if li else None
                    if not pos:
                        self.add("RT07", "E", w, f"lineItem 없음 (설계서 {c['placement']} position {c['position']})")
                    elif int(pos.group(1)) != int(c["position"]):
                        self.add("RT07", "E", w, f"lineItem position {pos.group(1)} ≠ 설계서 {c['position']}")
                    crit = crit_of.get(c["column"])
                    if crit and (not li or f"criticality: '{crit}'" not in li[0]):
                        self.add("RT08", "E", w, f"criticality '{crit}' 없음")
                elif li:
                    self.add("RT07", "E", w, f"설계서 {c['placement']} 인데 lineItem 있음")
                fg = ann_get(xa, "@UI.fieldGroup")
                q = re.search(r"qualifier\s*:\s*'(\w+)'", fg[0]).group(1) if fg else None
                want = c["op_section"] if c["placement"] in ("SHOW_AND_OP", "OP_ONLY") else None
                if (q or None) != (want or None):
                    self.add("RT09", "E", w, f"fieldGroup {q} ≠ 설계서 {want}")
                has_sf = bool(ann_get(xa, "@UI.selectionField"))
                if has_sf != (c["column"] in sfs):
                    self.add("RT10", "E", w, f"selectionField {'있음' if has_sf else '없음'} — 6_선택필드 {'있음' if c['column'] in sfs else '없음'}")
                for b in sh["8_업무규칙"]:
                    if b["rule_type"] == "NAVIGATION" and b["target"] == f"{t}.{c['column']}" and b["tobe_impl"] == "UI_ANNOTATION":
                        if not any(a.replace(" ", "") == b["tobe_name"].replace(" ", "") for a in va + xa):
                            self.add("RT12", "E", w, f"{b['br_id']} 주석 {b['tobe_name']} 없음")
            want = {s["section_id"] for s in sh["7_OP레이아웃"] if s["table_id"] == t}
            have = set(re.findall(r"id\s*:\s*'(\w+)'", " ".join(" ".join(a) for n, a in xmap.items() if any(x.startswith("@UI.facet") for x in a))))
            if want != have:
                self.add("RT11", "E", ent, f"facet {sorted(have)} ≠ 설계서 {sorted(want)}")
        return self.f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--manifest")
    ap.add_argument("--report")
    a = ap.parse_args()
    from adt_login import login, csrf_token, HOST
    spec = tobe_map.load(a.spec)
    m = json.load(open(a.manifest, encoding="utf-8")) if a.manifest else None
    s = login()
    s.headers["x-csrf-token"] = csrf_token(s)   # RT14 데이터 미리보기는 POST
    f = RT(spec, m, s, HOST).run()
    e = sum(1 for x in f if x[1] == "E"); w = sum(1 for x in f if x[1] == "W")
    res = "PASS" if e == 0 else "FAIL"
    lines = [f"# 왕복 검증 {res} — ERROR {e}, WARN {w}", "", "| ID | 수준 | 위치 | 내용 |", "|---|---|---|---|"]
    lines += [f"| {r} | {l} | {wh} | {msg} |" for r, l, wh, msg in f]
    out = "\n".join(lines)
    print(out)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(out + "\n")
    sys.exit(0 if e == 0 else 1)


if __name__ == "__main__":
    main()
