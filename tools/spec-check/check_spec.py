"""RAP 전환 설계서(컬럼 중심) 검사기. ERROR 가 하나라도 있으면 FAIL (exit 1).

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
from schema import (BANNED_WORDS, CODES, DATA_ROW, DERIVATION_REQUIRED, KEY_ROW, OVERVIEW, RULES,  # noqa: E402
                    SHEETS, SYS_FIELDS)

STR_RE = re.compile(r"'[^']*'")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")
SRC_REF = re.compile(r"^([A-Z][A-Z0-9_]*)\.([A-Za-z][A-Za-z0-9_]*)$")
PATH_REF = re.compile(r"^(_[A-Z][A-Za-z0-9]*)\.([A-Za-z][A-Za-z0-9_]*|\*)$")
COLREF_RE = re.compile(r"(?<![\w$.])(T\d{2})\.([A-Z][A-Z0-9_]*)\b")
DOT_RE = re.compile(r"(?<![\w$.])([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z][A-Za-z0-9_]*)\b")
PARAM_RE = re.compile(r"\$P\.([A-Za-z0-9_]+)")
SYS_RE = re.compile(r"\$SY\.([A-Za-z0-9_]+)")
TOKEN_RE = re.compile(r"\s*(?:('[^']*')|(\d+(?:\.\d+)?)|([A-Z][A-Z0-9_]*)|([-+*/()]))")
QUERY_BO = {"QUERY_ONLY_CDS", "CUSTOM_ENTITY", "QUERY_CDS_PLUS_JOB"}
READABLE = {"TABLE", "DB_VIEW", "CDS_VIEW"}
TO_ONE = {"N:1", "1:1"}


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


def split_list(v, sep=","):
    return [x.strip() for x in v.split(sep) if x.strip()] if present(v) else []


def is_literal(v):
    return bool(re.fullmatch(r"'[^']*'", v)) or bool(NUM_RE.match(v))


def fmt(s):
    return "{" + ", ".join(sorted(s)) + "}"


class Checker:
    def __init__(self, path):
        self.path = path
        self.wb = load_workbook(path, data_only=True)
        self.findings, self.ov, self.rows = [], {}, {}
        self.used_fields = set()     # (src alias, field)
        self.field_locs = defaultdict(list)  # (src alias, field) → 쓰인 셀 위치
        self.used_paths = set()
        self.used_cols = set()       # (table, column)
        self.used_msgs = set()

    # ============================================================ 공통
    def add(self, sev, rule, loc, msg):
        self.findings.append(dict(severity=sev, rule=rule, loc=loc, msg=msg))

    def err(self, rule, loc, msg):
        self.add("ERROR", rule, loc, msg)

    def warn(self, rule, loc, msg):
        self.add("WARN", rule, loc, msg)

    def L(self, row, key):
        return row["_loc"].get(key, row["_row"])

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
            out = self.rows[name] = []
            if name not in self.wb.sheetnames:
                self.err("G07", name, "시트 없음")
                continue
            ws = self.wb[name]
            keys = {norm(ws.cell(KEY_ROW, c).value): c for c in range(1, ws.max_column + 1) if norm(ws.cell(KEY_ROW, c).value)}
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

    def ov_get(self, key):
        return self.ov.get(key, ("", "1_개요"))

    def generic(self):
        for key, label, req, codes, pat, _ in OVERVIEW:
            v, loc = self.ov_get(key)
            if req == "Y" and v == "":
                self.err("G01", loc, f"{label} 비어 있음")
            elif present(v):
                if codes and v not in [c for c, _ in CODES[codes]]:
                    self.err("G03", loc, f"{label} '{v}' 은(는) 코드표에 없음")
                if pat and not re.match(pat, v):
                    self.err("G04", loc, f"{label} '{v}' 형식 오류")
            elif req == "Y" and key not in ("program_id",):
                self.err("G01", loc, f"{label} 비어 있음")
        for name, spec in SHEETS.items():
            for row in self.rows[name]:
                for c in spec["cols"]:
                    v, loc = row.get(c.key, ""), self.L(row, c.key)
                    if c.req == "Y" and v == "":
                        self.err("G01", loc, f"[{c.label}] 필수")
                    elif v == "-" and c.req == "Y" and not c.dash:
                        self.err("G02", loc, f"[{c.label}] 에 '-' 불가")
                    elif present(v):
                        if c.codes and v not in [x for x, _ in CODES[c.codes]]:
                            self.err("G03", loc, f"[{c.label}] '{v}' 은(는) 코드표({c.codes})에 없음")
                        if c.pattern and not re.match(c.pattern, v):
                            self.err("G04", loc, f"[{c.label}] '{v}' 형식 오류")
        cells = list(self.ov.values())
        for name in SHEETS:
            if name != "13_변경이력":
                for row in self.rows[name]:
                    cells += [(v, row["_loc"][k]) for k, v in row.items() if not k.startswith("_")]
        for v, loc in cells:
            w = next((w for w in BANNED_WORDS if w.lower() in v.lower()), None)
            if w:
                self.err("G05", loc, f"모호한 표현 '{w}' — 확정하거나 12_이슈결정 에 OPEN 으로 등록")

    def need(self, row, key, why):
        if present(row.get(key, "")):
            return True
        sh = SHEETS.get(row["_row"].split("!")[0], {"cols": []})
        label = next((c.label for c in sh["cols"] if c.key == key), key)
        self.err("G08", self.L(row, key), f"[{label}] 필수: {why}")
        return False

    def self_match_path(self, tid, pid):
        """경로가 자기 행을 반드시 포함하는지: 대상 = 테이블 기준 소스, 모든 조건이 대상.F = (F 를 그대로 가져온 DIRECT 컬럼)."""
        p = self.paths.get(pid)
        t = self.tables.get(tid)
        if not p or not t or p.get("from") != tid or p.get("target_alias") != t.get("base_alias"):
            return False
        conds = [c for c in self.rows["4-1_경로조건"] if c.get("path_id") == pid]
        if not conds:
            return False
        for c in conds:
            if c.get("operator") != "EQ" or c.get("source_type") != "COLUMN":
                return False
            col = self.cols.get(tid, {}).get(c.get("source_value"))
            if not col or col.get("derivation") != "DIRECT" or col.get("source") != c.get("target_field"):
                return False
        return True

    def index(self, name, key):
        idx = {}
        for row in self.rows[name]:
            v = row.get(key, "")
            if present(v):
                if v in idx:
                    self.err("G06", self.L(row, key), f"중복: {v}")
                idx[v] = row
        return idx

    # ============================================================ 참조
    def sys_ok(self, v, loc):
        for s in SYS_RE.findall(v):
            if s not in SYS_FIELDS:
                self.err("G07", loc, f"$SY.{s} 은(는) 허용 시스템 필드가 아님 ({', '.join(sorted(SYS_FIELDS))})")

    def src_field(self, ref, loc, base=None, rule="COL01"):
        """ALIAS.FIELD (base 지정 시 그 별칭만 허용)"""
        m = SRC_REF.match(ref)
        if not m:
            self.err(rule, loc, f"'{ref}' 는 별칭.필드 형식이 아님")
            return None
        a, f = m.groups()
        if a not in self.src:
            self.err("G07", loc, f"별칭 {a} 이(가) 2_소스객체 에 없음")
            return None
        if base and a != base:
            self.err(rule, loc, f"{ref}: 기준 소스({base}) 필드만 가능. 다른 소스는 4_경로 를 만들어 _경로.필드 로")
            return None
        self.used_fields.add((a, f))
        self.field_locs[(a, f)].append(loc)
        return a, f

    def path_field(self, ref, loc, roots, to_many=False, allow_star=False):
        """_Path.FIELD. roots: 허용 출발점 집합(기준 별칭, 테이블 ID). None 이면 출발 검사 생략.
        반환 (pid, field, deps) — deps 는 이 값이 의존하는 (테이블, 컬럼) 집합"""
        m = PATH_REF.match(ref)
        if not m:
            self.err("COL01", loc, f"'{ref}' 는 _경로.필드 형식이 아님")
            return None
        pid, f = m.groups()
        p = self.paths.get(pid)
        if not p:
            self.err("G07", loc, f"경로 {pid} 이(가) 4_경로 에 없음")
            return None
        self.used_paths.add(pid)
        if roots is not None and self.path_root.get(pid) not in roots:
            self.err("COL01", loc, f"{pid} 출발({self.path_root.get(pid)}) 이 이 테이블의 기준 소스/테이블({', '.join(sorted(roots))})이 아님")
        many = p.get("cardinality") not in TO_ONE
        if many and not to_many:
            self.err("COL02", loc, f"{pid} 은(는) to-many(1:N) → 컬럼에 바로 쓰면 행 중복. AGGREGATE 로")
        if to_many and not many:
            self.err("COL01", loc, f"{pid} 은(는) to-one → 집계 대상이 아님")
        deps = set(self.path_deps.get(pid, set()))
        if f == "*":
            if not allow_star:
                self.err("COL01", loc, "* 는 COUNT 에만")
            return pid, f, deps
        t = p.get("target_alias")
        if t in self.tables:
            if f not in self.cols.get(t, {}):
                self.err("G07", loc, f"{ref}: 대상 테이블 {t} 에 컬럼 {f} 없음")
            else:
                self.used_cols.add((t, f))
                deps.add((t, f))
        elif t in self.src:
            self.used_fields.add((t, f))
            self.field_locs[(t, f)].append(loc)
        return pid, f, deps

    def cond_value(self, row, op_key, vt_key, keys, loc_row, resolve):
        """연산자/값 유형/값 검사 (행조건, 분기 공용). resolve(v, loc) 로 FIELD/COLUMN 값 검사"""
        op, vt = row.get(op_key, ""), row.get(vt_key, "")
        if op.startswith("IS_"):
            if vt != "NONE":
                self.err("G08", self.L(loc_row, vt_key), f"{op} 는 값 유형 NONE")
            return
        if vt == "NONE":
            self.err("G08", self.L(loc_row, vt_key), f"{op} 는 값이 필요")
        self.need(row, keys[0], f"연산자 {op}")
        if op in ("BT", "NOT_BT"):
            self.need(row, keys[1], "BT/NOT_BT 이면")
        for k in keys:
            v, loc = row.get(k, ""), self.L(loc_row, k)
            if not present(v):
                continue
            if vt == "CONST":
                for p in (split_list(v) if op == "IN_LIST" else [v]):
                    if not is_literal(p):
                        self.err("G04", loc, f"리터럴 '{p}' 는 '...' 또는 숫자")
            elif vt == "SYSTEM":
                if not re.fullmatch(r"\$SY\.[A-Z]+", v):
                    self.err("G04", loc, f"'{v}' 는 $SY.필드 형식이 아님")
                self.sys_ok(v, loc)
            elif vt in ("FIELD", "COLUMN"):
                resolve(v, loc)

    def free_refs(self, text, loc):
        """업무규칙 조건·메시지 변수: T01.컬럼 / $P.As-Is항목 / $SY 만 허용"""
        t = STR_RE.sub("''", text)
        found = False
        for tb, c in COLREF_RE.findall(t):
            found = True
            self.col_ref(f"{tb}.{c}", loc)
        for p in PARAM_RE.findall(t):
            found = True
            if p not in self.asis_params:
                self.err("G07", loc, f"$P.{p} 이(가) 6_선택필드 As-Is 항목에 없음")
        if SYS_RE.findall(t):
            found = True
            self.sys_ok(t, loc)
        for a, f in DOT_RE.findall(t):
            if not re.fullmatch(r"T\d{2}", a) and a not in ("P", "SY"):
                self.err("G07", loc, f"{a}.{f}: 여기서는 T01.컬럼 / $P.xxx / $SY.xxx 만 사용")
        return found

    def col_ref(self, ref, loc):
        m = re.fullmatch(r"(T\d{2})\.([A-Z][A-Z0-9_]*)", ref)
        if not m:
            self.err("G04", loc, f"'{ref}' 는 T01.컬럼 형식이 아님")
            return None
        t, c = m.groups()
        if c not in self.cols.get(t, {}):
            self.err("G07", loc, f"{ref}: 컬럼 없음")
            return None
        self.used_cols.add((t, c))
        return t, c

    # ============================================================ 실행
    def run(self):
        self.load()
        self.generic()
        self.src = self.index("2_소스객체", "alias")
        self.tables = self.index("3_테이블", "table_id")
        self.paths = self.index("4_경로", "path_id")
        self.sfs = self.index("6_선택필드", "sf_id")
        self.sections = self.index("7_OP레이아웃", "section_id")
        self.br = self.index("8_업무규칙", "br_id")
        self.wr = self.index("9_DB변경", "wr_id")
        self.msg = self.index("10_메시지", "msg_id")
        self.iss = self.index("12_이슈결정", "iss_id")
        self.cols = defaultdict(dict)
        for r in self.rows["5_컬럼"]:
            t, c = r.get("table_id", ""), r.get("column", "")
            if c in self.cols[t]:
                self.err("G06", self.L(r, "column"), f"{t} 컬럼 중복: {c}")
            self.cols[t][c] = r
        self.asis_params = {r.get("asis_param") for r in self.sfs.values() if present(r.get("asis_param", ""))}
        self.check_overview()
        self.check_src()
        self.check_paths()
        self.check_tables()
        self.check_columns()
        self.check_sf()
        self.check_op()
        self.check_br()
        self.check_wr()
        self.check_msg()
        self.check_tc()
        self.check_iss()
        self.check_usage()
        return self

    def check_overview(self):
        pt, bo, (draft, d_loc) = self.ov_get("process_type")[0], self.ov_get("tobe_bo_type"), self.ov_get("draft")
        bo, bo_loc = bo
        if pt == "READ_ONLY" and self.rows["9_DB변경"]:
            self.err("OV01", bo_loc, "처리 유형 READ_ONLY 인데 9_DB변경 에 행이 있음")
        if pt in ("CREATE_CHANGE", "MIXED") and bo in QUERY_BO and bo != "QUERY_CDS_PLUS_JOB":
            self.err("OV01", bo_loc, f"처리 유형 {pt} 인데 조회 전용 구현 유형 {bo}")
        if bo == "QUERY_CDS_PLUS_JOB":
            bad = [w for w in self.rows["9_DB변경"] if not w.get("tobe_impl", "").endswith("_IN_JOB")]
            for w in bad:
                self.err("OV01", self.L(w, "tobe_impl"), f"구현 유형 {bo} 의 쓰기는 배치 클래스(*_IN_JOB)만")
            if not self.rows["9_DB변경"]:
                self.err("OV01", bo_loc, f"구현 유형 {bo} 인데 9_DB변경 이 없음 → QUERY_ONLY_CDS")
        if bo in QUERY_BO and draft == "Y":
            self.err("OV02", d_loc, "조회 전용 구현 유형에서 Draft=Y 불가")
        op, op_loc = self.ov_get("object_page")
        if op == "Y" and not self.rows["7_OP레이아웃"]:
            self.err("OV03", op_loc, "Object Page 사용 Y 인데 7_OP레이아웃 이 비어 있음")
        if op == "N" and self.rows["7_OP레이아웃"]:
            self.err("OV03", op_loc, "Object Page 사용 N 인데 7_OP레이아웃 에 섹션이 있음")
        if not self.rows["3_테이블"]:
            self.err("G08", "3_테이블", "테이블(행 정의)이 하나도 없음")
        hist = [r["version"] for r in self.rows["13_변경이력"] if present(r.get("version", ""))]
        ver, v_loc = self.ov_get("version")
        if hist and ver and hist[-1] != ver:
            self.warn("G07", v_loc, f"버전 {ver} ≠ 변경이력 최신 {hist[-1]}")

    def check_src(self):
        for a, r in self.src.items():
            if re.fullmatch(r"T\d{2}", a):
                self.err("G04", self.L(r, "alias"), f"별칭 {a} 은(는) 테이블 ID 형식과 겹침")
            if r.get("object_type") in READABLE:
                self.need(r, "key_fields", "TABLE/DB_VIEW/CDS_VIEW 면 (경로 유일성 검사용)")
            if r.get("cloud_status") in ("NOT_RELEASED", "DEPRECATED"):
                if not present(r.get("tobe_object", "")):
                    self.err("SRC01", self.L(r, "tobe_object"), f"{a} ({r.get('object_name')}) 릴리스 안 됨 → 대체 객체 필수")
                self.need(r, "tobe_status", "대체 객체가 있으면")
        self.sfm = {}
        for r in self.rows["2-1_필드매핑"]:
            a, f = r.get("alias", ""), r.get("asis_field", "")
            if a and a not in self.src:
                self.err("G07", self.L(r, "alias"), f"별칭 {a} 이(가) 2_소스객체 에 없음")
            if (a, f) in self.sfm:
                self.err("G06", self.L(r, "asis_field"), f"{a}.{f} 매핑 중복")
            self.sfm[(a, f)] = r
            if present(r.get("conversion", "")) and r["conversion"] != "NONE":
                self.need(r, "conversion_rule", "값 변환이 NONE 이 아니면")

    def check_paths(self):
        """경로: 출발 = 소스 별칭 / 앞 경로 / 테이블(그 테이블 컬럼으로 조건), 대상 = 소스 별칭 / 테이블(그 테이블 결과)"""
        self.path_root, self.path_deps = {}, {}
        pcs = defaultdict(list)
        for r in self.rows["4-1_경로조건"]:
            pcs[r.get("path_id", "")].append(r)
            if r.get("path_id") not in self.paths:
                self.err("G07", self.L(r, "path_id"), f"경로 {r.get('path_id')} 이(가) 4_경로 에 없음")
        order = list(self.paths)
        for pid, p in self.paths.items():
            fr, loc = p.get("from", ""), self.L(p, "from")
            deps = set()
            if fr in self.src:
                if self.src[fr].get("object_type") not in READABLE:
                    self.err("PATH01", loc, f"{fr} 은(는) 읽을 수 있는 소스가 아님")
                self.path_root[pid], from_kind = fr, "SRC"
            elif fr in self.tables:
                self.path_root[pid], from_kind = fr, "TABLE"
            elif fr in self.paths:
                if order.index(fr) >= order.index(pid):
                    self.err("PATH01", loc, f"{fr} 은(는) 앞에 정의한 경로가 아님 (순서/순환)")
                elif self.paths[fr].get("cardinality") not in TO_ONE:
                    self.err("PATH01", loc, f"{fr} 은(는) to-many → 그 뒤로 경로를 이을 수 없음")
                self.path_root[pid], from_kind = self.path_root.get(fr), "PATH"
                deps |= self.path_deps.get(fr, set())
                self.used_paths.add(fr)
            else:
                self.err("PATH01", loc, f"출발 '{fr}' 이(가) 소스 별칭/경로/테이블 ID 가 아님")
                from_kind = None
            tgt = p.get("target_alias", "")
            if tgt in self.tables:
                keys = {c for c, r in self.cols.get(tgt, {}).items() if r.get("key_flag") == "Y"}
                tname = f"테이블 {tgt}"
            elif tgt in self.src:
                if self.src[tgt].get("object_type") not in READABLE:
                    self.err("PATH01", self.L(p, "target_alias"), f"{tgt} 은(는) 읽을 수 있는 소스가 아님")
                keys = set(split_list(self.src[tgt].get("key_fields", "")))
                tname = f"{tgt}({self.src[tgt].get('object_name')})"
            else:
                self.err("G07", self.L(p, "target_alias"), f"대상 {tgt} 이(가) 소스 별칭/테이블 ID 가 아님")
                self.path_deps[pid] = deps
                continue
            if p.get("asis_method") == "FOR_ALL_ENTRIES":
                self.need(p, "fae_empty", "As-Is FOR ALL ENTRIES 면 (빈 드라이버 테이블 = 전건 조회)")
            linked, covered, ranged = False, set(), set()
            for c in pcs.get(pid, []):
                tf = c.get("target_field", "")
                m = SRC_REF.match(tf)
                if not m or m.group(1) != tgt:
                    self.err("PATH04", self.L(c, "target_field"), f"대상 필드는 {tgt}.필드 여야 함 ('{tf}')")
                else:
                    if tgt in self.tables:
                        if m.group(2) not in self.cols.get(tgt, {}):
                            self.err("G07", self.L(c, "target_field"), f"{tf}: 컬럼 없음")
                        else:
                            self.used_cols.add((tgt, m.group(2)))
                            deps.add((tgt, m.group(2)))
                    else:
                        self.used_fields.add(m.groups())
                        self.field_locs[m.groups()].append(self.L(c, "target_field"))
                    covered.add(m.group(2))
                    if c.get("operator") != "EQ":
                        ranged.add(m.group(2))
                st, sv, sloc = c.get("source_type", ""), c.get("source_value", ""), self.L(c, "source_value")
                if st == "FIELD":
                    ok = False
                    if from_kind == "PATH":
                        ok = sv.startswith(fr + ".")
                        if ok:
                            r = self.path_field(sv, sloc, None)
                            if r:
                                deps |= r[2]
                    elif from_kind == "SRC":
                        ok = bool(SRC_REF.match(sv)) and sv.split(".")[0] == fr
                        if ok:
                            self.src_field(sv, sloc)
                    if not ok:
                        self.err("PATH04", sloc, f"FIELD 값은 출발({fr}) 쪽 필드여야 함 ('{sv}')"
                                 + (" — 테이블 출발이면 값 유형 COLUMN" if from_kind == "TABLE" else ""))
                    else:
                        linked = True
                elif st == "COLUMN":
                    if from_kind != "TABLE":
                        self.err("PATH04", sloc, "값 유형 COLUMN 은 출발이 테이블 ID 일 때만")
                    elif sv not in self.cols.get(fr, {}):
                        self.err("G07", sloc, f"컬럼 {sv} 이(가) {fr} 에 없음")
                    else:
                        self.used_cols.add((fr, sv))
                        deps.add((fr, sv))
                        linked = True
                elif st == "CONST" and not is_literal(sv):
                    self.err("G04", sloc, f"'{sv}' 는 리터럴이 아님")
                elif st == "SYSTEM":
                    if not re.fullmatch(r"\$SY\.[A-Z]+", sv):
                        self.err("G04", sloc, f"'{sv}' 는 $SY.필드 형식이 아님")
                    self.sys_ok(sv, sloc)
            self.path_deps[pid] = deps
            if not linked:
                self.err("PATH02", self.L(p, "path_id"), f"{pid}: 출발과 대상을 잇는 FIELD/COLUMN 조건이 없음 (4-1)")
            if p.get("cardinality") in TO_ONE and self.need(p, "multi_match", "to-one 경로면"):
                mm = p["multi_match"]
                if mm == "FULL_KEY":
                    miss = keys - covered
                    if miss:
                        self.err("PATH03", self.L(p, "multi_match"),
                                 f"{pid}: 대상 {tname} 키 {fmt(miss)} 조건 없음 → 여러 건 일치로 행 중복")
                    for k in sorted(ranged & keys):
                        self.warn("PATH03", self.L(p, "multi_match"), f"{pid}: 키 {k} 가 = 이 아닌 조건 → 범위로 여러 건 가능한지 확인")
                elif mm == "PICK_BY":
                    if self.need(p, "pick_order", "PICK_BY 면"):
                        for s_ in split_list(p["pick_order"]):
                            mo = re.fullmatch(r"(\S+)\s+(ASC|DESC)", s_)
                            if not mo or not mo.group(1).startswith(tgt + "."):
                                self.err("G04", self.L(p, "pick_order"), f"'{s_}' 는 {tgt}.필드 ASC|DESC")
                elif mm == "UNIQUE_BY_RULE":
                    self.need(p, "unique_reason", "UNIQUE_BY_RULE 이면")

    def check_tables(self):
        mains = [t for t, r in self.tables.items() if r.get("role") == "LR_MAIN"]
        if len(mains) != 1:
            self.err("TBL01", "3_테이블", f"LR_MAIN 은 정확히 1개여야 함 (현재 {len(mains)}개)")
        self.grain = {}
        for tid, t in self.tables.items():
            base = t.get("base_alias", "")
            if base not in self.src:
                self.err("G07", self.L(t, "base_alias"), f"기준 소스 {base} 이(가) 2_소스객체 에 없음")
            elif self.src[base].get("object_type") not in READABLE:
                self.err("TBL01", self.L(t, "base_alias"), f"{base} 은(는) 읽을 수 있는 소스가 아님")
            g = set()
            for x in split_list(t.get("grain", "")):
                r = self.src_field(x, self.L(t, "grain"), base, rule="TBL02")
                if r:
                    g.add(x)
            self.grain[tid] = g
            keys = set(split_list(self.src.get(base, {}).get("key_fields", "")))
            if keys and g and {x.split(".")[1] for x in g} != keys:
                self.warn("TBL02", self.L(t, "grain"), f"grain {fmt(g)} 이 {base} 키 {fmt(keys)} 와 다름 → 1행 = 소스 1행이 맞는지 확인")
            if t.get("role") == "OP_SUBTABLE":
                if self.need(t, "parent_table", "OP_SUBTABLE 이면"):
                    pt = t["parent_table"]
                    if pt not in self.tables or pt == tid:
                        self.err("TBL01", self.L(t, "parent_table"), f"상위 테이블 {pt} 오류")
                if self.need(t, "parent_link", "OP_SUBTABLE 이면"):
                    for pair in split_list(t["parent_link"]):
                        m = re.fullmatch(r"(\S+)\s*=\s*([A-Z][A-Z0-9_]*)", pair)
                        if not m:
                            self.err("G04", self.L(t, "parent_link"), f"'{pair}' 는 '기준별칭.필드 = 상위컬럼'")
                            continue
                        self.src_field(m.group(1), self.L(t, "parent_link"), base, rule="TBL01")
                        self.col_ref(f"{t.get('parent_table')}.{m.group(2)}", self.L(t, "parent_link"))
            for s in split_list(t.get("sort", "")):
                m = re.fullmatch(r"([A-Z][A-Z0-9_]*)\s+(ASC|DESC)", s)
                if not m:
                    self.err("G04", self.L(t, "sort"), f"'{s}' 는 '컬럼 ASC|DESC'")
                elif m.group(1) not in self.cols.get(tid, {}):
                    self.err("TBL03", self.L(t, "sort"), f"정렬 컬럼 {m.group(1)} 이(가) {tid} 에 없음")
                else:
                    self.used_cols.add((tid, m.group(1)))
            if not self.cols.get(tid):
                self.err("G08", self.L(t, "table_id"), f"{tid} 컬럼(5_컬럼)이 없음")
        for t in self.cols:
            if t not in self.tables:
                r = next(iter(self.cols[t].values()))
                self.err("G07", self.L(r, "table_id"), f"테이블 {t} 이(가) 3_테이블 에 없음")
        # 행 고정 조건
        for r in self.rows["3-1_행조건"]:
            t = self.tables.get(r.get("table_id", ""))
            if not t:
                self.err("G07", self.L(r, "table_id"), f"테이블 {r.get('table_id')} 없음")
                continue
            base = t.get("base_alias")

            def res(v, loc, base=base, tid=r.get("table_id")):
                if v.startswith("_"):
                    self.path_field(v, loc, {base, tid})
                else:
                    self.src_field(v, loc, base)
            if present(r.get("field", "")):
                res(r["field"], self.L(r, "field"))
            self.cond_value(r, "operator", "value_type", ["value1", "value2"], r, res)

    def check_columns(self):
        branches = defaultdict(list)
        for r in self.rows["5-1_분기"]:
            branches[(r.get("table_id", ""), r.get("column", ""))].append(r)
        self.branch_count = {}
        deps = defaultdict(set)
        op_on = self.ov_get("object_page")[0] == "Y"
        for tid, cols in self.cols.items():
            t = self.tables.get(tid, {})
            base = t.get("base_alias")
            keysrc = set()
            for cname, r in cols.items():
                d = r.get("derivation", "")
                why = f"도출 유형 {d} 이면"
                for k in DERIVATION_REQUIRED.get(d, []):
                    self.need(r, k, why)
                src, sloc = r.get("source", ""), self.L(r, "source")
                if d == "DIRECT" and present(src):
                    self.src_field(src, sloc, base)
                elif d in ("LOOKUP", "TEXT") and present(src):
                    pf = self.path_field(src, sloc, {base, tid})
                    if pf:
                        deps[(tid, cname)] |= pf[2]
                    nm = r.get("no_match", "")
                    if pf and nm == "NOT_POSSIBLE":
                        p = pf[0]
                        while p in self.paths:
                            if self.paths[p].get("multi_match") != "FULL_KEY":
                                self.err("COL01", self.L(r, "no_match"), f"NOT_POSSIBLE 은 FULL_KEY 경로에서만 ({p})")
                            p = self.paths[p].get("from")
                    if nm == "LITERAL" and self.need(r, "no_match_value", "미일치 처리 LITERAL 이면"):
                        if not is_literal(r["no_match_value"]):
                            self.err("G04", self.L(r, "no_match_value"), "리터럴('...' 또는 숫자)")
                    if d == "TEXT" and pf:
                        if not any(c.get("path_id") == pf[0] and c.get("source_value") == "$SY.LANGU"
                                   for c in self.rows["4-1_경로조건"]):
                            self.err("COL08", sloc, f"{pf[0]} 에 언어 조건(= $SY.LANGU) 없음")
                        cc = r.get("code_column", "")
                        if present(cc) and cc not in cols:
                            self.err("G07", self.L(r, "code_column"), f"코드 컬럼 {cc} 없음")
                elif d == "AGGREGATE" and present(src):
                    fn = r.get("agg_function", "")
                    pf = self.path_field(src, sloc, {base, tid}, to_many=True, allow_star=(fn == "COUNT"))
                    if pf:
                        deps[(tid, cname)] |= pf[2]
                    uom = r.get("agg_uom", "")
                    if r.get("data_type") in ("CURR", "QUAN"):
                        if uom == "NOT_APPLICABLE":
                            self.err("G08", self.L(r, "agg_uom"), "금액/수량 집계 → 통화/단위 처리 필수")
                        if uom == "SAME_AS_REF_COLUMN" and not present(r.get("desc", "")):
                            self.err("G08", self.L(r, "desc"), "SAME_AS_REF_COLUMN 근거를 설명에")
                elif d == "CALC" and present(r.get("expression", "")):
                    toks = self.expr_tokens(r["expression"], self.L(r, "expression"), cols, tid)
                    deps[(tid, cname)] |= {(tid, x) for x in toks}
                    if "/" in STR_RE.sub("", r["expression"]) and self.need(r, "zero_div", "산식에 나누기가 있으면"):
                        if not is_literal(r["zero_div"]):
                            self.err("G04", self.L(r, "zero_div"), "0 나누기 값은 리터럴")
                elif d == "CONVERSION":
                    for k in ("conv_source",):
                        if present(r.get(k, "")):
                            self.col_in(tid, r[k], self.L(r, k), deps, cname)
                    tg = r.get("conv_target", "")
                    if present(tg) and not is_literal(tg):
                        self.col_in(tid, tg, self.L(r, "conv_target"), deps, cname)
                    if r.get("conv_kind") == "CURRENCY":
                        self.need(r, "conv_rate_type", "통화 변환이면")
                        if self.need(r, "conv_date", "통화 변환이면"):
                            cd = r["conv_date"]
                            if cd.startswith("$SY."):
                                self.sys_ok(cd, self.L(r, "conv_date"))
                            else:
                                self.col_in(tid, cd, self.L(r, "conv_date"), deps, cname)
                elif d == "CONSTANT" and present(src) and not is_literal(src):
                    self.err("G04", sloc, "CONSTANT 원천은 리터럴")
                if d in ("CASE", "CRITICALITY"):
                    rows = branches.get((tid, cname), [])
                    if not rows:
                        self.err("COL05", self.L(r, "derivation"), f"{tid}.{cname} {d} 인데 5-1 분기 없음")
                    else:
                        self.check_branches(tid, cname, d, rows, cols, deps)
                if d == "CRITICALITY" and present(r.get("crit_target", "")):
                    self.col_in(tid, r["crit_target"], self.L(r, "crit_target"), None, cname)
                if d in ("CALC", "CONVERSION") and r.get("rounding") == "NOT_APPLICABLE" \
                        and r.get("data_type") in ("DEC", "CURR", "QUAN"):
                    self.err("G08", self.L(r, "rounding"), "소수 결과인데 반올림 NOT_APPLICABLE")
                # 타입·참조
                dt = r.get("data_type", "")
                if dt in ("DEC", "CURR", "QUAN") and not re.fullmatch(r"\d+,\d+", r.get("length", "")):
                    self.err("G04", self.L(r, "length"), f"{dt} 길이는 전체,소수 (예 15,2)")
                if dt in ("CURR", "QUAN"):
                    want = "CUKY" if dt == "CURR" else "UNIT"
                    if self.need(r, "ref_column", f"{dt} 이면"):
                        rc = cols.get(r["ref_column"])
                        if not rc or rc.get("data_type") != want:
                            self.err("COL03", self.L(r, "ref_column"), f"{r['ref_column']} 은(는) 같은 테이블의 {want} 컬럼이 아님")
                        else:
                            self.used_cols.add((tid, r["ref_column"]))
                if r.get("key_flag") == "Y":
                    if d != "DIRECT":
                        self.err("TBL02", self.L(r, "key_flag"), "키 컬럼은 DIRECT 여야 함")
                    elif present(src):
                        keysrc.add(src)
                # 표시
                pl = r.get("placement", "")
                if pl in ("SHOW", "SHOW_AND_OP"):
                    self.need(r, "position", f"표시 {pl} 이면")
                if pl in ("SHOW_AND_OP", "OP_ONLY"):
                    if not op_on:
                        self.err("OV03", self.L(r, "placement"), "Object Page 사용 N 인데 OP 표시")
                    elif self.need(r, "op_section", f"표시 {pl} 이면"):
                        s = self.sections.get(r["op_section"])
                        if not s:
                            self.err("G07", self.L(r, "op_section"), f"섹션 {r['op_section']} 없음")
                        elif s.get("table_id") != tid or s.get("section_type") == "SUBTABLE":
                            self.err("COL07", self.L(r, "op_section"), f"{r['op_section']} 은(는) {tid} 의 필드 섹션이 아님")
                if present(r.get("action", "")) and r["action"] not in self.br:
                    self.err("G07", self.L(r, "action"), f"{r['action']} 이(가) 8_업무규칙 에 없음")
            if tid in self.grain and keysrc != self.grain[tid]:
                self.err("TBL02", self.L(self.tables[tid], "grain"), f"키=Y 컬럼 원천 {fmt(keysrc)} ≠ grain {fmt(self.grain[tid])}")
        for (tid, cname), rows in branches.items():
            r = self.cols.get(tid, {}).get(cname)
            if not r:
                self.err("G07", self.L(rows[0], "column"), f"{tid}.{cname} 컬럼 없음")
            elif r.get("derivation") not in ("CASE", "CRITICALITY"):
                self.err("COL05", self.L(rows[0], "column"), f"{tid}.{cname} 은(는) CASE/CRITICALITY 가 아닌데 분기 있음")
        self.check_compare(deps)
        # 순환
        state = {}

        def visit(n, path):
            if state.get(n) == 1:
                r = self.cols[n[0]][n[1]]
                self.err("COL06", self.L(r, "column"), "순환: " + " → ".join(f"{a}.{b}" for a, b in path + [n]))
                return
            if state.get(n):
                return
            state[n] = 1
            for m in deps.get(n, ()):
                visit(m, path + [n])
            state[n] = 2
        for n in list(deps):
            visit(n, [])

    def check_compare(self, deps):
        self.cmps = self.index("5-2_비교규칙", "cmp_id")
        by_status = defaultdict(list)
        for cid, r in self.cmps.items():
            tid, sc = r.get("table_id", ""), r.get("status_column", "")
            cols = self.cols.get(tid)
            if tid not in self.tables or cols is None:
                self.err("G07", self.L(r, "table_id"), f"테이블 {tid} 없음")
                continue
            st = cols.get(sc)
            if not st or st.get("derivation") != "COMPARE_STATUS":
                self.err("CMP01", self.L(r, "status_column"), f"{tid}.{sc} 은(는) COMPARE_STATUS 컬럼이 아님")
            else:
                by_status[(tid, sc)].append(r)
            if present(r.get("left_column", "")):
                self.col_in(tid, r["left_column"], self.L(r, "left_column"), deps, sc)
            chk, rt, rv = r.get("check", ""), r.get("right_type", ""), r.get("right_value", "")
            if chk == "NOT_INITIAL":
                if rt != "NONE":
                    self.err("CMP01", self.L(r, "right_type"), "NOT_INITIAL 은 오른쪽 유형 NONE")
            else:
                if rt == "NONE":
                    self.err("CMP01", self.L(r, "right_type"), f"{chk} 는 오른쪽 값 필요")
                elif self.need(r, "right_value", f"통과 조건 {chk}"):
                    if rt == "COLUMN":
                        self.col_in(tid, rv, self.L(r, "right_value"), deps, sc)
                    elif rt == "CONST" and not is_literal(rv):
                        self.err("G04", self.L(r, "right_value"), "CONST 는 리터럴")
            if chk in ("TOL_ABS", "TOL_PCT") and self.need(r, "tolerance", f"{chk} 면"):
                if not NUM_RE.match(r["tolerance"]):
                    self.err("G04", self.L(r, "tolerance"), "허용오차는 숫자")
            if present(r.get("error_code", "")) and not is_literal(r["error_code"]):
                self.err("G04", self.L(r, "error_code"), "오류 코드는 리터럴 ('...')")
        for (tid, sc), rows in by_status.items():
            seqs, codes = set(), set()
            ok = self.cols[tid][sc].get("status_ok_value", "")
            for r in rows:
                if r.get("seq") in seqs:
                    self.err("CMP01", self.L(r, "seq"), f"{tid}.{sc} 순번 {r.get('seq')} 중복")
                seqs.add(r.get("seq"))
                if r.get("error_code") in codes or r.get("error_code") == ok:
                    self.err("CMP01", self.L(r, "error_code"), f"오류 코드 {r.get('error_code')} 중복 또는 OK 값과 같음")
                codes.add(r.get("error_code"))
        for tid, cols in self.cols.items():
            for c, r in cols.items():
                if r.get("derivation") == "COMPARE_STATUS":
                    if (tid, c) not in by_status:
                        self.err("CMP02", self.L(r, "derivation"), f"{tid}.{c} 비교 규칙(5-2)이 없음")
                    if present(r.get("status_ok_value", "")) and not is_literal(r["status_ok_value"]):
                        self.err("G04", self.L(r, "status_ok_value"), "OK 값은 리터럴")
        self.status_codes = {k: {r.get("error_code") for r in v} | {self.cols[k[0]][k[1]].get("status_ok_value")}
                             for k, v in by_status.items()}

    def col_in(self, tid, name, loc, deps, owner):
        if name not in self.cols.get(tid, {}):
            self.err("G07", loc, f"컬럼 {name} 이(가) {tid} 에 없음")
            return False
        self.used_cols.add((tid, name))
        if deps is not None:
            deps[(tid, owner)].add((tid, name))
        return True

    def expr_tokens(self, expr, loc, cols, tid):
        pos, names, depth = 0, set(), 0
        for x, f in DOT_RE.findall(STR_RE.sub("''", expr)):
            self.err("COL04", loc, f"산식에 필드 {x}.{f} 직접 사용 불가 → 숨김 컬럼으로 정의하고 컬럼명으로")
        expr = DOT_RE.sub("0", expr)
        while pos < len(expr):
            m = TOKEN_RE.match(expr, pos)
            if not m or m.end() == pos:
                if expr[pos:].strip():
                    self.err("COL04", loc, f"산식에 허용되지 않는 부분: '{expr[pos:].strip()}' (컬럼명·숫자·'리터럴'·+-*/() 만)")
                break
            pos = m.end()
            if m.group(3):
                if m.group(3) not in cols:
                    self.err("COL04", loc, f"산식의 {m.group(3)} 은(는) 같은 테이블 컬럼이 아님 (필드는 숨김 컬럼으로 정의)")
                else:
                    names.add(m.group(3))
            if m.group(4) == "(":
                depth += 1
            if m.group(4) == ")":
                depth -= 1
        if depth:
            self.err("COL04", loc, "괄호 짝이 맞지 않음")
        for n in names:
            self.used_cols.add((tid, n))
        return names

    def check_branches(self, tid, cname, d, rows, cols, deps):
        by = defaultdict(list)
        for r in rows:
            by[r.get("branch", "")].append(r)
        try:
            keys = sorted(by, key=int)
        except ValueError:
            self.err("G04", self.L(rows[0], "branch"), "분기는 숫자")
            return
        self.branch_count[(tid, cname)] = len(keys)
        else_br = [k for k in keys if any(x.get("cond_column") == "ELSE" for x in by[k])]
        if len(else_br) != 1 or else_br[0] != keys[-1] or len(by[keys[-1]]) != 1:
            self.err("COL05", self.L(rows[0], "column"), f"{tid}.{cname}: ELSE 는 정확히 1개, 마지막 분기, 단일 행")

        def res(v, loc):
            self.col_in(tid, v, loc, deps, cname)
        for k in keys:
            first = [x for x in by[k] if x.get("cond_seq") == "1"]
            if not first:
                self.err("G08", self.L(by[k][0], "cond_seq"), f"분기 {k}: 조건순번 1 없음")
            elif self.need(first[0], "result", "조건순번 1 이면"):
                v, loc = first[0]["result"], self.L(first[0], "result")
                if d == "CRITICALITY":
                    if v not in ("0", "1", "2", "3"):
                        self.err("COL05", loc, "CRITICALITY 결과는 0(중립) 1(빨강) 2(노랑) 3(녹색)")
                elif v.startswith("$SY."):
                    self.sys_ok(v, loc)
                elif not is_literal(v):
                    res(v, loc)
            for x in by[k]:
                if x.get("cond_column") == "ELSE":
                    continue
                res(x.get("cond_column", ""), self.L(x, "cond_column"))
                if not present(x.get("operator", "")):
                    self.err("G08", self.L(x, "operator"), "ELSE 가 아니면 연산자 필수")
                    continue
                self.cond_value(x, "operator", "value_type", ["value1", "value2"], x, res)

    def check_sf(self):
        allowed = {"PARAMETER": {"SINGLE"}, "CHECKBOX": {"SINGLE"}, "RADIOBUTTON": {"SINGLE"},
                   "SELECT_OPTIONS": {"RANGE", "MULTI_VALUE", "SINGLE_INTERVAL"}}
        for sid, r in self.sfs.items():
            tid, c = r.get("table_id", ""), r.get("target_column", "")
            if tid not in self.tables:
                self.err("G07", self.L(r, "table_id"), f"테이블 {tid} 없음")
            elif present(c):
                self.col_in(tid, c, self.L(r, "target_column"), None, None)
            at, ik = r.get("asis_type", ""), r.get("input_kind", "")
            if at in allowed and ik and ik not in allowed[at]:
                self.err("SF01", self.L(r, "input_kind"), f"As-Is {at} → 입력 방식 {', '.join(sorted(allowed[at]))}")
            if at != "NONE":
                self.need(r, "asis_param", "As-Is 항목이 있으면")
            if r.get("mandatory") == "N":
                if self.need(r, "empty_meaning", "필수 N 이면") and at == "PARAMETER" \
                        and r["empty_meaning"] == "NO_FILTER" and not present(r.get("desc", "")):
                    self.err("SF02", self.L(r, "empty_meaning"),
                             "As-Is PARAMETERS 는 비면 초기값과 비교됨. NO_FILTER 면 As-Is 의 분기(IF/동적 WHERE)를 설명에")
            if at in ("CHECKBOX", "RADIOBUTTON"):
                self.need(r, "value_mapping", f"As-Is {at} 이면")
            if present(r.get("default", "")):
                self.sys_ok(r["default"], self.L(r, "default"))
            for b in split_list(r.get("check_rule", "")):
                if b not in self.br:
                    self.err("G07", self.L(r, "check_rule"), f"{b} 이(가) 8_업무규칙 에 없음")
            if r.get("tobe_impl") == "REMOVED":
                self.need(r, "removal_reason", "REMOVED 이면")

    def check_op(self):
        subs = set()
        for sid, s in self.sections.items():
            if s.get("table_id") not in self.tables:
                self.err("G07", self.L(s, "table_id"), f"테이블 {s.get('table_id')} 없음")
            if s.get("section_type") == "SUBTABLE" and self.need(s, "subtable", "SUBTABLE 이면"):
                st = self.tables.get(s["subtable"])
                if not st or st.get("role") != "OP_SUBTABLE" or st.get("parent_table") != s.get("table_id"):
                    self.err("TBL01", self.L(s, "subtable"), f"{s['subtable']} 은(는) {s.get('table_id')} 의 OP_SUBTABLE 이 아님")
                subs.add(s["subtable"])
        for tid, t in self.tables.items():
            if t.get("role") == "OP_SUBTABLE" and tid not in subs:
                self.err("TBL01", self.L(t, "role"), f"{tid} 하위 테이블이 7_OP레이아웃 SUBTABLE 섹션에 없음")

    def check_br(self):
        bo = self.ov_get("tobe_bo_type")[0]
        closed = set()
        for i in self.iss.values():
            if i.get("status") == "CLOSED":
                closed |= set(split_list(i.get("related", "")))
        for bid, r in self.br.items():
            tg, tloc = r.get("target", ""), self.L(r, "target")
            if re.fullmatch(r"T\d{2}", tg):
                if tg not in self.tables:
                    self.err("G07", tloc, f"테이블 {tg} 없음")
            elif re.fullmatch(r"SF\d{2}", tg):
                if tg not in self.sfs:
                    self.err("G07", tloc, f"{tg} 없음")
            elif present(tg):
                self.col_ref(tg, tloc)
            if r.get("trigger") in ("ON_MODIFY_UPDATE", "ON_SAVE_UPDATE") and self.need(r, "trigger_columns", "UPDATE 트리거면"):
                for x in split_list(r["trigger_columns"]):
                    self.col_ref(x, self.L(r, "trigger_columns"))
            cond = r.get("condition", "")
            if present(cond) and cond != "ALWAYS" and not self.free_refs(cond, self.L(r, "condition")):
                self.err("BR02", self.L(r, "condition"), "조건에 참조가 없음 → T01.컬럼 / $P.xxx / $SY.xxx 로")
            if r.get("rule_type") in ("INPUT_CHECK", "VALIDATION", "AUTHORIZATION"):
                self.need(r, "message_id", f"{r.get('rule_type')} 이면")
            if present(r.get("message_id", "")):
                self.used_msgs.add(r["message_id"])
                if r["message_id"] not in self.msg:
                    self.err("G07", self.L(r, "message_id"), f"{r['message_id']} 이(가) 10_메시지 에 없음")
            ti = r.get("tobe_impl", "")
            if ti == "REMOVED" and bid not in closed:
                self.err("BR01", self.L(r, "tobe_impl"), f"{bid} REMOVED → 관련 ID 에 {bid} 가 있는 CLOSED 결정 필요")
            if ti != "REMOVED":
                self.need(r, "tobe_name", "REMOVED 가 아니면")
            if bo in QUERY_BO and ti.startswith("BDEF_"):
                self.err("OV02", self.L(r, "tobe_impl"), f"구현 유형 {bo} 에는 BDEF 가 없음 → {ti} 불가")

    def check_wr(self):
        wfm = defaultdict(list)
        for r in self.rows["9-1_쓰기필드"]:
            wfm[r.get("wr_id", "")].append(r)
            if r.get("wr_id") not in self.wr:
                self.err("G07", self.L(r, "wr_id"), f"{r.get('wr_id')} 이(가) 9_DB변경 에 없음")
        for wid, w in self.wr.items():
            a = w.get("target_alias", "")
            if a not in self.src:
                self.err("G07", self.L(w, "target_alias"), f"{a} 이(가) 2_소스객체 에 없음")
            elif self.src[a].get("usage") not in ("WRITE", "READ_WRITE", "CALL"):
                self.err("G07", self.L(w, "target_alias"), f"{a} 용도가 WRITE/READ_WRITE/CALL 이 아님")
            rs = w.get("row_source", "")
            if rs != "UI_INPUT" and rs not in self.tables:
                self.err("G07", self.L(w, "row_source"), "행 원천은 테이블 ID 또는 UI_INPUT")
            tf = set()
            for f in wfm.get(wid, []):
                tf.add(f.get("target_field"))
                st, sv, loc = f.get("source_type"), f.get("source", ""), self.L(f, "source")
                if st == "COLUMN":
                    if rs in self.tables:
                        self.col_in(rs, sv, loc, None, None)
                elif st == "CONST" and not is_literal(sv):
                    self.err("G04", loc, "CONST 는 리터럴")
                elif st == "SYSTEM":
                    self.sys_ok(sv, loc)
            if not tf:
                self.err("WR01", self.L(w, "wr_id"), f"{wid} 의 9-1 필드 없음")
            for k in split_list(w.get("key_fields", "")):
                if k not in tf:
                    self.err("WR01", self.L(w, "key_fields"), f"키 필드 {k} 가 9-1 에 없음")

    def check_msg(self):
        for mid, r in self.msg.items():
            t = r.get("text", "")
            n = len(set(re.findall(r"&([1-4])", t))) + len(re.findall(r"&(?![1-4])", t))
            vs = [r.get(f"var{i}", "") for i in range(1, 5)]
            if n != len([v for v in vs if present(v)]):
                self.err("MSG01", self.L(r, "text"), f"텍스트 변수 {n}개 ≠ 지정 변수 {len([v for v in vs if present(v)])}개")
            for i, v in enumerate(vs, 1):
                if present(v) and not is_literal(v) and not self.free_refs(v, self.L(r, f"var{i}")):
                    self.err("G04", self.L(r, f"var{i}"), "변수는 리터럴 또는 T01.컬럼 / $P / $SY")
            if r.get("msg_type") == "A":
                self.warn("MSG01", self.L(r, "msg_type"), "유형 A 는 RAP 에 없음 → E + 처리 중단")
            if r.get("tobe_handling") == "NOT_USED" and not present(r.get("desc", "")):
                self.err("G08", self.L(r, "desc"), "NOT_USED 사유 필수")

    def check_tc(self):
        cov = defaultdict(int)
        for r in self.index("11_테스트케이스", "tc_id").values():
            for t in split_list(r.get("targets", "")):
                ok = (t in self.tables or t in self.sfs or t in self.br or t in self.wr or t in self.cmps or
                      (re.fullmatch(r"T\d{2}\.[A-Z][A-Z0-9_]*", t) and t.split(".")[1] in self.cols.get(t.split(".")[0], {})))
                if not ok:
                    self.err("G07", self.L(r, "targets"), f"대상 {t} 없음")
                cov[t] += 1
        need = {}
        for tid, t in self.tables.items():
            need[tid] = (1, "테이블", t)
        for tid, cols in self.cols.items():
            for c, r in cols.items():
                d = r.get("derivation")
                if d in ("DIRECT", "CONSTANT") or (d == "LOOKUP" and r.get("no_match") == "NOT_POSSIBLE"):
                    continue
                if d == "AGGREGATE" and r.get("agg_empty_value") == "NOT_POSSIBLE":
                    # 0건 불가 주장은 증명될 때만 인정 → 0건 테스트 면제
                    if not self.self_match_path(tid, (r.get("source") or "").split(".")[0]):
                        self.err("AGG05", self.L(r, "agg_empty_value"),
                                 f"{tid}.{c}: NOT_POSSIBLE 은 자기 행이 반드시 포함되는 경로만 (대상 = 기준 소스, 조건 전부 EQ + 같은 필드의 DIRECT 컬럼)")
                    n = 1
                else:
                    n = self.branch_count.get((tid, c), 1) if d in ("CASE", "CRITICALITY") else (2 if d == "AGGREGATE" else 1)
                why = {"CASE": "분기 수", "CRITICALITY": "분기 수", "AGGREGATE": "값 있음 + 0건"}.get(d, d)
                need[f"{tid}.{c}"] = (n, why, r)
        for c, r in self.cmps.items():
            need[c] = (1, "비교 규칙 실패 케이스", r)
        for s, r in self.sfs.items():
            if present(r.get("value_mapping", "")):
                need[s] = (1, "값 매핑 선택필드", r)
        for b, r in self.br.items():
            need[b] = (1, "업무 규칙", r)
        for w, r in self.wr.items():
            need[w] = (1, "DB 변경", r)
        for t, (n, why, row) in need.items():
            if cov.get(t, 0) == 0:
                self.err("TC01", row["_row"], f"{t} ({why}) 테스트 케이스 없음")
            elif cov[t] < n:
                self.err("TC02", row["_row"], f"{t}: {why} {n}건 필요, 현재 {cov[t]}건")

    def check_iss(self):
        for iid, r in self.iss.items():
            if r.get("status") == "OPEN":
                self.err("ISS01", self.L(r, "status"), f"{iid} OPEN: {r.get('content', '')}")
            if r.get("status") == "CLOSED":
                self.need(r, "resolution", "CLOSED 이면")

    def check_usage(self):
        used_alias = {a for a, _ in self.used_fields}
        used_alias |= {t.get("base_alias") for t in self.tables.values()} | {w.get("target_alias") for w in self.wr.values()}
        used_alias |= {p.get("target_alias") for p in self.paths.values()}
        for a, r in self.src.items():
            if a not in used_alias:
                self.warn("SRC03", r["_row"], f"소스 {a} ({r.get('object_name')}) 를 쓰는 곳이 없음")
        for a, f in sorted(self.used_fields):
            s = self.src.get(a)
            if s and s.get("cloud_status") in ("NOT_RELEASED", "DEPRECATED") and (a, f) not in self.sfm:
                self.err("SRC02", "2-1_필드매핑", f"{a}.{f} ({s.get('object_name')}-{f}) 의 To-Be 필드 매핑 없음")
        for (a, f), r in self.sfm.items():
            cv = r.get("conversion", "")
            if cv == "IMPLIED":
                if r.get("tobe_field", "-") not in ("-", ""):
                    self.err("SRC04", self.L(r, "tobe_field"), f"{a}.{f} IMPLIED: To-Be 필드는 '-' (To-Be 소스가 이미 보장 → 조건 생략)")
                bad = [l for l in self.field_locs.get((a, f), []) if "3-1_행조건" not in str(l)]
                if bad:
                    self.err("SRC04", self.L(r, "conversion"), f"{a}.{f} IMPLIED 인데 행 조건 밖에서 씀: {', '.join(map(str, bad[:3]))}")
            elif cv in ("NONE", "SEMANTIC", "TYPE_CAST") and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", r.get("tobe_field", "")):
                self.err("SRC04", self.L(r, "tobe_field"), f"{a}.{f}: To-Be 필드 '{r.get('tobe_field')}' 는 필드명이 아님")
        for p, r in self.paths.items():
            if p not in self.used_paths:
                self.warn("PATH05", r["_row"], f"경로 {p} 를 쓰는 컬럼/조건이 없음")
        used = self.used_cols
        for tid, cols in self.cols.items():
            for c, r in cols.items():
                if r.get("placement") == "HIDDEN" and r.get("key_flag") != "Y" and (tid, c) not in used \
                        and r.get("derivation") != "CRITICALITY":
                    self.warn("COL09", r["_row"], f"숨김 컬럼 {tid}.{c} 를 쓰는 곳이 없음")
        for m, r in self.msg.items():
            if m not in self.used_msgs:
                self.warn("MSG02", r["_row"], f"{m} 를 쓰는 규칙 없음")

    # ============================================================ 출력
    def result(self):
        e = sum(1 for f in self.findings if f["severity"] == "ERROR")
        return ("PASS" if e == 0 else "FAIL"), e, len(self.findings) - e

    def sorted_findings(self):
        return sorted(self.findings, key=lambda x: (x["severity"] != "ERROR", x["loc"]))

    def text(self):
        res, e, w = self.result()
        out = [f"설계서: {self.path}", f"결과: {res}  (ERROR {e}, WARN {w})", ""]
        for f in self.sorted_findings():
            out.append(f"[{f['severity']:<5}] {f['rule']:<6} {f['loc']:<20} {f['msg']}")
        return "\n".join(out)

    def markdown(self):
        res, e, w = self.result()
        out = [f"# 설계서 검사 결과: **{res}**", "", f"- 파일: `{self.path}`", f"- ERROR {e}, WARN {w}", "",
               "| 심각도 | 규칙 | 위치 | 내용 | 규칙 설명 |", "|---|---|---|---|---|"]
        for f in self.sorted_findings():
            out.append(f"| {f['severity']} | {f['rule']} | {f['loc']} | {f['msg'].replace('|', '/')} | {RULES.get(f['rule'], '')} |")
        return "\n".join(out) + "\n"

    def json(self):
        res, e, w = self.result()
        strip = lambda rows: [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]  # noqa: E731
        return dict(result=res, errors=e, warnings=w, findings=self.findings,
                    overview={k: v for k, (v, _) in self.ov.items()},
                    sheets={n: strip(rs) for n, rs in self.rows.items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx")
    ap.add_argument("--json", help="정규화된 설계서 + 결과 JSON")
    ap.add_argument("--report", help="결과 마크다운")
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
