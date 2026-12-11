"""RAP 전환 설계서 검사기. ERROR 가 하나라도 있으면 FAIL (exit 1).

  python tools/spec-check/check_spec.py 설계서.xlsx
  python tools/spec-check/check_spec.py 설계서.xlsx --json out.json   # 정규화된 설계서 + 결과 (개발 입력용)
  python tools/spec-check/check_spec.py 설계서.xlsx --report out.md   # 결과 마크다운
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import (BANNED_WORDS, CODES, DATA_ROW, KEY_ROW, OVERVIEW, RULES, SHEETS,  # noqa: E402
                    SYS_FIELDS)

STR_RE = re.compile(r"'[^']*'")
FIELD_RE = re.compile(r"(?<![\w$.])([A-Z][A-Z0-9_]*)\.([A-Z][A-Z0-9_]*)\b")
PARAM_RE = re.compile(r"\$P\.([A-Za-z0-9_]+)")
SYS_RE = re.compile(r"\$SY\.([A-Za-z0-9_]+)")
DR_RE = re.compile(r"(?<![\w.])DR\d{2,}\b")
ID_RE = re.compile(r"^(DS|DR|BR|WR|TC|ISS|M)\d{2,}$")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")
QUERY_BO = {"QUERY_ONLY_CDS", "CUSTOM_ENTITY"}
READABLE = {"TABLE", "DB_VIEW", "CDS_VIEW"}


def norm(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def present(v):
    return v not in ("", "-")


def split_list(v):
    return [x.strip() for x in v.split(",") if x.strip()] if present(v) else []


def refs(text):
    t = STR_RE.sub("''", text or "")
    return dict(fields=FIELD_RE.findall(t), params=PARAM_RE.findall(t), sys=SYS_RE.findall(t),
                drs=DR_RE.findall(t))


def is_literal(v):
    return bool(re.fullmatch(r"'[^']*'", v)) or bool(NUM_RE.match(v))


class Checker:
    def __init__(self, path):
        self.path = path
        self.wb = load_workbook(path, data_only=True)
        self.findings = []
        self.ov = {}
        self.rows = {}
        self.used_fields = set()
        self.used_params = set()
        self.used_drs = set()
        self.used_msgs = set()

    # ------------------------------------------------------------ 공통
    def add(self, sev, rule, loc, msg):
        self.findings.append(dict(severity=sev, rule=rule, loc=loc, msg=msg))

    def err(self, rule, loc, msg):
        self.add("ERROR", rule, loc, msg)

    def warn(self, rule, loc, msg):
        self.add("WARN", rule, loc, msg)

    def load(self):
        if "1_개요" in self.wb.sheetnames:
            ws = self.wb["1_개요"]
            for r in range(DATA_ROW, ws.max_row + 1):
                k = norm(ws.cell(r, 2).value)
                if k:
                    self.ov[k] = (norm(ws.cell(r, 3).value), f"1_개요!C{r}")
        else:
            self.err("G07", "1_개요", "시트 없음")
        for name, spec in SHEETS.items():
            out = []
            self.rows[name] = out
            if name not in self.wb.sheetnames:
                self.err("G07", name, "시트 없음")
                continue
            ws = self.wb[name]
            keys = {}
            for c in range(1, ws.max_column + 1):
                k = norm(ws.cell(KEY_ROW, c).value)
                if k:
                    keys[k] = c
            missing = [c.key for c in spec["cols"] if c.key not in keys]
            if missing:
                self.err("G07", f"{name}!{KEY_ROW}행", f"컬럼 키 없음: {', '.join(missing)} (5행 수정 금지)")
            for r in range(DATA_ROW, ws.max_row + 1):
                row = {k: norm(ws.cell(r, c).value) for k, c in keys.items()}
                if not any(row.values()):
                    continue
                row["_loc"] = {k: f"{name}!{get_column_letter(c)}{r}" for k, c in keys.items()}
                row["_row"] = f"{name}!{r}행"
                out.append(row)

    def L(self, row, key):
        return row["_loc"].get(key, row["_row"])

    def generic(self):
        for key, label, req, codes, pat, _ in OVERVIEW:
            v, loc = self.ov.get(key, ("", "1_개요"))
            if req == "Y" and not present(v) and not (key == "tcode" and v == "-"):
                self.err("G01", loc, f"{label} 비어 있음")
            elif present(v):
                if codes and v not in [c for c, _ in CODES[codes]]:
                    self.err("G03", loc, f"{label} '{v}' 은(는) 코드표에 없음")
                if pat and not re.match(pat, v):
                    self.err("G04", loc, f"{label} '{v}' 형식 오류 ({pat})")
        for name, spec in SHEETS.items():
            for row in self.rows[name]:
                for c in spec["cols"]:
                    v, loc = row.get(c.key, ""), self.L(row, c.key)
                    if c.req == "Y" and v == "":
                        self.err("G01", loc, f"[{c.label}] 필수")
                        continue
                    if v == "-" and c.req == "Y" and not c.dash:
                        self.err("G02", loc, f"[{c.label}] 에 '-' 불가")
                        continue
                    if not present(v):
                        continue
                    if c.codes and v not in [x for x, _ in CODES[c.codes]]:
                        self.err("G03", loc, f"[{c.label}] '{v}' 은(는) 코드표({c.codes})에 없음")
                    if c.pattern and not re.match(c.pattern, v):
                        self.err("G04", loc, f"[{c.label}] '{v}' 형식 오류 ({c.pattern})")
        # 금지 표현
        for name in list(SHEETS) + ["1_개요"]:
            if name == "12_변경이력":
                continue
            cells = []
            if name == "1_개요":
                cells = [(v, loc) for v, loc in self.ov.values()]
            else:
                for row in self.rows[name]:
                    cells += [(v, row["_loc"][k]) for k, v in row.items() if not k.startswith("_")]
            for v, loc in cells:
                for w in BANNED_WORDS:
                    if w.lower() in v.lower():
                        self.err("G05", loc, f"모호한 표현 '{w}' — 확정하거나 11_이슈결정 에 OPEN 으로 등록")
                        break

    def need(self, row, key, cond_desc):
        if not present(row.get(key, "")):
            sh = SHEETS.get(row["_row"].split("!")[0], {"cols": []})
            col = next((c.label for c in sh["cols"] if c.key == key), key)
            self.err("G08", self.L(row, key), f"[{col}] 필수: {cond_desc}")
            return False
        return True

    def unique(self, name, key):
        idx, seen = {}, set()
        for row in self.rows[name]:
            v = row.get(key, "")
            if not present(v):
                continue
            if v in seen:
                self.err("G06", self.L(row, key), f"ID 중복: {v}")
            seen.add(v)
            idx[v] = row
        return idx

    # ------------------------------------------------------------ 참조 검사
    def field_ok(self, alias, field, loc, avail=None, rule="DS06"):
        """alias.field 유효성. avail: {alias: None(모든 필드) | set(필드)}"""
        self.used_fields.add((alias, field))
        if alias not in self.src and alias not in self.agg_results:
            self.err("G07", loc, f"별칭 '{alias}' 이(가) 2_소스객체 에 없음 ({alias}.{field})")
            return False
        if alias in self.agg_results and field not in self.agg_results[alias]:
            self.err("G07", loc, f"{alias} 의 집계 결과 필드 '{field}' 없음 (4-3)")
            return False
        if avail is not None:
            if alias not in avail:
                self.err(rule, loc, f"{alias}.{field}: 이 단계에서 사용할 수 없는 별칭 (사용 가능: {', '.join(sorted(avail))})")
                return False
            if avail[alias] is not None and field not in avail[alias]:
                self.err(rule, loc, f"{alias}.{field}: 집계 이후에는 GROUP_BY 필드만 사용 가능")
                return False
        return True

    def check_refs(self, text, loc, avail=None, allowed_drs=True):
        r = refs(text)
        for a, f in r["fields"]:
            self.field_ok(a, f, loc, avail)
        for p in r["params"]:
            self.used_params.add(p)
            if p not in self.sel:
                self.err("G07", loc, f"$P.{p} 이(가) 3_선택조건 에 없음")
        for s in r["sys"]:
            if s not in SYS_FIELDS:
                self.err("G07", loc, f"$SY.{s} 은(는) 허용 시스템 필드가 아님 ({', '.join(sorted(SYS_FIELDS))})")
        for d in r["drs"]:
            self.used_drs.add(d)
            if d not in self.dr:
                self.err("G07", loc, f"{d} 이(가) 6_파생규칙 에 없음")
        return r

    def single_ref(self, v, loc, avail=None):
        m = re.fullmatch(r"([A-Z][A-Z0-9_]*)\.([A-Z][A-Z0-9_]*)", v)
        if not m:
            self.err("G04", loc, f"'{v}' 는 ALIAS.FIELD 형식이 아님")
            return None
        self.field_ok(m.group(1), m.group(2), loc, avail)
        return m.group(1), m.group(2)

    def value_check(self, row, vt_key, v_key, loc_row, avail):
        """값 유형에 맞는 값인지 (FC/DRC 공용)"""
        vt, v = row.get(vt_key, ""), row.get(v_key, "")
        loc = self.L(loc_row, v_key)
        if not present(v):
            return
        if vt == "FIELD":
            self.single_ref(v, loc, avail)
        elif vt == "PARAM":
            m = re.fullmatch(r"\$P\.([A-Za-z0-9_]+)", v)
            if not m:
                self.err("FC01", loc, f"값 유형 PARAM 인데 '{v}' 는 $P.이름 형식이 아님")
            else:
                self.check_refs(v, loc)
        elif vt == "SYSTEM":
            if not re.fullmatch(r"\$SY\.[A-Z]+", v):
                self.err("FC01", loc, f"값 유형 SYSTEM 인데 '{v}' 는 $SY.필드 형식이 아님")
            else:
                self.check_refs(v, loc)
        elif vt == "CONST":
            parts = split_list(v) if row.get("operator") == "IN_LIST" else [v]
            for p in parts:
                if not is_literal(p):
                    self.err("FC01", loc, f"리터럴 '{p}' 는 작은따옴표 문자열 또는 숫자여야 함")

    # ------------------------------------------------------------ 시트별 검사
    def run(self):
        self.load()
        self.generic()
        self.src = self.unique("2_소스객체", "alias")
        self.sel = self.unique("3_선택조건", "name")
        self.steps = self.unique("4_데이터흐름", "step_id")
        self.outs = self.unique("5_출력", "output_id")
        self.dr = self.unique("6_파생규칙", "dr_id")
        self.br = self.unique("7_업무규칙", "br_id")
        self.wr = self.unique("8_DB변경", "wr_id")
        self.msg = self.unique("9_메시지", "msg_id")
        self.iss = self.unique("11_이슈결정", "iss_id")
        self.agg_results = defaultdict(set)
        for row in self.rows["4-3_집계"]:
            if present(row.get("result_name", "")) and row.get("agg_type") != "GROUP_BY":
                self.agg_results[row["step_id"]].add(row["result_name"])
        self.agg_results = dict(self.agg_results)
        self.check_overview()
        self.check_src()
        self.check_sel()
        self.check_flow()
        self.check_output()
        self.check_dr()
        self.check_br()
        self.check_wr()
        self.check_msg()
        self.check_tc()
        self.check_iss()
        self.check_usage()
        return self

    def check_overview(self):
        pt = self.ov.get("process_type", ("", ""))[0]
        bo, bo_loc = self.ov.get("tobe_bo_type", ("", "1_개요"))
        draft, d_loc = self.ov.get("draft", ("", "1_개요"))
        if pt == "READ_ONLY" and self.rows["8_DB변경"]:
            self.err("OV01", bo_loc, "처리 유형 READ_ONLY 인데 8_DB변경 에 행이 있음")
        if pt in ("CREATE_CHANGE", "MIXED") and bo in QUERY_BO:
            self.err("OV01", bo_loc, f"처리 유형 {pt} 인데 조회 전용 구현 유형 {bo}")
        if bo in QUERY_BO and draft == "Y":
            self.err("OV02", d_loc, "조회 전용 구현 유형에서 Draft=Y 불가")
        if not self.rows["5_출력"] and not self.rows["8_DB변경"]:
            self.err("G08", "5_출력", "출력(5_출력)도 DB 변경(8_DB변경)도 없음 → 프로그램 결과가 정의되지 않음")
        if not self.rows["4_데이터흐름"] and self.rows["5_출력"]:
            self.err("G08", "4_데이터흐름", "출력이 있는데 데이터 흐름이 없음")
        hist = [r["version"] for r in self.rows["12_변경이력"] if present(r.get("version", ""))]
        ver, v_loc = self.ov.get("version", ("", "1_개요"))
        if hist and ver and hist[-1] != ver:
            self.warn("G07", v_loc, f"버전 {ver} 이(가) 12_변경이력 최신 {hist[-1]} 과 다름")

    def check_src(self):
        for a, row in self.src.items():
            if row.get("cloud_status") in ("NOT_RELEASED", "DEPRECATED"):
                if not present(row.get("tobe_object", "")):
                    self.err("SRC01", self.L(row, "tobe_object"), f"{a} ({row.get('object_name')}) 은(는) 릴리스 안 됨 → To-Be 대체 객체 필수")
                self.need(row, "tobe_status", "대체 객체가 있으면")
        self.sfm = {}
        for row in self.rows["2-1_필드매핑"]:
            a, f = row.get("alias", ""), row.get("asis_field", "")
            if a and a not in self.src:
                self.err("G07", self.L(row, "alias"), f"별칭 {a} 이(가) 2_소스객체 에 없음")
            if (a, f) in self.sfm:
                self.err("G06", self.L(row, "asis_field"), f"{a}.{f} 매핑 중복")
            self.sfm[(a, f)] = row
            if present(row.get("conversion", "")) and row["conversion"] != "NONE":
                self.need(row, "conversion_rule", "값 변환이 NONE 이 아니면")

    def check_sel(self):
        for n, row in self.sel.items():
            rf = row.get("ref_field", "")
            if "." in rf:
                self.single_ref(rf, self.L(row, "ref_field"))
            if present(row.get("default", "")):
                self.check_refs(row["default"], self.L(row, "default"))
            st = row.get("sel_type")
            if st == "SELECT_OPTIONS":
                self.need(row, "selopt_restrict", "SELECT_OPTIONS 이면")
            if st == "RADIOBUTTON":
                self.need(row, "radio_group", "RADIOBUTTON 이면")
            cr = row.get("check_rule", "")
            if present(cr):
                for b in split_list(cr):
                    if b not in self.br:
                        self.err("G07", self.L(row, "check_rule"), f"{b} 이(가) 7_업무규칙 에 없음")
            if row.get("tobe_impl") == "REMOVED":
                self.need(row, "removal_reason", "To-Be REMOVED 이면")
            elif present(row.get("tobe_impl", "")):
                self.need(row, "tobe_element", "To-Be 가 REMOVED 가 아니면")

    def check_flow(self):
        order = list(self.steps)
        self.avail, self.grain, self.right_aliases = {}, {}, {}
        jc = defaultdict(list)
        fc = defaultdict(list)
        ag = defaultdict(list)
        for r in self.rows["4-1_조인조건"]:
            jc[r.get("step_id", "")].append(r)
        for r in self.rows["4-2_필터조건"]:
            fc[r.get("step_id", "")].append(r)
        for r in self.rows["4-3_집계"]:
            ag[r.get("step_id", "")].append(r)
        for sid in list(jc) + list(fc) + list(ag):
            if sid and sid not in self.steps:
                rows = jc.get(sid) or fc.get(sid) or ag.get(sid)
                self.err("G07", self.L(rows[0], "step_id"), f"단계 {sid} 이(가) 4_데이터흐름 에 없음")
        consumed = set()

        def input_avail(inp, row, key, kinds=READABLE, allow_alias=True, allow_ds=True):
            loc = self.L(row, key)
            if allow_ds and inp in self.steps:
                if order.index(inp) >= order.index(row["step_id"]):
                    self.err("DS01", loc, f"{inp} 은(는) 앞 단계가 아님 (순서/순환 오류)")
                    return {}
                consumed.add(inp)
                return dict(self.avail.get(inp, {}))
            if allow_alias and inp in self.src:
                if kinds and self.src[inp].get("object_type") not in kinds:
                    self.err("DS01", loc, f"{inp} 객체 유형 {self.src[inp].get('object_type')} 은(는) 이 위치에 올 수 없음")
                return {inp: None}
            self.err("DS01", loc, f"입력 '{inp}' 이(가) 앞 단계 DS ID 또는 소스 별칭이 아님")
            return {}

        for sid in order:
            row = self.steps[sid]
            t = row.get("step_type", "")
            left = row.get("left_input", "")
            avail, right_al = {}, set()
            if t == "READ":
                avail = input_avail(left, row, "left_input", allow_ds=False)
            elif present(left):
                avail = input_avail(left, row, "left_input", allow_alias=False)
            if t in ("JOIN", "UNION", "FM_CALL") and self.need(row, "right_input", f"{t} 이면"):
                kinds = READABLE if t == "JOIN" else {"FUNCTION", "BAPI", "CLASS"}
                ra = input_avail(row["right_input"], row, "right_input", kinds=kinds,
                                 allow_alias=(t != "UNION"), allow_ds=(t != "FM_CALL"))
                right_al = set(ra)
                avail.update(ra)
            if t == "JOIN":
                self.need(row, "join_type", "JOIN 이면")
                self.need(row, "cardinality", "JOIN 이면")
                if row.get("join_type") == "LEFT_OUTER":
                    self.need(row, "no_match_handling", "LEFT_OUTER 이면")
                if not jc.get(sid):
                    self.err("DS02", self.L(row, "step_id"), f"{sid} JOIN 인데 4-1 조인 조건 없음")
                if row.get("cardinality") == "N:M":
                    self.warn("DS04", self.L(row, "cardinality"), "N:M 조인: 행 폭증. 설명에 의도와 grain 근거 필요")
            if t == "FILTER" and not fc.get(sid):
                self.err("DS02", self.L(row, "step_id"), f"{sid} FILTER 인데 4-2 조건 없음")
            if t == "AGGREGATE":
                if not ag.get(sid):
                    self.err("DS02", self.L(row, "step_id"), f"{sid} AGGREGATE 인데 4-3 없음")
                gb = defaultdict(set)
                for a in ag.get(sid, []):
                    if a.get("agg_type") == "GROUP_BY" and "." in a.get("field", ""):
                        al, f = a["field"].split(".", 1)
                        gb[al].add(f)
                avail = {**{al: fs for al, fs in gb.items()}, sid: None}
            if row.get("asis_method") == "FOR_ALL_ENTRIES":
                self.need(row, "fae_empty_handling", "As-Is FOR_ALL_ENTRIES 이면 (빈 드라이버 테이블 = 전건 조회 버그)")
            if t == "DEDUP":
                self.need(row, "dedup_keys", "DEDUP 이면")
            self.avail[sid] = avail
            self.right_aliases[sid] = right_al
            # grain
            g = set()
            for x in split_list(row.get("grain", "")):
                r = self.single_ref(x, self.L(row, "grain"), avail if t != "AGGREGATE" else None)
                if r:
                    g.add(r)
            self.grain[sid] = g
            lg = self.grain.get(left, set()) if left in self.steps else set()
            card = row.get("cardinality", "")
            loc = self.L(row, "grain")
            if t == "JOIN" and lg:
                if card in ("1:1", "N:1") and g != lg:
                    self.err("DS03", loc, f"{card} 조인은 grain 이 그대로여야 함: {fmt(lg)}")
                if card in ("1:N", "N:M"):
                    if not lg <= g or not any(a in right_al for a, _ in g):
                        self.err("DS03", loc, f"{card} 조인은 왼쪽 grain({fmt(lg)}) + 오른쪽 키가 grain 이어야 함")
            elif t in ("FILTER", "FM_CALL") and lg and g != lg:
                self.err("DS03", loc, f"{t} 는 grain 이 바뀌지 않음: {fmt(lg)}")
            elif t == "DEDUP":
                dk = {tuple(x.split(".", 1)) for x in split_list(row.get("dedup_keys", "")) if "." in x}
                if dk and g != dk:
                    self.err("DS03", loc, f"DEDUP 결과 grain 은 중복제거 키와 같아야 함: {fmt(dk)}")
            elif t == "AGGREGATE":
                gbs = {tuple(a["field"].split(".", 1)) for a in ag.get(sid, [])
                       if a.get("agg_type") == "GROUP_BY" and "." in a.get("field", "")}
                if g != gbs:
                    self.err("DS03", loc, f"AGGREGATE grain 은 GROUP_BY 필드와 같아야 함: {fmt(gbs)}")
            for x in split_list(row.get("dedup_keys", "")):
                self.single_ref(x, self.L(row, "dedup_keys"), avail)

        finals = {o.get("final_step") for o in self.outs.values()} | {w.get("row_source") for w in self.wr.values()}
        for sid in order:
            if sid not in consumed and sid not in finals:
                self.err("DS05", self.L(self.steps[sid], "step_id"), f"{sid} 결과를 아무 데서도 쓰지 않음 (최종 단계도 아님)")

        # 4-1 조인 조건
        for sid, rows in jc.items():
            st = self.steps.get(sid)
            if not st:
                continue
            if st.get("step_type") != "JOIN":
                self.err("JC01", self.L(rows[0], "step_id"), f"{sid} 은(는) JOIN 단계가 아님")
                continue
            right_al = self.right_aliases[sid]
            left_al = set(self.avail[sid]) - right_al
            linked = False
            for r in rows:
                lf = self.single_ref(r.get("left_field", ""), self.L(r, "left_field"), self.avail[sid]) \
                    if present(r.get("left_field", "")) else None
                rt, rv = r.get("right_type", ""), r.get("right_value", "")
                if not lf or not present(rv):
                    continue
                if rt == "FIELD":
                    rf = self.single_ref(rv, self.L(r, "right_value"), self.avail[sid])
                    if rf:
                        sides = {lf[0] in right_al, rf[0] in right_al}
                        if sides != {True, False}:
                            self.err("JC01", self.L(r, "left_field"), f"{lf[0]}.{lf[1]} = {rv}: 왼쪽 입력과 오른쪽 입력을 연결하지 않음")
                        else:
                            linked = True
                else:
                    self.value_check(dict(r, value_type=rt, value1=rv), "value_type", "value1", r, None)
                    if lf[0] not in right_al:
                        self.warn("JC01", self.L(r, "left_field"), f"상수 조건이 왼쪽 입력({lf[0]}) 에 걸림 → 4-2 필터로 옮기는 게 맞는지 확인")
            if not linked:
                self.err("JC01", self.L(rows[0], "step_id"), f"{sid}: 두 입력을 연결하는 FIELD 조건이 없음 (cross join)")

        # 4-2 필터 조건
        for sid, rows in fc.items():
            st = self.steps.get(sid)
            if not st:
                continue
            avail = self.avail[sid]
            is_join = st.get("step_type") == "JOIN"
            for r in rows:
                op, vt = r.get("operator", ""), r.get("value_type", "")
                f = self.single_ref(r["field"], self.L(r, "field"), avail) if present(r.get("field", "")) else None
                if op.startswith("IS_"):
                    if vt != "NONE":
                        self.err("FC01", self.L(r, "value_type"), f"{op} 는 값 유형 NONE")
                else:
                    self.need(r, "value1", f"연산자 {op}")
                    if vt == "NONE":
                        self.err("FC01", self.L(r, "value_type"), f"{op} 는 값이 필요 (NONE 불가)")
                if op in ("BT", "NOT_BT"):
                    self.need(r, "value2", "BT/NOT_BT 이면")
                pname = None
                if vt == "PARAM":
                    m = re.fullmatch(r"\$P\.([A-Za-z0-9_]+)", r.get("value1", ""))
                    pname = m.group(1) if m else None
                psel = self.sel.get(pname, {}) if pname else {}
                if op == "IN_SELOPT" and (vt != "PARAM" or psel.get("sel_type") != "SELECT_OPTIONS"):
                    self.err("FC01", self.L(r, "operator"), "IN_SELOPT 의 값은 SELECT_OPTIONS 파라미터($P.S_xxx)여야 함")
                if op != "IN_SELOPT" and psel.get("sel_type") == "SELECT_OPTIONS":
                    self.err("FC01", self.L(r, "operator"), f"{pname} 는 SELECT_OPTIONS → 연산자 IN_SELOPT")
                self.value_check(r, "value_type", "value1", r, avail)
                self.value_check(r, "value_type", "value2", r, avail)
                aw = r.get("apply_when", "")
                if present(aw) and aw != "ALWAYS":
                    rr = self.check_refs(aw, self.L(r, "apply_when"))
                    if not (rr["fields"] or rr["params"] or rr["sys"]):
                        self.err("BR02", self.L(r, "apply_when"), "적용 조건은 ALWAYS 또는 참조가 있는 식이어야 함")
                if vt == "PARAM" and self.need(r, "empty_param_handling", "값 유형 PARAM 이면"):
                    h = r["empty_param_handling"]
                    if psel.get("mandatory") == "Y" and h != "ERROR":
                        self.err("FC03", self.L(r, "empty_param_handling"), f"{pname} 는 필수 입력 → ERROR")
                    if psel.get("mandatory") == "N" and h == "ERROR":
                        self.err("FC03", self.L(r, "empty_param_handling"), f"{pname} 는 필수가 아님 → 빈 값 처리를 정해야 함")
                    if psel.get("sel_type") == "PARAMETER" and h == "IGNORE_CONDITION" and not present(r.get("desc", "")):
                        self.err("FC03", self.L(r, "empty_param_handling"),
                                 f"PARAMETERS {pname} 는 비어 있으면 초기값과 비교됨. IGNORE 라면 As-Is 의 분기(동적 WHERE/IF)를 설명에 기술")
                if is_join:
                    self.need(r, "position", "JOIN 단계 필터이면")
                    if (st.get("join_type") == "LEFT_OUTER" and f and f[0] in self.right_aliases[sid]
                            and r.get("position") == "WHERE" and op != "IS_NULL"):
                        self.warn("FC02", self.L(r, "position"),
                                  f"LEFT_OUTER 오른쪽 {f[0]}.{f[1]} 를 WHERE 로 필터 → 미일치 행이 빠져 INNER 와 같아짐. 의도면 INNER 로, 아니면 ON")

        # 4-3 집계
        for sid, rows in ag.items():
            st = self.steps.get(sid)
            if not st:
                continue
            if st.get("step_type") != "AGGREGATE":
                self.err("G07", self.L(rows[0], "step_id"), f"{sid} 은(는) AGGREGATE 단계가 아님")
                continue
            left = st.get("left_input", "")
            pre = self.avail.get(left, {})
            gbs = {r.get("field") for r in rows if r.get("agg_type") == "GROUP_BY"}
            for r in rows:
                fv = r.get("field", "")
                if fv == "*":
                    if r.get("agg_type") != "COUNT":
                        self.err("FC01", self.L(r, "field"), "* 는 COUNT 에만")
                elif present(fv):
                    self.single_ref(fv, self.L(r, "field"), pre)
                if r.get("value_kind") in ("AMOUNT", "QUANTITY") and r.get("agg_type") in ("SUM", "AVG", "MIN", "MAX"):
                    if self.need(r, "ref_field", "금액/수량 집계이면"):
                        if r["ref_field"] not in gbs:
                            self.err("AG01", self.L(r, "ref_field"), f"{r['ref_field']} 이(가) 같은 단계 GROUP_BY 에 없음 → 통화/단위가 다른 값이 합산됨")

    def check_output(self):
        ofs = defaultdict(list)
        for r in self.rows["5-1_출력필드"]:
            ofs[r.get("output_id", "")].append(r)
        for oid in ofs:
            if oid and oid not in self.outs:
                self.err("G07", self.L(ofs[oid][0], "output_id"), f"출력 {oid} 이(가) 5_출력 에 없음")
        for oid, o in self.outs.items():
            fs = o.get("final_step", "")
            if fs not in self.steps:
                self.err("G07", self.L(o, "final_step"), f"최종 단계 {fs} 이(가) 4_데이터흐름 에 없음")
                continue
            avail = self.avail.get(fs, {})
            g = {tuple(x.split(".", 1)) for x in split_list(o.get("grain", "")) if "." in x}
            if g != self.grain.get(fs, set()):
                self.err("OUT01", self.L(o, "grain"), f"출력 grain {fmt(g)} ≠ 최종 단계 {fs} grain {fmt(self.grain.get(fs, set()))}")
            for s in split_list(o.get("sort", "")):
                m = re.fullmatch(r"(\S+)\s+(ASC|DESC)", s)
                if not m:
                    self.err("G04", self.L(o, "sort"), f"정렬 '{s}' 는 'ALIAS.FIELD ASC|DESC' 형식")
                else:
                    self.single_ref(m.group(1), self.L(o, "sort"), avail)
            if o.get("tobe_ui") != "REMOVED":
                self.need(o, "tobe_cds", "To-Be UI 가 REMOVED 가 아니면")
            if not ofs.get(oid):
                self.err("G08", self.L(o, "output_id"), f"{oid} 의 5-1 출력 필드 없음")
            names = {}
            for r in ofs.get(oid, []):
                n = r.get("field_name", "")
                if n in names:
                    self.err("G06", self.L(r, "field_name"), f"필드명 중복 {n}")
                names[n] = r
            keysrc = set()
            for r in ofs.get(oid, []):
                st, src, loc = r.get("source_type", ""), r.get("source", ""), self.L(r, "source")
                ref = None
                if st == "DIRECT":
                    ref = self.single_ref(src, loc, avail)
                elif st == "DERIVED":
                    self.used_drs.add(src)
                    if src not in self.dr:
                        self.err("OUT04", loc, f"DERIVED 원천 {src} 이(가) 6_파생규칙 에 없음")
                elif st == "AGGREGATED":
                    if not re.fullmatch(r"DS\d{2,}\.[A-Z][A-Z0-9_]*", src):
                        self.err("OUT04", loc, "AGGREGATED 원천은 DSxx.결과필드")
                    else:
                        ref = self.single_ref(src, loc, avail)
                elif st == "PARAM":
                    if not re.fullmatch(r"\$P\.\w+", src):
                        self.err("OUT04", loc, "PARAM 원천은 $P.이름")
                    self.check_refs(src, loc)
                elif st == "CONSTANT" and not is_literal(src):
                    self.err("OUT04", loc, "CONSTANT 원천은 리터럴")
                if r.get("key_flag") == "Y":
                    if ref:
                        keysrc.add(ref)
                    else:
                        self.err("OUT02", self.L(r, "key_flag"), "키 필드는 DIRECT/AGGREGATED 원천이어야 함")
                dt = r.get("data_type", "")
                if dt in ("DEC", "CURR", "QUAN") and not re.fullmatch(r"\d+,\d+", r.get("length", "")):
                    self.err("G04", self.L(r, "length"), f"{dt} 길이는 전체,소수 (예 15,2)")
                if dt in ("CURR", "QUAN"):
                    want = "CUKY" if dt == "CURR" else "UNIT"
                    if self.need(r, "ref_field", f"{dt} 이면"):
                        tgt = names.get(r["ref_field"])
                        if not tgt or tgt.get("data_type") != want:
                            self.err("OUT03", self.L(r, "ref_field"), f"{r['ref_field']} 은(는) 같은 출력의 {want} 필드가 아님")
                if r.get("alv_feature") in ("HOTSPOT", "EDITABLE") and self.need(r, "feature_action", "HOTSPOT/EDITABLE 이면"):
                    if r["feature_action"] not in self.br:
                        self.err("G07", self.L(r, "feature_action"), f"{r['feature_action']} 이(가) 7_업무규칙 에 없음")
                if r.get("alv_feature") == "EDITABLE" and self.ov.get("process_type", ("",))[0] == "READ_ONLY":
                    self.err("OV01", self.L(r, "alv_feature"), "READ_ONLY 인데 편집 가능 필드")
                if r.get("visible") == "Y":
                    self.need(r, "tobe_position", "기본 표시 Y 면")
            if ofs.get(oid) and keysrc != g:
                self.err("OUT02", self.L(o, "grain"), f"키=Y 필드 원천 {fmt(keysrc)} ≠ 출력 grain {fmt(g)}")

    def check_dr(self):
        final_avail = {}
        for o in self.outs.values():
            final_avail.update(self.avail.get(o.get("final_step"), {}))
        drc = defaultdict(list)
        for r in self.rows["6-1_분기조건"]:
            drc[r.get("dr_id", "")].append(r)
        self.branches = {}
        deps = {}
        for did, r in self.dr.items():
            inputs = split_list(r.get("inputs", ""))
            inp_refs = set()
            for x in inputs:
                rr = self.check_refs(x, self.L(r, "inputs"), final_avail or None)
                toks = [f"{a}.{f}" for a, f in rr["fields"]] + [f"$P.{p}" for p in rr["params"]] + \
                       [f"$SY.{s}" for s in rr["sys"]] + rr["drs"]
                if toks != [x]:
                    self.err("DR01", self.L(r, "inputs"), f"입력 '{x}' 는 참조 하나여야 함 (ALIAS.FIELD/$P/$SY/DRxx)")
                inp_refs.update(toks)
            deps[did] = {x for x in inp_refs if x.startswith("DR")}
            rt = r.get("rule_type", "")
            expr = r.get("expression", "")
            if rt != "CASE":
                er = refs(expr)
                used = {f"{a}.{f}" for a, f in er["fields"]} | {f"$P.{p}" for p in er["params"]} | \
                       {f"$SY.{s}" for s in er["sys"]} | set(er["drs"])
                for u in sorted(used - inp_refs):
                    self.err("DR01", self.L(r, "expression"), f"산식의 {u} 이(가) 입력에 없음")
                if not used:
                    self.err("DR01", self.L(r, "expression"), "산식에 참조가 없음 (말로 쓴 산식)")
                if "/" in STR_RE.sub("", expr):
                    self.need(r, "zero_div_handling", "산식에 나누기가 있으면")
            if rt == "ARITHMETIC" and self.need(r, "rounding", "ARITHMETIC 이면") and r["rounding"] == "NOT_APPLICABLE" \
                    and re.match(r"^(DEC|CURR|QUAN)", r.get("result_type", "")):
                self.err("G08", self.L(r, "rounding"), "소수 결과인데 반올림 NOT_APPLICABLE")
            if rt in ("CURRENCY_CONV", "UNIT_CONV"):
                self.need(r, "conv_params", f"{rt} 이면")
            if r.get("tobe_impl") in ("VIRTUAL_ELEMENT", "ABAP_QUERY_PROVIDER"):
                self.need(r, "tobe_class", "가상 요소/쿼리 클래스이면")
            if rt == "CASE":
                rows = drc.get(did, [])
                if not rows:
                    self.err("DR02", self.L(r, "rule_type"), f"{did} CASE 인데 6-1 분기 없음")
                    continue
                self.check_branches(did, rows, inp_refs, final_avail or None)
                for rr in rows:
                    deps[did] |= {x for x in refs(rr.get("result", "") + " " + rr.get("value1", ""))["drs"]}
        for did, rows in drc.items():
            if did not in self.dr:
                self.err("G07", self.L(rows[0], "dr_id"), f"{did} 이(가) 6_파생규칙 에 없음")
            elif self.dr[did].get("rule_type") != "CASE":
                self.err("DR02", self.L(rows[0], "dr_id"), f"{did} 은(는) CASE 가 아닌데 분기 있음")
        # 순환
        state = {}

        def visit(d, path):
            if state.get(d) == 1:
                self.err("DR03", self.L(self.dr[d], "inputs"), "순환 참조: " + " → ".join(path + [d]))
                return
            if state.get(d) == 2 or d not in deps:
                return
            state[d] = 1
            for n in deps[d]:
                visit(n, path + [d])
            state[d] = 2
        for d in deps:
            visit(d, [])

    def check_branches(self, did, rows, inp_refs, avail):
        by = defaultdict(list)
        for r in rows:
            by[r.get("branch", "")].append(r)
        try:
            keys = sorted(by, key=int)
        except ValueError:
            self.err("G04", self.L(rows[0], "branch"), "분기는 숫자")
            return
        self.branches[did] = len(keys)
        else_br = [k for k in keys if any(x.get("field") == "ELSE" for x in by[k])]
        if len(else_br) != 1 or else_br[0] != keys[-1] or len(by[keys[-1]]) != 1:
            self.err("DR02", self.L(rows[0], "dr_id"), f"{did}: ELSE 분기는 정확히 1개, 마지막 분기, 단일 행")
        for k in keys:
            first = [x for x in by[k] if x.get("cond_seq") == "1"]
            if not first:
                self.err("G08", self.L(by[k][0], "cond_seq"), f"{did} 분기 {k}: 조건순번 1 없음")
            else:
                if self.need(first[0], "result", "조건순번 1 이면"):
                    res = first[0]["result"]
                    if not is_literal(res):
                        rr = refs(res)
                        toks = [f"{a}.{f}" for a, f in rr["fields"]] + [f"$P.{p}" for p in rr["params"]] + rr["drs"]
                        if not toks:
                            self.err("DR01", self.L(first[0], "result"), f"결과 '{res}' 는 리터럴('...')이나 참조여야 함")
                        for t in toks:
                            if t not in inp_refs:
                                self.err("DR01", self.L(first[0], "result"), f"결과의 {t} 이(가) {did} 입력에 없음")
                        self.check_refs(res, self.L(first[0], "result"), avail)
            for x in by[k]:
                if x.get("field") == "ELSE":
                    continue
                op = x.get("operator", "")
                if not present(op):
                    self.err("G08", self.L(x, "operator"), "ELSE 가 아닌 분기는 연산자 필수")
                    continue
                f = self.single_ref(x.get("field", ""), self.L(x, "field"), avail)
                if f and f"{f[0]}.{f[1]}" not in inp_refs:
                    self.err("DR01", self.L(x, "field"), f"{f[0]}.{f[1]} 이(가) {did} 입력에 없음")
                vt = x.get("value_type", "")
                if op.startswith("IS_") and vt != "NONE":
                    self.err("FC01", self.L(x, "value_type"), f"{op} 는 값 유형 NONE")
                if not op.startswith("IS_"):
                    self.need(x, "value1", f"연산자 {op}")
                if op in ("BT", "NOT_BT"):
                    self.need(x, "value2", "BT 이면")
                self.value_check(x, "value_type", "value1", x, avail)
                self.value_check(x, "value_type", "value2", x, avail)
                for v in (x.get("value1", ""), x.get("value2", "")):
                    rr = refs(v)
                    for t in [f"{a}.{b}" for a, b in rr["fields"]] + [f"$P.{p}" for p in rr["params"]]:
                        if t not in inp_refs:
                            self.err("DR01", self.L(x, "value1"), f"{t} 이(가) {did} 입력에 없음")

    def check_br(self):
        bo = self.ov.get("tobe_bo_type", ("", ""))[0]
        closed_rel = set()
        for i in self.iss.values():
            if i.get("status") == "CLOSED":
                closed_rel |= set(split_list(i.get("related", "")))
        for bid, r in self.br.items():
            if r.get("trigger") in ("ON_MODIFY_UPDATE", "ON_SAVE_UPDATE"):
                if self.need(r, "trigger_fields", "변경 트리거이면"):
                    for x in split_list(r["trigger_fields"]):
                        self.check_refs(x, self.L(r, "trigger_fields"))
            cond = r.get("condition", "")
            if present(cond) and cond != "ALWAYS":
                rr = self.check_refs(cond, self.L(r, "condition"))
                if not (rr["fields"] or rr["params"] or rr["sys"] or rr["drs"]):
                    self.err("BR02", self.L(r, "condition"), "조건에 참조가 없음 → ALIAS.FIELD / $P / $SY / DRxx 로 기술")
            self.check_refs(r.get("target", ""), self.L(r, "target"))
            if r.get("rule_type") in ("INPUT_CHECK", "VALIDATION", "AUTHORIZATION"):
                if self.need(r, "message_id", f"{r.get('rule_type')} 이면"):
                    self.used_msgs.add(r["message_id"])
                    if r["message_id"] not in self.msg:
                        self.err("G07", self.L(r, "message_id"), f"{r['message_id']} 이(가) 9_메시지 에 없음")
            elif present(r.get("message_id", "")):
                self.used_msgs.add(r["message_id"])
            if r.get("rule_type") == "DETERMINATION" and self.need(r, "dr_ref", "DETERMINATION 이면"):
                self.used_drs.add(r["dr_ref"])
                if r["dr_ref"] not in self.dr:
                    self.err("G07", self.L(r, "dr_ref"), f"{r['dr_ref']} 이(가) 6_파생규칙 에 없음")
            ti = r.get("tobe_impl", "")
            if ti == "REMOVED" and bid not in closed_rel:
                self.err("BR01", self.L(r, "tobe_impl"), f"{bid} REMOVED → 관련 ID 에 {bid} 를 넣은 CLOSED 결정(11_이슈결정) 필요")
            if ti != "REMOVED":
                self.need(r, "tobe_name", "REMOVED 가 아니면")
            if bo in QUERY_BO and ti.startswith("BDEF_"):
                self.err("BR03", self.L(r, "tobe_impl"), f"구현 유형 {bo} 에는 BDEF 가 없음 → {ti} 불가")

    def check_wr(self):
        wfm = defaultdict(list)
        for r in self.rows["8-1_쓰기필드"]:
            wfm[r.get("wr_id", "")].append(r)
            if r.get("wr_id") not in self.wr:
                self.err("G07", self.L(r, "wr_id"), f"{r.get('wr_id')} 이(가) 8_DB변경 에 없음")
            st, src, loc = r.get("source_type", ""), r.get("source", ""), self.L(r, "source")
            if st == "FIELD":
                self.single_ref(src, loc)
            elif st in ("PARAM", "SYSTEM", "DR"):
                rr = self.check_refs(src, loc)
                if not (rr["params"] or rr["sys"] or rr["drs"]):
                    self.err("G04", loc, f"{st} 원천 형식 오류")
            elif st == "CONST" and not is_literal(src):
                self.err("G04", loc, "CONST 원천은 리터럴")
        for wid, r in self.wr.items():
            a = r.get("target_alias", "")
            if a not in self.src:
                self.err("G07", self.L(r, "target_alias"), f"{a} 이(가) 2_소스객체 에 없음")
            elif self.src[a].get("usage") not in ("WRITE", "READ_WRITE", "CALL"):
                self.err("G07", self.L(r, "target_alias"), f"{a} 용도가 WRITE/READ_WRITE/CALL 이 아님")
            rs = r.get("row_source", "")
            if rs != "UI_INPUT" and rs not in self.steps:
                self.err("G07", self.L(r, "row_source"), "행 원천은 DS ID 또는 UI_INPUT")
            tf = {x.get("target_field") for x in wfm.get(wid, [])}
            if not tf:
                self.err("WR01", self.L(r, "wr_id"), f"{wid} 의 8-1 필드 매핑 없음")
            for k in split_list(r.get("key_fields", "")):
                if k not in tf:
                    self.err("WR01", self.L(r, "key_fields"), f"키 필드 {k} 이(가) 8-1 매핑에 없음")

    def check_msg(self):
        for mid, r in self.msg.items():
            n = len(set(re.findall(r"&([1-4])", r.get("text", "")))) + len(re.findall(r"&(?![1-4])", r.get("text", "")))
            vs = [r.get(f"var{i}", "") for i in range(1, 5)]
            given = [v for v in vs if present(v)]
            if n != len(given):
                self.err("MSG01", self.L(r, "text"), f"텍스트 변수 {n}개, 지정한 변수 {len(given)}개")
            for i, v in enumerate(vs, 1):
                if present(v) and not is_literal(v):
                    self.check_refs(v, self.L(r, f"var{i}"))
            if r.get("msg_type") == "A":
                self.warn("MSG01", self.L(r, "msg_type"), "유형 A(중단)는 RAP 에 없음 → E + 처리 중단으로 설계")
            if r.get("tobe_handling") == "NOT_USED" and not present(r.get("desc", "")):
                self.err("G08", self.L(r, "desc"), "NOT_USED 사유 필수")

    def check_tc(self):
        covered = defaultdict(int)
        for r in self.unique("10_테스트케이스", "tc_id").values():
            for t in split_list(r.get("targets", "")):
                if not ID_RE.match(t) or not (t in self.steps or t in self.dr or t in self.br or t in self.wr):
                    self.err("G07", self.L(r, "targets"), f"대상 {t} 이(가) DS/DR/BR/WR 에 없음")
                covered[t] += 1
        need = {}
        for d in self.dr:
            need[d] = "파생 규칙"
        for b, r in self.br.items():
            need[b] = "업무 규칙"
        for w in self.wr:
            need[w] = "DB 변경"
        for s, r in self.steps.items():
            if r.get("join_type") == "LEFT_OUTER":
                need[s] = "LEFT_OUTER 조인 (미일치 케이스)"
        for r in self.rows["4-2_필터조건"]:
            if r.get("apply_when") not in ("", "ALWAYS", "-") and r.get("step_id") in self.steps:
                need[r["step_id"]] = "조건부 필터 (조건 ON/OFF)"
        for t, why in need.items():
            if not covered.get(t):
                row = self.steps.get(t) or self.dr.get(t) or self.br.get(t) or self.wr.get(t)
                self.err("TC01", row["_row"], f"{t} ({why}) 테스트 케이스 없음")
        for d, n in self.branches.items():
            if covered.get(d, 0) and covered[d] < n:
                self.err("TC02", self.dr[d]["_row"], f"{d} 분기 {n}개인데 테스트 케이스 {covered[d]}개")

    def check_iss(self):
        for iid, r in self.iss.items():
            if r.get("status") == "OPEN":
                self.err("ISS01", self.L(r, "status"), f"{iid} OPEN: {r.get('content', '')}")
            if r.get("status") == "CLOSED":
                self.need(r, "resolution", "CLOSED 이면")

    def check_usage(self):
        used_alias = {a for a, _ in self.used_fields}
        used_alias |= {s.get("left_input") for s in self.steps.values()} | {s.get("right_input") for s in self.steps.values()}
        used_alias |= {w.get("target_alias") for w in self.wr.values()}
        for a, r in self.src.items():
            if a not in used_alias:
                self.warn("SRC03", r["_row"], f"소스 {a} ({r.get('object_name')}) 를 쓰는 곳이 없음")
        for a, f in sorted(self.used_fields):
            s = self.src.get(a)
            if s and s.get("cloud_status") in ("NOT_RELEASED", "DEPRECATED") and (a, f) not in self.sfm:
                self.err("SRC02", f"2-1_필드매핑", f"{a}.{f} ({s.get('object_name')}-{f}) 의 To-Be 필드 매핑 없음")
        # 파라미터: BR target/condition 은 check_br 에서 이미 수집
        for n, r in self.sel.items():
            used = n in self.used_params or any(n in split_list(x.get("check_rule", "")) for x in [])
            if r.get("tobe_impl") == "REMOVED":
                if used:
                    self.warn("SEL02", r["_row"], f"{n} 은(는) REMOVED 인데 로직에서 사용됨 → To-Be 에서 그 로직은?")
            elif not used:
                self.err("SEL01", r["_row"], f"{n} 이(가) 필터·식·규칙 어디에서도 쓰이지 않음")
        for d, r in self.dr.items():
            if d not in self.used_drs:
                self.warn("DR04", r["_row"], f"{d} 를 쓰는 출력/규칙 없음")
        for m, r in self.msg.items():
            if m not in self.used_msgs:
                self.warn("MSG02", r["_row"], f"{m} 를 쓰는 규칙 없음")

    # ------------------------------------------------------------ 출력
    def result(self):
        e = sum(1 for f in self.findings if f["severity"] == "ERROR")
        w = len(self.findings) - e
        return ("PASS" if e == 0 else "FAIL"), e, w

    def text(self):
        res, e, w = self.result()
        lines = [f"설계서: {self.path}", f"결과: {res}  (ERROR {e}, WARN {w})", ""]
        for f in sorted(self.findings, key=lambda x: (x["severity"] != "ERROR", x["loc"])):
            lines.append(f"[{f['severity']:<5}] {f['rule']:<5} {f['loc']:<22} {f['msg']}")
            lines.append(f"{'':>14}└ {RULES.get(f['rule'], '')}")
        return "\n".join(lines)

    def markdown(self):
        res, e, w = self.result()
        out = [f"# 설계서 검사 결과: **{res}**", "", f"- 파일: `{self.path}`", f"- ERROR {e}, WARN {w}", "",
               "| 심각도 | 규칙 | 위치 | 내용 |", "|---|---|---|---|"]
        for f in sorted(self.findings, key=lambda x: (x["severity"] != "ERROR", x["loc"])):
            out.append(f"| {f['severity']} | {f['rule']} | {f['loc']} | {f['msg'].replace('|', '/')} |")
        return "\n".join(out) + "\n"

    def json(self):
        res, e, w = self.result()
        strip = lambda rows: [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]  # noqa: E731
        return dict(result=res, errors=e, warnings=w, findings=self.findings,
                    overview={k: v for k, (v, _) in self.ov.items()},
                    sheets={n: strip(rs) for n, rs in self.rows.items()})


def fmt(s):
    return "{" + ", ".join(f"{a}.{f}" for a, f in sorted(s)) + "}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx")
    ap.add_argument("--json", help="정규화된 설계서 + 결과 JSON 저장 경로")
    ap.add_argument("--report", help="결과 마크다운 저장 경로")
    a = ap.parse_args()
    c = Checker(a.xlsx).run()
    print(c.text())
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(c.json(), f, ensure_ascii=False, indent=2)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(c.markdown())
    sys.exit(0 if c.result()[0] == "PASS" else 1)


if __name__ == "__main__":
    main()
