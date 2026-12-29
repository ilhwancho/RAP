#!/usr/bin/env python3
"""설계서 5-1(분기)·5-2(비교규칙) → ABAP Unit (CDS test double) 테스트 클래스 생성.

  python tools/spec-gen/gen_aunit.py spec.json --manifest <gen_cds manifest.json> --class ZCL_CIH_GSBOM_SPEC_UT
         --out <폴더> [--report design.md]

원리
  - gen_cds.py 는 식 컬럼(CASE·CRITICALITY·COMPARE_STATUS)의 입력을 항상 한 레벨 아래 뷰(p)에서 이름으로 읽는다.
    → 식이 있는 뷰 V 에 CDS test environment 를 만들면 p 만 double 로 채워서 그 식만 단독 시험 가능.
  - 기대값은 이 스크립트가 설계서 의미대로 '직접 평가' 해서 정한다 (gen_cds 의 CDS 번역과 독립된 두 번째 구현).
    생성된 CDS 가 설계서와 다르게 동작하면 테스트가 실패한다.
  - 입력값은 후보값(설계서에 나온 상수 ± 경계, 초기값, 다른 값)의 조합을 순서대로 탐색해서
    분기마다 / 규칙마다 '그 결과가 처음 나오는' 조합을 고른다.
    · CASE·CRITICALITY: 분기마다 1행 (ELSE 포함)
    · COMPARE_STATUS: 규칙마다 '앞 규칙은 통과, 이 규칙은 실패' 1행 + 전부 통과 1행
    끝까지 못 찾은 분기·규칙 = 도달 불가 (앞 분기에 가려짐) → WARN 으로 보고 (설계서 결함 후보)
"""
import tobe_map
import argparse, itertools, json, os, re, sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

TODAY = 0  # 날짜는 '오늘 + n' 으로 표현 (값 = n)


def present(v):
    return v not in (None, "", "-")


class Val:
    """평가용 값 + ABAP 리터럴."""

    @staticmethod
    def abap(dt, v):
        if dt == "DATS":
            return f"today + {v}" if v >= 0 else f"today - {-v}"
        if dt in ("INT",):
            return str(v)
        if dt in ("QUAN", "CURR", "DEC"):
            return f"'{v}'"
        if dt == "NUMC":
            return f"'{v}'"
        return "'" + str(v).replace("'", "''") + "'"


class AUnit:
    def __init__(self, spec, m):
        sh = spec["sheets"]
        self.m = m
        self.cols = defaultdict(dict)
        for r in sh["5_컬럼"]:
            self.cols[r["table_id"]][r["column"]] = r
        self.branches = defaultdict(lambda: defaultdict(list))
        for r in sh["5-1_분기"]:
            self.branches[(r["table_id"], r["column"])][int(r["branch"])].append(r)
        self.cmps = defaultdict(list)
        for r in sh["5-2_비교규칙"]:
            self.cmps[(r["table_id"], r["status_column"])].append(r)
        for k in self.cmps:
            self.cmps[k].sort(key=lambda r: int(r["seq"]))
        self.warn = []
        self.design = []
        self.stats = []

    # ---------- 타입·초기값
    def dt(self, t, c):
        return self.cols[t][c]["data_type"]

    def initial(self, t, c):
        d = self.dt(t, c)
        if d in ("INT",):
            return 0
        if d in ("QUAN", "CURR", "DEC"):
            return Decimal("0")
        if d == "NUMC":
            return 0
        if d == "DATS":
            return None  # 초기 날짜는 비교에 안 씀
        return ""

    @staticmethod
    def lit(v):
        """설계서 리터럴 → 파이썬 값. 'X' → X, 3 → 3, 0.5 → Decimal."""
        v = v.strip()
        if v.startswith("'") and v.endswith("'"):
            return v[1:-1].replace("''", "'")
        try:
            return int(v)
        except ValueError:
            return Decimal(v)

    def norm(self, t, c, v):
        d = self.dt(t, c)
        if d in ("QUAN", "CURR", "DEC"):
            return Decimal(str(v))
        if d in ("INT", "NUMC"):
            return int(v)
        if d == "DATS":
            return v
        return str(v).rstrip()

    # ---------- 평가 (설계서 의미)
    def value(self, t, vt, v, row):
        if vt == "COLUMN":
            return row[v]
        if vt == "SYSTEM":
            if v == "$SY.DATUM":
                return TODAY
            raise ValueError(f"SYSTEM {v} 미지원")
        return self.lit(v)

    def cmp(self, op, a, b):
        if isinstance(a, str) or isinstance(b, str):
            a, b = str(a).rstrip(), str(b).rstrip()
        return {"EQ": a == b, "NE": a != b, "GT": a > b, "GE": a >= b, "LT": a < b, "LE": a <= b}[op]

    def cond_holds(self, t, x, row):
        c, op = x["cond_column"], x["operator"]
        v = row[c]
        if op == "IS_INITIAL":
            return v == self.initial(t, c)
        if op == "IS_NOT_INITIAL":
            return v != self.initial(t, c)
        if op == "BT":
            return self.cmp("GE", v, self.value(t, x["value_type"], x["value1"], row)) and \
                self.cmp("LE", v, self.value(t, x["value_type"], x["value2"], row))
        if op == "IN_LIST":
            return str(v) in [str(self.lit(s)) for s in x["value1"].split(",")]
        return self.cmp(op, v, self.norm(t, c, self.value(t, x["value_type"], x["value1"], row)))

    def eval_case(self, t, c, row):
        """(분기번호, 결과값)."""
        br = self.branches[(t, c)]
        for b in sorted(br):
            conds = br[b]
            if conds[0]["cond_column"] == "ELSE":
                return b, self.result(t, conds[0]["result"], row)
            if all(self.cond_holds(t, x, row) for x in conds):
                res = next(x["result"] for x in conds if present(x.get("result")))
                return b, self.result(t, res, row)
        raise ValueError(f"{t}.{c}: ELSE 없음")

    def result(self, t, res, row):
        if res in self.cols[t]:
            return row[res]
        if res == "$SY.DATUM":
            return TODAY
        return self.lit(res)

    def rule_holds(self, t, x, row):
        l, ck = row[x["left_column"]], x["check"]
        if ck == "NOT_INITIAL":
            return l != self.initial(t, x["left_column"])
        if ck == "INITIAL":
            return l == self.initial(t, x["left_column"])
        r = self.value(t, x["right_type"], x["right_value"], row)
        if ck == "TOL_ABS":
            return abs(Decimal(str(l)) - Decimal(str(r))) <= Decimal(x["tolerance"])
        if ck == "TOL_PCT":
            return r != 0 and abs(Decimal(str(l)) - Decimal(str(r))) / abs(Decimal(str(r))) * 100 <= Decimal(x["tolerance"])
        return self.cmp(ck, l, self.norm(t, x["left_column"], r))

    def eval_status(self, t, c, row):
        """(규칙 ID 또는 'OK', 상태값)."""
        for x in self.cmps[(t, c)]:
            if not self.rule_holds(t, x, row):
                return x["cmp_id"], self.lit(x["error_code"])
        return "OK", self.lit(self.cols[t][c]["status_ok_value"])

    # ---------- 입력·후보
    def inputs(self, t, c):
        d = self.cols[t][c]["derivation"]
        refs = []
        if d in ("CASE", "CRITICALITY"):
            for b in sorted(self.branches[(t, c)]):
                for x in self.branches[(t, c)][b]:
                    if x["cond_column"] != "ELSE":
                        refs.append(x["cond_column"])
                    if x.get("value_type") == "COLUMN":
                        refs.append(x["value1"])
                    if (x.get("result") or "") in self.cols[t]:
                        refs.append(x["result"])
        else:
            for x in self.cmps[(t, c)]:
                refs.append(x["left_column"])
                if x["right_type"] == "COLUMN":
                    refs.append(x["right_value"])
        return list(dict.fromkeys(refs))

    def candidates(self, t, c, col):
        """col 후보값: 중립값 먼저 (탐색이 '가장 평범한' 조합을 먼저 고르게)."""
        d = self.dt(t, col)
        consts = []
        for b in self.branches[(t, c)].values():
            for x in b:
                if x["cond_column"] == col and x.get("value_type") == "CONST":
                    consts.append(self.lit(x["value1"]))
        for x in self.cmps[(t, c)]:
            if x["left_column"] == col and x["right_type"] == "CONST":
                consts.append(self.lit(x["right_value"]))
        if d in ("INT", "NUMC"):
            base = [1, 0, 2]
            for k in consts:
                base += [int(k), int(k) + 1, int(k) - 1]
            return list(dict.fromkeys(v for v in base if v >= 0))
        if d in ("QUAN", "CURR", "DEC"):
            return [Decimal("1.000"), Decimal("0"), Decimal("1.500")]
        if d == "DATS":
            return [1, -1, 0]
        if d == "UNIT":
            return ["ST", "KG"]
        # 컬럼마다 다른 값을 먼저 → 결과가 어느 입력에서 왔는지(어느 분기인지) 구별됨. 공통값 S 는 '같다' 비교용
        ln = self.cols[t][col]["length"]
        ln = int(ln) if str(ln).isdigit() else 20
        own = (f"V{list(self.cols[t]).index(col):02d}")[:ln] if ln > 1 else \
            next(ch for ch in "ZYXWVU" if ch not in [str(k) for k in consts])
        base = [own] + [str(k) for k in consts] + ["", "S"[:ln]]
        return list(dict.fromkeys(base))

    def search(self, t, c, outcome_fn, wanted):
        ins = self.inputs(t, c)
        cands = [self.candidates(t, c, x) for x in ins]
        found = {}
        n = 0
        for combo in itertools.product(*cands):
            n += 1
            if n > 300000:
                break
            row = dict(zip(ins, combo))
            try:
                key, val = outcome_fn(t, c, row)
            except (ValueError, ArithmeticError, TypeError):
                continue
            if key not in found:
                found[key] = (row, val)
                if all(w in found for w in wanted):
                    break
        # 전수 탐색은 앞 입력 컬럼이 가장 느리게 바뀐다 → 입력이 많으면 앞 컬럼의 값이 예산 안에 안 나옴
        # (v1.4 CM19 실측). 못 찾은 분기·규칙은 이미 찾은 행에서 그 분기·규칙의 컬럼만 바꿔 다시 찾는다
        for w in [w for w in wanted if w not in found]:
            if self.cols[t][c]["derivation"] == "COMPARE_STATUS":
                x = next((x for x in self.cmps[(t, c)] if x["cmp_id"] == w), None)
                cw = self.rule_cols(x) if x else []
            else:
                cw = self.branch_cols(self.branches[(t, c)].get(w, []))
            cw = [x for x in dict.fromkeys(cw) if x in ins]
            for base, _ in list(found.values()):
                hit = None
                for combo in itertools.product(*[self.candidates(t, c, x) for x in cw]):
                    row = dict(base, **dict(zip(cw, combo)))
                    try:
                        key, val = outcome_fn(t, c, row)
                    except (ValueError, ArithmeticError, TypeError):
                        continue
                    if key == w:
                        hit = (row, val)
                        break
                if hit:
                    found[w] = hit
                    break
        return ins, found

    # ---------- 생성
    def level_view(self, t, c):
        L = self.m["levels"][f"{t}.{c}"]
        views = self.m["level_views"][t]
        v = next(n for n, l in views if l == L)
        prev = [n for n, l in views if l < L]
        if not prev:
            raise ValueError(f"{t}.{c}: 아래 레벨 뷰 없음 (기준 소스 직접) — 생성기 규칙 위반")
        return v, prev[-1]

    def keys(self, t):
        return [c for c, r in self.cols[t].items() if r["key_flag"] == "Y"]

    def key_val(self, t, k, i):
        d = self.dt(t, k)
        ln = self.cols[t][k]["length"]
        if d == "NUMC":
            return str(i).zfill(int(ln))
        if d in ("INT",):
            return str(i)
        return f"UT{i:02d}"[: int(ln) if ln.isdigit() else 20]

    def el(self, t, c):
        return self.m["elements"][f"{t}.{c}"].lower()

    # ---------- 우선순위·경계 (돌연변이 테스트에서 놓친 유형을 잡기 위해 추가)
    def step(self, t, col):
        ln = str(self.cols[t][col]["length"])
        dec = int(ln.split(",")[1]) if "," in ln else 0
        return Decimal(1).scaleb(-dec)

    def rule_cols(self, x):
        cs = [x["left_column"]]
        if x["right_type"] == "COLUMN":
            cs.append(x["right_value"])
        return cs

    def branch_cols(self, conds):
        cs = []
        for x in conds:
            if x["cond_column"] != "ELSE":
                cs.append(x["cond_column"])
            if x.get("value_type") == "COLUMN":
                cs.append(x["value1"])
        return cs

    def fail_list(self, t, c, row):
        return [x["cmp_id"] for x in self.cmps[(t, c)] if not self.rule_holds(t, x, row)]

    def precedence(self, t, c, found):
        """i 앞 j: i 와 j 가 동시에 걸리는 행 → 결과는 i. 순서를 바꾸는 실수를 잡는다.
        i 가 먼저 걸리는 행(found[i])에서 출발해 j 의 컬럼만 후보로 바꿔 본다."""
        out, skipped = [], 0
        if self.cols[t][c]["derivation"] == "COMPARE_STATUS":
            order = [x["cmp_id"] for x in self.cmps[(t, c)]]
            cols_of = {x["cmp_id"]: self.rule_cols(x) for x in self.cmps[(t, c)]}
            def both(row, i, j):
                f = self.fail_list(t, c, row)
                return bool(f) and f[0] == i and j in f
        else:
            br = self.branches[(t, c)]
            order = [b for b in sorted(br) if br[b][0]["cond_column"] != "ELSE"]
            cols_of = {b: self.branch_cols(br[b]) for b in order}
            def both(row, i, j):
                return self.eval_case(t, c, row)[0] == i and all(self.cond_holds(t, x, row) for x in br[j])
        for ii, i in enumerate(order):
            if i not in found:
                continue
            for j in order[ii + 1:]:
                base = found[i][0]
                cj = [x for x in dict.fromkeys(cols_of[j]) if x in base]
                hit = None
                for combo in itertools.product(*[self.candidates(t, c, x) for x in cj]):
                    row = dict(base, **dict(zip(cj, combo)))
                    try:
                        if both(row, i, j):
                            hit = row
                            break
                    except (ValueError, ArithmeticError, TypeError):
                        continue
                if hit:
                    out.append((f"{i}>{j}", hit))
                else:
                    skipped += 1
        return out, skipped

    def boundaries(self, t, c, found):
        """허용오차 = 경계 정확히 / 한 단위 초과, 크기 비교 = 같은 값."""
        out = []
        if self.cols[t][c]["derivation"] == "COMPARE_STATUS":
            for x in self.cmps[(t, c)]:
                k = x["cmp_id"]
                if k not in found or x["check"] not in ("TOL_ABS", "TOL_PCT") or x["right_type"] != "COLUMN":
                    continue
                base, l, r = found[k][0], x["left_column"], x["right_value"]
                rv = base[r] if base[r] != 0 else Decimal("1.000")
                tol = Decimal(x["tolerance"])
                edge = rv + tol if x["check"] == "TOL_ABS" else rv * (1 + tol / 100)
                stp = self.step(t, l)
                edge = edge.quantize(stp)
                out.append((f"{k} 경계=", dict(base, **{r: rv, l: edge})))
                out.append((f"{k} 경계+", dict(base, **{r: rv, l: edge + stp})))
        else:
            for b, conds in self.branches[(t, c)].items():
                if b not in found:
                    continue
                for x in conds:
                    if x["cond_column"] == "ELSE" or x["operator"] not in ("GT", "GE", "LT", "LE"):
                        continue
                    base = found[b][0]
                    eq = self.norm(t, x["cond_column"], self.value(t, x["value_type"], x["value1"], base))
                    out.append((f"분기 {b} {x['cond_column']} 경계=", dict(base, **{x["cond_column"]: eq})))
        return out

    # ---------- CALC: 산식 · 0 나누기 · 반올림 경계
    def calc_refs(self, t, c):
        return [x for x in dict.fromkeys(re.findall(r"[A-Z_][A-Z0-9_]*", self.cols[t][c]["expression"])) if x in self.cols[t]]

    def eval_calc(self, t, c, row):
        r = self.cols[t][c]
        e = r["expression"]
        divs = [x for x in re.findall(r"/\s*([A-Z_][A-Z0-9_]*)", e) if x in self.cols[t]]
        if any(row[x] == 0 for x in divs):
            return "ZERO", self.lit(r["zero_div"]) if present(r.get("zero_div")) else None
        row = {k: v for k, v in row.items() if k in self.calc_refs(t, c)}
        for x in sorted(self.calc_refs(t, c), key=len, reverse=True):
            e = re.sub(rf"\b{x}\b", f"Decimal('{row[x]}')", e)
        v = eval(e, {"Decimal": Decimal, "__builtins__": {}})
        ln = str(r["length"])
        if r.get("rounding") == "ROUND_HALF_UP" and "," in ln:
            v = Decimal(v).quantize(Decimal(1).scaleb(-int(ln.split(",")[1])), rounding=ROUND_HALF_UP)
        elif self.dt(t, c) == "INT":
            v = int(v)
        elif self.dt(t, c) == "NUMC":
            v = str(int(v)).zfill(int(ln))
        return "CALC", v

    def calc_cases(self, t, c):
        refs = self.calc_refs(t, c)
        r = self.cols[t][c]
        e = r["expression"]
        num = lambda x: self.dt(t, x) in ("QUAN", "CURR", "DEC", "INT", "NUMC")
        if not all(num(x) for x in refs):
            raise ValueError(f"{t}.{c}: 숫자 아닌 입력")
        # 입력마다 다른 값 (7, 3, 5 …): 피연산자가 뒤바뀌거나 빠지면 결과가 달라지게
        pr = [7, 3, 5, 11, 13, 17]
        base = {x: (Decimal(pr[i % 6]) if self.dt(t, x) not in ("INT", "NUMC") else pr[i % 6]) for i, x in enumerate(refs)}
        cases = [("기본", dict(base), "기본")]
        divs = [x for x in dict.fromkeys(re.findall(r"/\s*([A-Z_][A-Z0-9_]*)", e)) if x in self.cols[t]]
        for x in divs:
            cases.append((f"0 나누기 {x}=0", dict(base, **{x: Decimal("0") if self.dt(t, x) not in ("INT", "NUMC") else 0}), "0 나누기"))
        # 금액 입력: 통화 소수 자릿수가 2 가 아닌 통화(KRW)로도 같은 결과 (내부 형식 계산 — Z5U 실데이터 100배 결함 재발 방지)
        curs = {self.cols[t][x]["ref_column"] for x in refs if self.dt(t, x) == "CURR" and present(self.cols[t][x].get("ref_column"))}
        if curs and self.dt(t, c) == "CURR":
            cases.append(("통화 KRW (소수 0자리)", dict(base, **{k: "KRW" for k in curs}), "통화"))
        m = re.fullmatch(r"\s*([A-Z_][A-Z0-9_]*)\s*/\s*([A-Z_][A-Z0-9_]*)\s*", e)
        ln = str(r["length"])
        if m and r.get("rounding") == "ROUND_HALF_UP" and "," in ln:
            a, b = m.groups()
            s = int(ln.split(",")[1])
            sa = int(str(self.cols[t][a]["length"]).split(",")[1]) if "," in str(self.cols[t][a]["length"]) else 0
            if sa >= s:   # a / 2 = k + 0.5 ulp → HALF_UP 면 올림, HALF_EVEN·버림이면 다름
                q = Decimal(1).scaleb(-s)
                cases.append(("반올림 경계 (x.5 ulp → 올림)", dict(base, **{a: q * 3, b: Decimal("2")}), "경계"))
                cases.append(("반올림 경계 (x.5 ulp → 올림, 짝수)", dict(base, **{a: q * 5, b: Decimal("2")}), "경계"))
        return refs, cases

    def method(self, t, c):
        r = self.cols[t][c]
        d = r["derivation"]
        if d == "CALC":
            ins, cases = self.calc_cases(t, c)
            fn = self.eval_calc
            self.stats.append((f"{t}.{c}", 1, 0, 0, len(cases) - 1))
            return self.emit(t, c, d, ins, cases, fn)
        if d in ("CASE", "CRITICALITY"):
            wanted = sorted(self.branches[(t, c)])
            ins, found = self.search(t, c, self.eval_case, wanted)
            label = lambda k: f"분기 {k}"
            fn = self.eval_case
        else:
            wanted = [x["cmp_id"] for x in self.cmps[(t, c)]] + ["OK"]
            ins, found = self.search(t, c, self.eval_status, wanted)
            label = lambda k: k if k == "OK" else f"{k}"
            fn = self.eval_status
        for w in wanted:
            if w not in found:
                self.warn.append(f"{t}.{c} {label(w)}: 도달하는 입력 조합 없음 (앞 분기·규칙에 가려짐?) → 설계서 확인")
        cases = [(label(w), found[w][0], "기본") for w in wanted if w in found]
        prec, skipped = self.precedence(t, c, found)
        cases += [(f"우선 {k}" if d == "COMPARE_STATUS" else f"우선 분기 {k}", row, "우선순위") for k, row in prec]
        cases += [(k, row, "경계") for k, row in self.boundaries(t, c, found)]
        self.stats.append((f"{t}.{c}", sum(1 for x in cases if x[2] == "기본"), len(prec), skipped,
                           sum(1 for x in cases if x[2] == "경계")))
        return self.emit(t, c, d, ins, cases, fn)

    def emit(self, t, c, d, ins, cases, fn):
        v, p = self.level_view(t, c)
        keys = self.keys(t)
        rows, asserts = [], []
        for i, (lab, row, kind) in enumerate(cases, 1):
            val = fn(t, c, row)[1]
            kv = {k: self.key_val(t, k, i) for k in keys}
            for k in keys:   # 키가 입력이면 케이스 값을 키에 (덮어쓰면 입력이 사라짐 — GSCM BOM_ITEM_NO = ITEM_SEQ * 10 에서 발견)
                if k in row:
                    kv[k] = str(row[k]).zfill(int(self.cols[t][k]["length"])) if self.dt(t, k) == "NUMC" else str(row[k])
            fields = [f"{self.el(t, k)} = '{kv[k]}'" for k in keys]
            for x in list(ins) + [k for k in row if k not in ins]:
                if x in keys:
                    continue
                fields.append(f"{self.el(t, x)} = {Val.abap(self.dt(t, x), row[x])}")
            rows.append("      ( " + "\n        ".join(fields) + " )")  # ABAP 줄 255자 제한
            cond = " ".join(f"{self.el(t, k)} = '{kv[k]}'" for k in keys)
            exp = self.expected_abap(t, c, val)
            tag = f"{t}.{c} {lab}"[:60]
            if self.dt(t, c) in ("QUAN", "CURR", "DEC"):   # 숫자는 값으로 비교 (문자열은 소수 자릿수 표기가 다름)
                chk = f"act = CONV decfloat34( r{i}-{self.el(t, c)} ) exp = CONV decfloat34( '{val}' )"
            else:
                chk = f"act = condense( CONV string( r{i}-{self.el(t, c)} ) ) exp = condense( {exp} )"
            asserts.append(f"    READ TABLE res INTO DATA(r{i}) WITH KEY {cond}.\n"
                           f"    cl_abap_unit_assert=>assert_subrc( msg = '{tag}: 행 없음' ).\n"
                           f"    cl_abap_unit_assert=>assert_equals( {chk} msg = '{tag}' ).")
            self.design.append((f"{t}.{c}", f"{kind}: {lab}", ", ".join(f"{x}={self.show(t, x, row[x])}" for x in row),
                                self.show_val(val)))
        name = f"{t}_{c}".lower()[:30]
        src = (f"  METHOD {name}.\n"
               f"    \" 설계서 {t}.{c} ({d}) — 뷰 {v}, 입력 double {p}\n"
               f"    DATA(today) = cl_abap_context_info=>get_system_date( ).\n"
               f"    DATA inp TYPE STANDARD TABLE OF {p.lower()} WITH EMPTY KEY.\n"
               f"    inp = VALUE #(\n" + "\n".join(rows) + " ).\n"
               f"    env( '{v}' )->insert_test_data( inp ).\n"
               f"    SELECT * FROM {v.lower()} INTO TABLE @DATA(res).\n"
               + "\n".join(asserts) + "\n  ENDMETHOD.\n")
        return name, v, src

    def expected_abap(self, t, c, val):
        if isinstance(val, int) and self.dt(t, c) == "DATS":
            return f"CONV string( CONV d( today + {val} ) )" if val >= 0 else f"CONV string( CONV d( today - {-val} ) )"
        if isinstance(val, Decimal):
            return f"CONV string( CONV decfloat34( '{val}' ) )"
        return "`" + str(val) + "`"

    @staticmethod
    def show_val(v):
        return f"'{v}'" if isinstance(v, str) else str(v)

    def show(self, t, c, v):
        if self.dt(t, c) == "DATS":
            return "오늘" if v == 0 else f"오늘{v:+d}"
        return self.show_val(v)

    def build(self, cls, tables=None):
        """CDS test environment 는 테스트 클래스당 1개만 만들 수 있다 (CX_CDS_FAILURE
        "Creation of CDS test environment is possible only once per test class").
        → 로직 뷰마다 로컬 테스트 클래스 1개 (testclasses include), 글로벌 클래스는 빈 껍데기."""
        by_view = {}
        for t in self.cols:
            if tables and t not in tables:
                continue
            for c, r in self.cols[t].items():
                if r["derivation"] == "CALC":
                    try:
                        self.calc_refs(t, c) and self.calc_cases(t, c)
                    except ValueError as ex:
                        self.warn.append(f"{ex} → 생략")
                        continue
                    if not self.calc_refs(t, c):
                        continue
                    n, v, src = self.method(t, c)
                    by_view.setdefault(v, []).append((n, src))
                    continue
                if r["derivation"] in ("CASE", "CRITICALITY", "COMPARE_STATUS"):
                    if r["derivation"] == "CASE" and any(
                            x.get("value_type") == "SYSTEM" and x["value1"] != "$SY.DATUM"
                            for b in self.branches[(t, c)].values() for x in b):
                        self.warn.append(f"{t}.{c}: SYSTEM 값 미지원 → 생략")
                        continue
                    n, v, src = self.method(t, c)
                    by_view.setdefault(v, []).append((n, src))
        main = (f'"! GENERATED by tools/spec-gen/gen_aunit.py — 테스트는 testclasses include 의 로컬 클래스\n'
                f'"! (로직 뷰마다 1개: CDS test environment 는 테스트 클래스당 1개)\n'
                f"CLASS {cls.lower()} DEFINITION PUBLIC FINAL CREATE PRIVATE.\n"
                f"ENDCLASS.\n\nCLASS {cls.lower()} IMPLEMENTATION.\nENDCLASS.\n")
        parts = ['" GENERATED by tools/spec-gen/gen_aunit.py — 설계서 5-1 분기·5-2 비교규칙마다 1행 (손으로 고치지 말 것)']
        for i, (v, ms) in enumerate(by_view.items(), 1):
            lc = f"ltc_{i:02d}"
            decl = "\n".join(f"    METHODS {n} FOR TESTING." for n, _ in ms)
            body = "\n".join(src.replace(f"env( '{v}' )->", "env->") for _, src in ms)
            parts.append(f'''
"! @testing {v}
CLASS {lc} DEFINITION FINAL FOR TESTING RISK LEVEL HARMLESS DURATION SHORT.
  PRIVATE SECTION.
    CLASS-DATA env TYPE REF TO if_cds_test_environment.
    CLASS-METHODS class_setup.
    CLASS-METHODS class_teardown.
    METHODS setup.
{decl}
ENDCLASS.

CLASS {lc} IMPLEMENTATION.
  METHOD class_setup.
    env = cl_cds_test_environment=>create( i_for_entity = '{v}' ).
  ENDMETHOD.

  METHOD class_teardown.
    env->destroy( ).
  ENDMETHOD.

  METHOD setup.
    env->clear_doubles( ).
  ENDMETHOD.

{body}ENDCLASS.
''')
        nm = sum(len(ms) for ms in by_view.values())
        return main, "\n".join(parts), nm, len(self.design)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--class", dest="cls", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    spec = tobe_map.load(a.spec)
    if spec.get("result") != "PASS":
        sys.exit("설계서 검사 결과가 PASS 가 아님 — 생성하지 않음")
    g = AUnit(spec, json.load(open(a.manifest, encoding="utf-8")))
    main_src, tests, nm, nr = g.build(a.cls)
    os.makedirs(a.out, exist_ok=True)
    open(os.path.join(a.out, a.cls.lower() + ".clas.abap"), "w", encoding="utf-8").write(main_src)
    open(os.path.join(a.out, a.cls.lower() + ".clas.testclasses.abap"), "w", encoding="utf-8").write(tests)
    print(f"{a.cls}: {nm} test methods, {nr} rows")
    for w in g.warn:
        print("WARN", w)
    if a.report:
        L = [f"# 생성 ABAP Unit 테스트 설계 ({a.cls})", "",
             "설계서 5-1·5-2 를 직접 평가해서 고른 입력과 기대값. 행마다 테스트 1건.", "",
             "| 컬럼 | 분기·규칙 | 입력 | 기대값 |", "|---|---|---|---|"]
        L += [f"| {c} | {b} | {i} | {e} |" for c, b, i, e in g.design]
        L += ["", "## 컬럼별 행 수", "", "| 컬럼 | 기본 | 우선순위 | 우선순위 불가(동시에 걸릴 수 없음) | 경계 |", "|---|---|---|---|---|"]
        L += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in g.stats]
        if g.warn:
            L += ["", "## 경고", ""] + [f"- {w}" for w in g.warn]
        open(a.report, "w", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
