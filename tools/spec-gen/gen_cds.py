"""설계서(검사기 --json 결과) → CDS view entity 생성기.

사용:
  python tools/spec-check/check_spec.py 설계서.xlsx --json spec.json      # PASS 여야 함
  python tools/spec-gen/gen_cds.py spec.json --prefix ZI_CIH_GG --out <폴더>

생성 규칙 (설계서 → CDS):
  - 테이블(3_테이블)마다 "레벨" 뷰 체인을 만든다. 컬럼은 같은 뷰 안이면 식을 인라인하고,
    JOIN ON 조건에 계산 컬럼이 필요할 때, 그리고 식 컬럼(CASE 등)을 참조할 때 다음 레벨 뷰로 넘긴다.
  - to-one 경로(N:1) + LOOKUP → left outer join. 대상이 다른 테이블이면 그 테이블의 필요한 레벨 뷰.
  - to-many 경로(1:N) + AGGREGATE → 행 뷰(R: 기준 뷰 inner join 대상) + 집계 뷰(A: grain 으로 group by) → left outer join.
  - CASE / CRITICALITY(5-1), COMPARE_STATUS(5-2: 순번대로 '실패 조건' → 오류코드), CALC(산식) → 식.
  - 다른 테이블을 경로로 참조하면 레벨이 그 테이블 뷰보다 커야 함(엄격) → 테이블 간 순환 없이 정렬.
  - 요소 이름은 5_컬럼 tobe_element (설계서 ↔ 시스템 왕복 검증의 기준).
수량 단위 원천(CONVERT_BEFORE_AGG)은 --units 로 받은 "소스.수량필드=단위필드" 또는 이름 규칙(Quantity→Unit).
"""
import tobe_map
import argparse, json, os, re, sys
from collections import defaultdict

SYS = {"$SY.DATUM": "$session.system_date", "$SY.LANGU": "$session.system_language", "$SY.UNAME": "$session.user"}
OPS = {"EQ": "=", "NE": "<>", "LT": "<", "LE": "<=", "GT": ">", "GE": ">="}
COMPLEX = ("CASE", "CRITICALITY", "COMPARE_STATUS", "CALC")
NEG = {"EQ": "<>", "NE": "=", "LT": ">=", "LE": ">", "GT": "<=", "GE": "<"}


class GenError(Exception):
    pass


def present(v):
    return v not in (None, "", "-")


def camel(name):
    return "".join(p.capitalize() for p in name.lower().split("_"))


class Gen:
    def __init__(self, spec, prefix, units=None, stable=True, prev_numbers=None):
        sh = spec["sheets"]
        self.prefix = prefix
        self.stable = stable
        self.units = units or {}
        self.src = {r["alias"]: r for r in sh["2_소스객체"]}
        self.tables = {r["table_id"]: r for r in sh["3_테이블"]}
        self.cols = defaultdict(dict)
        for r in sorted(sh["5_컬럼"], key=lambda r: (r["table_id"], int(r["seq"]))):
            self.cols[r["table_id"]][r["column"]] = r
        self.paths = {r["path_id"]: r for r in sh["4_경로"]}
        # 경로 → 집계 뷰 번호. 이전 생성 결과의 번호를 그대로 쓴다: 설계서에 경로가 끼어들어도 기존 뷰 이름의
        # 뜻이 바뀌지 않게 (번호가 밀리면 같은 이름이 다른 경로가 되어 일괄 활성화가 꼬임, v1.4 실측)
        prev = dict(prev_numbers or {})
        nxt = max(prev.values(), default=0) + 1
        self.pnum = {}
        for pid in self.paths:
            if pid in prev:
                self.pnum[pid] = prev[pid]
            else:
                self.pnum[pid] = nxt if prev else list(self.paths).index(pid) + 1
                nxt += 1 if prev else 0
        self.conds = defaultdict(list)
        for r in sorted(sh["4-1_경로조건"], key=lambda r: int(r["seq"])):
            self.conds[r["path_id"]].append(r)
        self.branches = defaultdict(lambda: defaultdict(list))
        for r in sh["5-1_분기"]:
            self.branches[(r["table_id"], r["column"])][int(r["branch"])].append(r)
        self.cmps = defaultdict(list)
        for r in sorted(sh["5-2_비교규칙"], key=lambda r: int(r["seq"])):
            self.cmps[(r["table_id"], r["status_column"])].append(r)
        self.rowconds = defaultdict(list)
        for r in sh["3-1_행조건"]:
            self.rowconds[r["table_id"]].append(r)
        self.base_of = {t: r["base_alias"] for t, r in self.tables.items()}
        self.table_of_base = {a: t for t, a in self.base_of.items()}
        # 요소 이름
        self.elem = {}
        for t, cs in self.cols.items():
            used = set()
            for c, r in cs.items():
                e = r.get("tobe_element") if present(r.get("tobe_element")) else camel(c)
                if e.lower() in used:
                    e = camel(c)
                used.add(e.lower())
                self.elem[(t, c)] = e
        self.files = {}

    # ---------- 참조 해석
    def owner(self, pid):
        f = self.paths[pid]["from"]
        return f if f in self.tables else self.table_of_base[f]

    def target(self, pid):
        return self.paths[pid]["target_alias"]

    def is_to_one(self, pid):
        return self.paths[pid]["cardinality"] in ("N:1", "1:1")

    def path_target_cols(self, pid):
        """대상이 테이블일 때 그 테이블에서 필요한 컬럼."""
        tgt = self.target(pid)
        if tgt not in self.tables:
            return set()
        need = set()
        for c in self.conds[pid]:
            need.add(c["target_field"].split(".", 1)[1])
        for t, cs in self.cols.items():
            for c, r in cs.items():
                s = r.get("source") or ""
                if s.startswith(pid + "."):
                    f = s.split(".", 1)[1]
                    if f != "*":
                        need.add(f)
        for t, rcs in self.rowconds.items():
            for r in rcs:
                for v in (r["field"], r.get("value1") or ""):
                    if v.startswith(pid + "."):
                        need.add(v.split(".", 1)[1])
        return need

    def col_refs(self, t, c):
        """같은 테이블 안에서 이 컬럼 식이 참조하는 컬럼들."""
        r = self.cols[t][c]
        d = r["derivation"]
        refs = set()
        if d in ("CASE", "CRITICALITY"):
            for br in self.branches[(t, c)].values():
                for x in br:
                    if x["cond_column"] != "ELSE":
                        refs.add(x["cond_column"])
                    if x.get("value_type") == "COLUMN":
                        refs.add(x["value1"])
                    res = x.get("result") or ""
                    if res in self.cols[t]:
                        refs.add(res)
        elif d == "COMPARE_STATUS":
            for x in self.cmps[(t, c)]:
                refs.add(x["left_column"])
                if x["right_type"] == "COLUMN":
                    refs.add(x["right_value"])
        elif d == "CALC":
            for tok in re.findall(r"[A-Z_][A-Z0-9_]*", r["expression"]):
                if tok in self.cols[t]:
                    refs.add(tok)
        unk = [x for x in refs if x not in self.cols[t]]
        if unk:
            raise GenError(f"{t}.{c}: 알 수 없는 컬럼 {unk}")
        return refs

    # ---------- 레벨 계산
    def compute_levels(self):
        lvl = {(t, c): 0 for t in self.cols for c in self.cols[t]}
        row = {t: 0 for t in self.tables}

        def tgt_level(pid):
            tgt = self.target(pid)
            if tgt not in self.tables:
                return -1
            return max([lvl[(tgt, c)] for c in self.path_target_cols(pid)] + [row[tgt]])

        def own_col_level(pid, t):
            return max([lvl[(t, x["source_value"])] for x in self.conds[pid] if x["source_type"] == "COLUMN"] + [-1])

        def join_level(pid):
            t = self.owner(pid)
            return max(row[t], own_col_level(pid, t) + 1, tgt_level(pid) + 1)

        def agg_src_level(pid, t):
            refs = [lvl[(t, x["source_value"])] for x in self.conds[pid] if x["source_type"] == "COLUMN"]
            for c, r in self.cols[t].items():
                if (r.get("source") or "").startswith(pid + ".") and r.get("agg_uom") == "CONVERT_BEFORE_AGG":
                    refs.append(lvl[(t, r["ref_column"])])
            return max(refs + [row[t]])

        def agg_level(pid):
            t = self.owner(pid)
            return max(agg_src_level(pid, t), tgt_level(pid)) + 1

        for it in range(100):
            changed = False
            for t in self.tables:
                need = 0
                for r in self.rowconds[t]:
                    for v in (r["field"], r.get("value1") or ""):
                        if v.startswith("_"):
                            need = max(need, join_level(v.split(".")[0]))
                if need != row[t]:
                    row[t] = need
                    changed = True
            for (t, c) in list(lvl):
                r = self.cols[t][c]
                d = r["derivation"]
                if d == "DIRECT":
                    L = row[t]
                elif d in ("LOOKUP", "TEXT"):
                    L = join_level(r["source"].split(".")[0])
                elif d == "AGGREGATE":
                    L = agg_level(r["source"].split(".")[0])
                elif d in ("CASE", "CRITICALITY", "COMPARE_STATUS", "CALC"):
                    # 식 컬럼은 입력 컬럼을 항상 한 레벨 아래 뷰(p)에서 이름으로 참조한다.
                    # → 식이 있는 뷰의 입력은 p 하나뿐 → CDS test double 로 p 만 채우면 분기·규칙을 단독 테스트 가능 (gen_aunit.py)
                    L = max([lvl[(t, x)] + 1 for x in self.col_refs(t, c)] + [row[t] + 1])
                else:
                    raise GenError(f"{t}.{c}: 도출 유형 {d} 미지원")
                L = max(L, row[t])
                if L != lvl[(t, c)]:
                    lvl[(t, c)] = L
                    changed = True
            if not changed:
                break
        else:
            raise GenError("레벨이 수렴하지 않음 (테이블 간 순환 참조)")
        self.lvl, self.row = lvl, row
        self.join_level, self.agg_level, self.agg_src_level, self.tgt_level = join_level, agg_level, agg_src_level, tgt_level

    # ---------- 이름
    def tview(self, t, L):
        # 최종 레벨은 안정된 이름 (설계서 tobe_entity 의 ZC_ → ZI_): 설계 변경으로 레벨 수가 바뀌어도
        # Job 클래스·테스트·소비 뷰가 참조하는 이름은 그대로
        if self.stable and L == max(self.levels_of(t)):
            return self.final_name(t)
        return f"{self.prefix}{t}L{L}"

    def final_name(self, t):
        ent = self.tables[t]["tobe_entity"]
        if not ent.upper().startswith("ZC_"):
            raise GenError(f"{t}.tobe_entity {ent}: ZC_ 로 시작해야 최종 ZI_ 이름을 만듦")
        return "ZI_" + ent[3:]

    def levels_of(self, t):
        return sorted({self.lvl[(t, c)] for c in self.cols[t]} | {self.row[t]})

    def view_at(self, t, m):
        """m 이상인 가장 작은 레벨 뷰."""
        for L in self.levels_of(t):
            if L >= m:
                return self.tview(t, L), L
        raise GenError(f"{t} 레벨 {m} 뷰 없음")

    def path_no(self, pid):
        return self.pnum[pid]

    def jalias(self, pid):
        return "j" + pid.strip("_")

    def aalias(self, pid):
        return "a" + pid.strip("_")

    # ---------- 식
    def typ(self, t, c):
        r = self.cols[t][c]
        return r["data_type"], r["length"]

    def initial(self, t, c):
        dt, ln = self.typ(t, c)
        if dt == "NUMC" and str(ln).isdigit():
            return "'" + "0" * int(ln) + "'"
        if dt == "DATS":
            return "'00000000'"
        return {"INT": "0", "QUAN": "0", "CURR": "0", "DEC": "0"}.get(dt, "''")

    def cast(self, expr, t, c):
        dt, ln = self.typ(t, c)
        if dt == "CHAR":
            return f"cast( {expr} as abap.char({ln}) )"
        if dt == "DATS":
            return f"cast( {expr} as abap.dats )"
        if dt == "QUAN":
            p, s = (ln.split(",") + ["3"])[:2]
            return f"cast( {expr} as abap.quan({p},{s}) )"
        if dt in ("DEC", "CURR"):
            p, s = (ln.split(",") + ["0"])[:2]
            dec = f"cast( {expr} as abap.dec({p},{s}) )"
            return dec if dt == "DEC" else f"cast( {dec} as abap.curr({p},{s}) )"
        if dt == "NUMC":
            return f"cast( lpad( ltrim( cast( {expr} as abap.char(11) ), ' ' ), {ln}, '0' ) as abap.numc({ln}) )"
        return expr

    def rounded(self, e, t, c):
        dt, ln = self.typ(t, c)
        rd = self.cols[t][c].get("rounding")
        if dt not in ("DEC", "CURR", "QUAN") or rd in (None, "", "-", "NOT_APPLICABLE"):
            return e
        sc = (ln.split(",") + ["0"])[1]
        if rd == "ROUND_HALF_UP":
            return f"round( {e}, {sc} )"
        raise GenError(f"{t}.{c}: 반올림 {rd} 생성 미지원 (ROUND_HALF_UP 만)")

    def base_field(self, t, field, L):
        """기준 소스 필드: 첫 뷰는 원천 별칭, 이후 뷰는 운반 필드."""
        if L == self.row[t]:
            return f"{self.base_of[t]}.{field.lower()}"
        return f"p.b_{field.lower()}"

    def literal(self, v):
        if v in SYS:
            return SYS[v]
        return v

    def expr(self, t, c, L):
        """레벨 L 뷰 안에서 컬럼 c 의 식."""
        if self.lvl[(t, c)] < L:
            return f"p.{self.elem[(t, c)]}"
        r = self.cols[t][c]
        d = r["derivation"]
        dt, ln = self.typ(t, c)
        if d == "DIRECT":
            a, f = r["source"].split(".", 1)
            return f"{a}.{f.lower()}" if a == self.base_of[t] else f"{a}.{f}"
        if d in ("LOOKUP", "TEXT"):
            pid, f = r["source"].split(".", 1)
            tgt = self.target(pid)
            fld = self.elem[(tgt, f)] if tgt in self.tables else f
            e = f"{self.jalias(pid)}.{fld}"
            nm = r.get("no_match")
            # UNIT·CUKY 는 coalesce 하면 단위·통화 타입이 CHAR 로 바뀌어 참조 필드로 못 씀 (GSCM 재생성 시 활성화 오류) → NULL 그대로
            if nm == "INITIAL" and dt in ("CHAR", "INT", "NUMC", "DATS"):
                return f"coalesce( {e}, {self.initial(t, c)} )"
            # 수량·금액 LOOKUP 의 미일치는 NULL 그대로 (coalesce 하면 단위·통화 참조 의미가 깨짐). 식에서는 numeric() 이 처리
            if nm == "LITERAL":
                return f"coalesce( {e}, {self.literal(r['no_match_value'])} )"
            return e
        if d == "AGGREGATE":
            pid, f = r["source"].split(".", 1)
            e = f"{self.aalias(pid)}.{self.agg_elem(t, c)}"
            empty = r.get("agg_empty_value")
            if empty == "NOT_POSSIBLE":  # 자기 행 포함 경로 (검사기 AGG05 가 증명) → NULL 불가, 형식상 초기값
                empty = None
            if self.agg_plain_num(t, c):
                return self.cast(f"coalesce( {e}, 0 )", t, c)
            if dt == "QUAN":
                return self.cast(f"coalesce( get_numeric_value( {e} ), 0 )", t, c)
            return f"coalesce( {e}, {empty if present(empty) else self.initial(t, c)} )"
        if d in ("CASE", "CRITICALITY"):
            parts = []
            els = None
            for b in sorted(self.branches[(t, c)]):
                conds = self.branches[(t, c)][b]
                if conds[0]["cond_column"] == "ELSE":
                    els = self.result(t, conds[0]["result"], L)
                    continue
                cs = " and ".join(self.cond(t, x, L) for x in sorted(conds, key=lambda x: int(x["cond_seq"])))
                res = next(x["result"] for x in conds if present(x.get("result")))
                parts.append(f"when {cs} then {self.result(t, res, L)}")
            if els is None:
                raise GenError(f"{t}.{c}: ELSE 없음")
            e = "case " + " ".join(parts) + f" else {els} end"
            return e if d == "CRITICALITY" else self.cast(e, t, c)
        if d == "COMPARE_STATUS":
            parts = [f"when {self.fail(t, x, L)} then {x['error_code']}" for x in self.cmps[(t, c)]]
            return self.cast("case " + " ".join(parts) + f" else {r['status_ok_value']} end", t, c)
        if d == "CALC":
            raw = r["expression"]

            def sub(s):
                for tok in sorted(set(re.findall(r"[A-Z_][A-Z0-9_]*", s)), key=len, reverse=True):
                    if tok in self.cols[t]:
                        s = re.sub(rf"\b{tok}\b", self.numeric(t, tok, L), s)
                return s
            out = sub(raw)
            divs = re.findall(r"/\s*([A-Z_][A-Z0-9_]*|\d+(?:\.\d+)?|\()", raw)
            if "(" in divs:
                raise GenError(f"{t}.{c}: 괄호식으로 나누기는 0 나누기 처리 생성 미지원 → 분모를 숨김 CALC 컬럼으로")
            out = self.rounded(out, t, c)
            zero = [x for x in dict.fromkeys(divs) if x in self.cols[t]]
            if zero:
                zc = " or ".join(f"{self.numeric(t, x, L)} = 0" for x in zero)
                return self.cast(f"case when {zc} then {self.literal(r['zero_div'])} else {out} end", t, c)
            return self.cast(out, t, c)
        raise GenError(d)

    def numeric(self, t, c, L):
        dt, _ = self.typ(t, c)
        r = self.cols[t][c]
        if dt in ("QUAN", "CURR", "DEC") and self.lvl[(t, c)] == L and r["derivation"] == "AGGREGATE":
            # get_numeric_value 인자는 필드만 허용 (함수·cast 불가) → 집계 요소에 직접
            pid = r["source"].split(".")[0]
            if self.agg_plain_num(t, c):
                return f"coalesce( {self.aalias(pid)}.{self.agg_elem(t, c)}, 0 )"
            return f"coalesce( get_numeric_value( {self.aalias(pid)}.{self.agg_elem(t, c)} ), 0 )"
        e = self.expr(t, c, L)
        if dt == "CURR":
            # 금액은 내부 형식(DB 값) 그대로 계산: get_numeric_value 는 통화 소수 자릿수(TCURX)로 바꾼 '외부' 값을 줘서
            # 결과를 다시 CURR 로 넣으면 KRW·JPY 에서 100배가 된다 (Z5U 실데이터 3510 KRW / 1 → 351000, H5 발견)
            ln = self.cols[t][c]["length"]
            p, s = (ln.split(",") + ["2"])[:2]
            return f"cast( {e} as abap.dec({p},{s}) )"
        if dt in ("QUAN", "DEC"):
            return f"get_numeric_value( {e} )"
        if dt == "NUMC":
            return f"cast( {e} as abap.int4 )"
        return e

    def result(self, t, res, L):
        if res in self.cols[t]:
            return self.expr(t, res, L)
        return self.literal(res)

    def value(self, t, vt, v, L):
        if vt == "COLUMN":
            return self.expr(t, v, L)
        if vt == "SYSTEM":
            return SYS[v]
        return v

    def cond(self, t, x, L):
        left = self.expr(t, x["cond_column"], L)
        op = x["operator"]
        if op == "IS_INITIAL":
            return f"{left} = {self.initial(t, x['cond_column'])}"
        if op == "IS_NOT_INITIAL":
            return f"{left} <> {self.initial(t, x['cond_column'])}"
        if op == "IS_NULL":
            return f"{left} is null"
        if op == "IS_NOT_NULL":
            return f"{left} is not null"
        if op == "BT":
            return f"{left} between {self.value(t, x['value_type'], x['value1'], L)} and {self.value(t, x['value_type'], x['value2'], L)}"
        return f"{left} {OPS[op]} {self.value(t, x['value_type'], x['value1'], L)}"

    def fail(self, t, x, L):
        """비교 규칙이 '실패'하는 조건."""
        left = self.expr(t, x["left_column"], L)
        ck = x["check"]
        if ck == "NOT_INITIAL":
            return f"{left} = {self.initial(t, x['left_column'])}"
        if ck == "INITIAL":
            return f"{left} <> {self.initial(t, x['left_column'])}"
        right = self.value(t, x["right_type"], x["right_value"], L)
        if ck == "TOL_ABS":
            return (f"abs( {self.numeric(t, x['left_column'], L)} - "
                    f"{self.numeric(t, x['right_value'], L) if x['right_type'] == 'COLUMN' else right} ) > {x['tolerance']}")
        if ck in NEG:
            return f"{left} {NEG[ck]} {right}"
        raise GenError(f"비교 {ck} 미지원")

    # ---------- 경로 조건
    def on_cond(self, pid, x, tgt_alias, src_ctx):
        """src_ctx(L, t, view_alias): 출발 쪽 값의 식."""
        L, t, sa = src_ctx
        tgt = self.target(pid)
        tf = x["target_field"].split(".", 1)[1]
        left = f"{tgt_alias}.{self.elem[(tgt, tf)] if tgt in self.tables else tf}"
        st, sv = x["source_type"], x["source_value"]
        if st == "COLUMN":
            right = f"{sa}.{self.elem[(t, sv)]}"
        elif st == "FIELD":
            a, f = sv.split(".", 1)
            right = f"{sa}.b_{f.lower()}" if sa != a else f"{a}.{f.lower()}"
        elif st == "SYSTEM":
            right = SYS[sv]
        else:
            right = sv
        return f"{left} {OPS[x['operator']]} {right}"

    def target_obj(self, pid, need_level):
        tgt = self.target(pid)
        if tgt in self.tables:
            v, _ = self.view_at(tgt, need_level)
            return v
        return self.src[tgt]["object_name"]

    # ---------- 생성
    def carried(self, t):
        """경로 조건 FIELD 로 쓰이는 기준 소스 필드 (후속 뷰·행 뷰로 운반)."""
        out = []
        for pid, cs in self.conds.items():
            if self.owner(pid) != t:
                continue
            for x in cs:
                if x["source_type"] == "FIELD":
                    f = x["source_value"].split(".", 1)[1].lower()
                    if f not in out:
                        out.append(f)
        return out

    def agg_plain_num(self, t, c):
        r = self.cols[t][c]
        return (r["derivation"] == "AGGREGATE" and r["data_type"] in ("QUAN", "CURR")
                and r.get("agg_uom") != "CONVERT_BEFORE_AGG" and r["agg_function"] != "COUNT")

    def agg_elem(self, t, c):
        return "v_" + self.elem[(t, c)]

    def unit_field(self, alias, field):
        key = f"{alias}.{field}"
        if key in self.units:
            return self.units[key]
        if "Quantity" in field:
            return field.replace("Quantity", "Unit").replace("UnitInBaseUnit", "BaseUnit")
        raise GenError(f"{key}: 수량 단위 필드를 모름 (--units 로 지정)")

    def head(self, label, comment):
        return ("@AccessControl.authorizationCheck: #NOT_REQUIRED\n"
                f"@EndUserText.label: '{label[:60]}'\n"
                "@Metadata.ignorePropagatedAnnotations: true\n"
                f"// GENERATED by tools/spec-gen/gen_cds.py — {comment}\n")

    def sel_elem(self, t, c, expr_, keyflag=False):
        r = self.cols[t][c]
        ann = ""
        if r["data_type"] == "QUAN" and present(r.get("ref_column")):
            ann = f"      @Semantics.quantity.unitOfMeasure: '{self.elem[(t, r['ref_column'])]}'\n"
        if r["data_type"] == "CURR" and present(r.get("ref_column")):
            ann = f"      @Semantics.amount.currencyCode: '{self.elem[(t, r['ref_column'])]}'\n"
        k = "  key " if keyflag else "      "
        return f"{ann}{k}{expr_} as {self.elem[(t, c)]}"

    def gen_table(self, t):
        levels = self.levels_of(t)
        keys = [c for c, r in self.cols[t].items() if r["key_flag"] == "Y"]
        base = self.base_of[t]
        for i, L in enumerate(levels):
            name = self.tview(t, L)
            new = [c for c in self.cols[t] if self.lvl[(t, c)] == L]
            joins, where = [], []
            if i == 0:
                frm = f"{self.src[base]['object_name'].lower()} as {base}"
            else:
                frm = f"{self.tview(t, levels[i - 1])} as p"
            # to-one 경로
            used = []
            for c in new:
                r = self.cols[t][c]
                if r["derivation"] in ("LOOKUP", "TEXT"):
                    used.append(r["source"].split(".")[0])
            if i == 0:
                for rc in self.rowconds[t]:
                    for v in (rc["field"], rc.get("value1") or ""):
                        if v.startswith("_"):
                            used.append(v.split(".")[0])
            for pid in dict.fromkeys(used):
                ja = self.jalias(pid)
                obj = self.target_obj(pid, self.tgt_level(pid))
                sa = base if i == 0 else "p"
                on = "\n      and ".join(self.on_cond(pid, x, ja, (L, t, sa)) for x in self.conds[pid])
                joins.append(f"  left outer join {obj} as {ja}\n    on  {on}")
            # to-many 경로 (집계 뷰)
            aggp = []
            for c in new:
                r = self.cols[t][c]
                if r["derivation"] == "AGGREGATE":
                    aggp.append(r["source"].split(".")[0])
            for pid in dict.fromkeys(aggp):
                av = self.gen_agg(pid)
                aa = self.aalias(pid)
                on = "\n      and ".join(f"{aa}.{self.elem[(t, k)]} = p.{self.elem[(t, k)]}" for k in keys)
                joins.append(f"  left outer join {av} as {aa}\n    on  {on}")
            # 행 조건 (첫 뷰)
            if i == 0:
                for rc in sorted(self.rowconds[t], key=lambda r: (int(r["group"]), int(r["seq"]))):
                    where.append(self.row_cond(t, rc, base))
            # 선택 목록
            sel = []
            for c in self.cols[t]:
                lv = self.lvl[(t, c)]
                if lv < L:
                    sel.append(self.sel_elem(t, c, f"p.{self.elem[(t, c)]}", c in keys))
                elif lv == L:
                    sel.append(self.sel_elem(t, c, self.expr(t, c, L), c in keys))
            # 키를 맨 앞으로
            sel.sort(key=lambda s: 0 if s.lstrip().startswith("key ") or "\n  key " in s else 1)
            for f in self.carried(t):
                sel.append(f"      {'p.b_' + f if i else base + '.' + f} as b_{f}")
            src = self.head(f"{t} {self.tables[t]['label']} L{L}", f"{t} level {L}")
            src += f"define view entity {name}\n  as select from {frm}\n" + "\n".join(joins) + "\n{\n" + ",\n".join(sel) + "\n}"
            if where:
                src += "\nwhere\n      " + "\n  and ".join(where)
            self.files[name] = src + "\n"
        return self.tview(t, levels[-1])

    def row_cond(self, t, rc, base):
        f = rc["field"]
        if f.startswith("_"):
            pid, fld = f.split(".", 1)
            tgt = self.target(pid)
            left = f"{self.jalias(pid)}.{self.elem[(tgt, fld)] if tgt in self.tables else fld}"
        else:
            a, fld = f.split(".", 1)
            left = f"{a}.{fld.lower() if a == base and self.src[a]['object_type'] == 'TABLE' else fld}"
        op, vt, v = rc["operator"], rc["value_type"], rc.get("value1")
        if op == "IS_INITIAL":
            return f"{left} = ''"
        if op == "IS_NOT_INITIAL":
            return f"{left} <> ''"
        if op == "IS_NULL":
            return f"{left} is null"
        if op == "IS_NOT_NULL":
            return f"{left} is not null"
        if vt == "FIELD":
            pid, fld = v.split(".", 1)
            tgt = self.target(pid)
            right = f"{self.jalias(pid)}.{self.elem[(tgt, fld)] if tgt in self.tables else fld}"
        elif vt == "SYSTEM":
            right = SYS[v]
        else:
            right = v
        return f"{left} {OPS[op]} {right}"

    def gen_agg(self, pid):
        n = self.path_no(pid)
        rname, aname = f"{self.prefix}P{n:02d}R", f"{self.prefix}P{n:02d}A"
        if aname in self.files:
            return aname
        t = self.owner(pid)
        a = self.agg_src_level(pid, t)
        sview, _ = self.view_at(t, a)
        keys = [c for c, r in self.cols[t].items() if r["key_flag"] == "Y"]
        tgt = self.target(pid)
        tobj = self.target_obj(pid, self.tgt_level(pid))
        on = "\n      and ".join(self.on_cond(pid, x, "t", (a, t, "s")) for x in self.conds[pid])
        aggcols = [c for c, r in self.cols[t].items() if r["derivation"] == "AGGREGATE" and r["source"].startswith(pid + ".")]
        rsel = [f"  key s.{self.elem[(t, k)]}" for k in keys]
        asel = [f"  key {self.elem[(t, k)]}" for k in keys]
        grp = [self.elem[(t, k)] for k in keys]
        for c in aggcols:
            r = self.cols[t][c]
            f = r["source"].split(".", 1)[1]
            fn = r["agg_function"]
            ae = self.agg_elem(t, c)
            tf = (self.elem[(tgt, f)] if tgt in self.tables else f) if f != "*" else None
            if fn == "COUNT":
                asel.append(f"      count( * ) as {ae}")
            elif r.get("agg_uom") == "CONVERT_BEFORE_AGG":
                ue = self.elem[(t, r["ref_column"])]
                uf = self.unit_field(tgt, f)
                if f"      s.{ue}" not in rsel:
                    rsel.append(f"      s.{ue}")
                    asel.append(f"      {ue}")
                    grp.append(ue)
                rsel.append(f"      @Semantics.quantity.unitOfMeasure: '{ue}'\n"
                            f"      unit_conversion( quantity => t.{tf}, source_unit => t.{uf}, target_unit => s.{ue},\n"
                            f"                       error_handling => 'SET_TO_NULL' ) as {ae}")
                asel.append(f"      @Semantics.quantity.unitOfMeasure: '{ue}'\n      sum( {ae} ) as {ae}")
            elif self.agg_plain_num(t, c):
                # 단위·통화 참조 없는 행 뷰에 수량·금액 필드를 그대로 못 둠 → 숫자로 (SAME_AS_REF_COLUMN: 단위는 기준 행 단위)
                if r["data_type"] == "CURR":   # 금액은 내부 형식 그대로 (numeric() 주석 참고)
                    pp, ss = (r["length"].split(",") + ["2"])[:2]
                    rsel.append(f"      cast( t.{tf} as abap.dec({pp},{ss}) ) as {ae}")
                else:
                    rsel.append(f"      get_numeric_value( t.{tf} ) as {ae}")
                asel.append(f"      {fn.lower()}( {ae} ) as {ae}")
            else:
                rsel.append(f"      t.{tf} as {ae}")
                asel.append(f"      {fn.lower()}( {ae} ) as {ae}")
        hdr = self.head(f"{pid} rows", f"path {pid} ({t} -> {tgt}) rows")
        self.files[rname] = (hdr + f"define view entity {rname}\n  as select from {sview} as s\n"
                             f"  inner join {tobj} as t\n    on  {on}\n{{\n" + ",\n".join(rsel) + "\n}\n")
        hdr = self.head(f"{pid} aggregate", f"path {pid} aggregate per {t} grain")
        self.files[aname] = (hdr + f"define view entity {aname}\n  as select from {rname}\n{{\n" + ",\n".join(asel)
                             + "\n}\ngroup by\n  " + ",\n  ".join(grp) + "\n")
        return aname

    def run(self):
        self.compute_levels()
        finals = {t: self.gen_table(t) for t in self.tables}
        return finals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--prefix", required=True, help="생성 CDS 이름 접두어 (예 ZI_CIH_GG)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--units", nargs="*", default=[], help="소스.수량필드=단위필드")
    ap.add_argument("--no-stable", action="store_true", help="최종 뷰도 접두어+레벨 이름 (비교 실험용)")
    ap.add_argument("--prev-manifest", help="이전 생성 manifest.json — 경로별 뷰 번호를 이어 씀 (시스템에 배포된 뒤 재생성할 때 필수)")
    a = ap.parse_args()
    spec = tobe_map.load(a.spec)
    if spec.get("result") != "PASS":
        sys.exit("설계서 검사 결과가 PASS 가 아님 → 생성하지 않음")
    units = dict(u.split("=", 1) for u in a.units)
    pm = json.load(open(a.prev_manifest)) if a.prev_manifest else {}
    units = {**pm.get("units", {}), **units}   # --units 는 manifest 에 남겨 재생성 때 이어 씀
    prev = pm.get("path_numbers") if a.prev_manifest else None
    if a.prev_manifest and prev is None:
        sys.exit("--prev-manifest 에 path_numbers 가 없음")
    g = Gen(spec, a.prefix, units, stable=not a.no_stable, prev_numbers=prev)
    finals = g.run()
    os.makedirs(a.out, exist_ok=True)
    for n, s in g.files.items():
        open(os.path.join(a.out, n.lower() + ".ddls.asddls"), "w").write(s)
    manifest = {"finals": finals, "views": list(g.files),
                "levels": {f"{t}.{c}": l for (t, c), l in g.lvl.items()},
                "elements": {f"{t}.{c}": e for (t, c), e in g.elem.items()},
                # gen_aunit.py 용: 테이블별 레벨 뷰 순서 (뷰 이름, 레벨)
                "level_views": {t: [[g.tview(t, L), L] for L in g.levels_of(t)] for t in g.tables},
                "path_numbers": g.pnum, "units": units}
    json.dump(manifest, open(os.path.join(a.out, "manifest.json"), "w"), indent=1, ensure_ascii=False)
    print(f"{len(g.files)} views → {a.out}")
    for t, v in finals.items():
        print(f"  {t} final: {v}")


if __name__ == "__main__":
    main()
