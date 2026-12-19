"""설계서를 To-Be 소스 기준으로 바꾸는 전처리 (gen_cds.py · gen_ui.py 가 생성 전에 호출).

전환 설계서는 As-Is 테이블(VBAP, MAST …)로 로직을 적고, 2_소스객체 에서 릴리스 안 된 소스를 To-Be 객체
(I_SalesOrderItem …)로, 2-1_필드매핑 에서 필드를 To-Be 필드로 짝지어 둔다.
생성기는 To-Be 객체로 CDS 를 만들어야 하므로, 생성 전에:
  - NOT_RELEASED 소스: object_name ← tobe_object, object_type ← CDS_VIEW, key_fields ← 매핑된 To-Be 필드
  - 모든 셀의 '별칭.필드' 와 '경로.필드' (경로 대상이 그 별칭) 를 To-Be 필드로 치환
매핑이 없는 필드, 변환(conversion)이 NONE 이 아닌 필드는 생성 불가 → 오류 목록으로 돌려줌 (조용히 넘어가지 않음).
GSCM 예시처럼 소스가 처음부터 릴리스된 CDS·Z 테이블이면 바뀌는 것이 없다.
"""
import copy, re

REF = re.compile(r"(?<![A-Za-z0-9_$])([_A-Za-z][A-Za-z0-9_]*)\.([A-Za-z][A-Za-z0-9_]*)")


def to_be(spec):
    """(새 spec, 오류 목록). spec 은 바꾸지 않는다."""
    s = copy.deepcopy(spec)
    sh = s["sheets"]
    errors = []
    conv = {r["alias"]: r for r in sh["2_소스객체"]
            if r.get("cloud_status") == "NOT_RELEASED" and r.get("tobe_object") not in (None, "", "-")}
    if not conv:
        return s, errors
    fmap = {}
    for r in sh.get("2-1_필드매핑", []):
        if r["alias"] in conv:
            fmap[(r["alias"], r["asis_field"].upper())] = (r["tobe_field"], r.get("conversion", "NONE"))
    path_tgt = {p["path_id"]: p["target_alias"] for p in sh["4_경로"]}

    def field(alias, f, where):
        m = fmap.get((alias, f.upper()))
        if not m:
            errors.append(f"{where}: {alias}.{f} — 2-1_필드매핑 에 To-Be 필드 없음")
            return f
        tf, cv = m
        if cv not in ("NONE", "SEMANTIC", "TYPE_CAST", "-", ""):
            errors.append(f"{where}: {alias}.{f} → {tf} 변환 {cv} 는 생성기 미지원 (계산 컬럼으로 설계서에 명시)")
        return tf

    def sub(text, where):
        def rep(mt):
            q, f = mt.group(1), mt.group(2)
            alias = q if q in conv else path_tgt.get(q) if q.startswith("_") else None
            if alias not in conv:
                return mt.group(0)
            return f"{q}.{field(alias, f, where)}"
        return REF.sub(rep, text)

    # IMPLIED: To-Be 소스가 이미 보장하는 조건 → 그 필드를 쓰는 행 조건 행을 뺀다 (검사기 SRC04 가 행 조건 밖 사용을 막음)
    implied = {k for k, (tf, cv) in fmap.items() if cv == "IMPLIED"}
    if implied and "3-1_행조건" in sh:
        def is_implied(r):
            mt = REF.fullmatch(r.get("field", ""))
            if not mt:
                return False
            q, f = mt.groups()
            alias = q if q in conv else path_tgt.get(q)
            return (alias, f.upper()) in implied
        s.setdefault("tobe_dropped", []).extend(r for r in sh["3-1_행조건"] if is_implied(r))
        sh["3-1_행조건"] = [r for r in sh["3-1_행조건"] if not is_implied(r)]
    for name, rows in sh.items():
        if name in ("2_소스객체", "2-1_필드매핑", "12_이슈결정", "13_변경이력"):
            continue
        for i, r in enumerate(rows):
            for k, v in r.items():
                if isinstance(v, str) and "." in v and k not in ("desc", "asis_location", "asis_origin", "label"):
                    r[k] = sub(v, f"{name} {i + 1}행 {k}")
    for a, r in conv.items():
        keys = [k.strip() for k in r["key_fields"].split(",") if k.strip()]
        r["asis_object"] = r["object_name"]
        r["object_name"], r["object_type"] = r["tobe_object"], "CDS_VIEW"
        r["key_fields"] = ", ".join(field(a, k, f"2_소스객체 {a} 키") for k in keys)
        r["cloud_status"] = r.get("tobe_status", "RELEASED")
    return s, errors


def load(path):
    """설계서 JSON 을 읽어 To-Be 기준으로 바꿔 돌려준다. 매핑 오류가 있으면 생성하지 않고 종료."""
    import json, sys
    spec = json.load(open(path, encoding="utf-8"))
    s, errs = to_be(spec)
    if errs:
        sys.exit("To-Be 매핑 오류 → 생성하지 않음\n  " + "\n  ".join(errs))
    return s
