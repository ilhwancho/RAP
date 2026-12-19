"""Classic ABAP → RAP(Fiori Elements List Report) 전환 설계서: 컬럼 중심 구조.

화면 = 테이블(LR 메인 1개 + Object Page 하위 테이블) × 컬럼.
  - 행 정의 (3_테이블, 3-1_행조건): 어떤 행이 나오는가 — 기준 소스, grain, 고정 조건
  - 경로 (4_경로, 4-1_경로조건): 다른 소스로 가는 길 (= CDS association). 한 번만 정의하고 컬럼이 참조
  - 컬럼 (5_컬럼, 5-1_분기): 값이 어떻게 나오는가 — 도출 유형이 필수 요소를 결정
  - 선택필드 (6), Object Page 레이아웃 (7), 업무규칙 (8), DB변경 (9), 메시지 (10), 테스트 (11), 이슈 (12)

시트 레이아웃 (1_개요 제외): 1행 제목, 2행 설명, 4행 헤더, 5행 컬럼 키(기계용, 수정 금지), 6행부터 데이터.
컬럼 req: 'Y' 항상 필수, 'C' 조건부 필수(검사기 규칙), 'N' 선택.
"""
from collections import namedtuple

C = namedtuple("C", "key label width req codes dash pattern note")


def col(key, label, width=14, req="N", codes=None, dash=True, pattern=None, note=""):
    return C(key, label, width, req, codes, dash, pattern, note)


HEADER_ROW, KEY_ROW, DATA_ROW = 4, 5, 6

# ---------------------------------------------------------------- 코드표
CODES = {
    "YN": [("Y", "예"), ("N", "아니오")],
    "PROGRAM_TYPE": [
        ("REPORT_ALV", "선택화면 + ALV 리포트"), ("REPORT_LIST", "WRITE 리스트"), ("DIALOG", "Dynpro 화면"),
        ("BATCH", "백그라운드 잡"), ("INTERFACE", "인터페이스"), ("NEW", "신규 개발 (As-Is 없음)"),
    ],
    "PROCESS_TYPE": [("READ_ONLY", "조회만"), ("CREATE_CHANGE", "생성·변경·삭제"), ("MIXED", "조회 + 일부 변경")],
    "BO_TYPE": [
        ("QUERY_ONLY_CDS", "BDEF 없는 조회 전용 CDS"), ("CUSTOM_ENTITY", "Custom Entity + Query Provider"),
        ("QUERY_CDS_PLUS_JOB", "조회 전용 CDS + 배치 클래스(쓰기는 9_DB변경 *_IN_JOB)"),
        ("MANAGED", "managed BO"), ("MANAGED_UNMANAGED_SAVE", "managed + unmanaged save"),
        ("MANAGED_ADDITIONAL_SAVE", "managed + additional save"), ("UNMANAGED", "unmanaged BO"),
    ],
    "OBJECT_TYPE": [
        ("TABLE", "투명 테이블"), ("DB_VIEW", "DDIC 뷰"), ("CDS_VIEW", "CDS 뷰/엔티티"),
        ("FUNCTION", "함수 모듈"), ("BAPI", "BAPI"), ("CLASS", "클래스"), ("BADI", "BAdI/User-exit"),
    ],
    "USAGE": [("READ", "읽기"), ("WRITE", "쓰기"), ("READ_WRITE", "읽기·쓰기"), ("CALL", "호출")],
    "CLOUD_STATUS": [
        ("RELEASED", "ABAP Cloud 사용 가능 (C1)"), ("NOT_RELEASED", "릴리스 안 됨 → 대체 필수"),
        ("DEPRECATED", "폐기 예정 → 대체 필수"), ("CUSTOM_Z", "자체 Z 객체"),
    ],
    "TOBE_STATUS": [("RELEASED", "릴리스된 표준"), ("CUSTOM_Z", "기존 Z"), ("NEW_Z", "신규 Z")],
    "CONVERSION": [
        ("NONE", "값 그대로"), ("SEMANTIC", "같은 의미·값은 다를 수 있음 (규칙·이슈 근거 필수)"),
        ("IMPLIED", "To-Be 소스가 이미 보장 → 행 조건 생략 (To-Be 필드 '-')"), ("ALPHA", "앞자리 0"), ("UNIT", "단위 코드 변환"), ("CURRENCY_SHIFT", "통화 소수점"),
        ("TYPE_CAST", "타입·길이 변경"), ("OTHER", "기타 (규칙 필수)"),
    ],
    "TABLE_ROLE": [("LR_MAIN", "List Report 메인 테이블 (정확히 1개)"), ("OP_SUBTABLE", "Object Page 하위 테이블")],
    "CARDINALITY": [
        ("N:1", "to-one: 기준 여러 행 → 대상 최대 1행"), ("1:1", "to-one: 1행 ↔ 최대 1행"),
        ("1:N", "to-many: 기준 1행 → 대상 여러 행 (집계 컬럼에서만 사용 가능)"),
    ],
    "MULTI_MATCH": [
        ("FULL_KEY", "대상의 키 필드를 전부 조건으로 연결 → 검사기가 키 누락 검사"),
        ("PICK_BY", "여러 건 중 정렬 기준 첫 건 (정렬 기준 필수)"),
        ("UNIQUE_BY_RULE", "키는 다 안 걸지만 업무 규칙상 1건 (근거 필수, 예: 유효기간 범위)"),
    ],
    "PATH_ASIS": [
        ("SELECT_JOIN", "SELECT ... JOIN"), ("FOR_ALL_ENTRIES", "FOR ALL ENTRIES"), ("LOOP_READ_TABLE", "LOOP + READ TABLE"),
        ("SELECT_IN_LOOP", "LOOP 안 SELECT SINGLE"), ("FM_CALL", "함수 호출"), ("NEW", "As-Is 에 없음"),
    ],
    "PATH_TOBE": [("CDS_ASSOCIATION", "CDS association"), ("CDS_JOIN", "CDS join")],
    "FAE_EMPTY": [
        ("SKIP_SELECT", "드라이버 테이블이 비면 SELECT 안 함"), ("SELECT_ALL_INTENDED", "빈 테이블이면 전건 조회가 의도"),
    ],
    "OPERATOR": [
        ("EQ", "="), ("NE", "<>"), ("GT", ">"), ("GE", ">="), ("LT", "<"), ("LE", "<="),
        ("BT", "BETWEEN 값1 AND 값2"), ("NOT_BT", "NOT BETWEEN"), ("IN_LIST", "IN ('A','B'): 값1 에 콤마 목록"),
        ("CP", "패턴 일치"), ("NP", "패턴 불일치"),
        ("IS_INITIAL", "초기값"), ("IS_NOT_INITIAL", "초기값 아님"), ("IS_NULL", "NULL (경로 미일치)"), ("IS_NOT_NULL", "NULL 아님"),
    ],
    "JOIN_OPERATOR": [("EQ", "="), ("NE", "<>"), ("GT", ">"), ("GE", ">="), ("LT", "<"), ("LE", "<=")],
    "COND_VALUE_TYPE": [
        ("CONST", "리터럴"), ("SYSTEM", "$SY.xxx"), ("FIELD", "필드 ALIAS.FIELD / _경로.FIELD"), ("NONE", "값 없음 (IS_*)"),
    ],
    "PATH_SOURCE_TYPE": [("FIELD", "출발 쪽 필드 (출발이 소스/경로)"), ("COLUMN", "출발 테이블의 컬럼 (출발이 테이블 ID)"),
                         ("CONST", "리터럴"), ("SYSTEM", "$SY.xxx")],
    "BRANCH_VALUE_TYPE": [("CONST", "리터럴"), ("COLUMN", "같은 테이블 컬럼"), ("SYSTEM", "$SY.xxx"), ("NONE", "값 없음 (IS_*)")],
    "DATA_TYPE": [
        ("CHAR", "문자"), ("NUMC", "숫자문자"), ("DATS", "날짜"), ("TIMS", "시간"), ("DEC", "packed"), ("INT", "정수"),
        ("CURR", "금액 (참조 통화 컬럼 필수)"), ("QUAN", "수량 (참조 단위 컬럼 필수)"), ("CUKY", "통화키"), ("UNIT", "단위"),
        ("STRING", "문자열"), ("FLTP", "부동소수"),
    ],
    "DERIVATION": [
        ("DIRECT", "기준 소스 필드 그대로 (원천 = 기준별칭.필드)"),
        ("LOOKUP", "to-one 경로의 필드 (원천 = _경로.필드, 미일치 처리 필수)"),
        ("TEXT", "코드의 텍스트 (원천 = _텍스트경로.필드, 코드 컬럼·언어 조건 필수)"),
        ("AGGREGATE", "to-many 경로 집계 (원천 = _경로.필드 또는 _경로.*, 함수·0건 값 필수)"),
        ("CALC", "같은 테이블 컬럼으로 계산 (산식·0나누기·반올림·NULL 필수)"),
        ("CASE", "조건 분기 (5-1 분기 필수, ELSE 필수)"),
        ("CONVERSION", "통화/단위 변환 (대상·환율유형·기준일 필수)"),
        ("CRITICALITY", "상태 색상 0~3 (5-1 분기, 색상 대상 필수)"),
        ("CONSTANT", "고정값"),
        ("COMPARE_STATUS", "5-2 비교 규칙을 순서대로 평가한 결과 코드 (모두 통과 시 OK 값)"),
    ],
    "CHECK_TYPE": [
        ("NOT_INITIAL", "왼쪽 값이 있어야 함"), ("EQ", "왼쪽 = 오른쪽"), ("NE", "왼쪽 <> 오른쪽"),
        ("GT", ">"), ("GE", ">="), ("LT", "<"), ("LE", "<="),
        ("TOL_ABS", "|왼쪽 - 오른쪽| <= 허용오차"), ("TOL_PCT", "|왼쪽 - 오른쪽| / 오른쪽 * 100 <= 허용오차(%)"),
    ],
    "CMP_RIGHT_TYPE": [("COLUMN", "같은 테이블 컬럼"), ("CONST", "리터럴"), ("NONE", "없음 (NOT_INITIAL)")],
    "SEVERITY": [("ERROR", "오류 (빨강)"), ("WARNING", "경고 (노랑)")],
    "NO_MATCH": [
        ("INITIAL", "초기값/공백 표시"), ("NOT_POSSIBLE", "미일치 불가 (FK 보장, FULL_KEY 경로만)"),
        ("LITERAL", "'미일치 값' 의 리터럴 표시"),
    ],
    "AGG_FUNCTION": [("SUM", "합계"), ("COUNT", "건수 (원천 _경로.*)"), ("COUNT_DISTINCT", "고유 건수"),
                     ("MIN", "최소"), ("MAX", "최대"), ("AVG", "평균")],
    "AGG_UOM": [
        ("SAME_AS_REF_COLUMN", "대상 행의 통화/단위가 참조 컬럼과 같음이 보장 (설명에 근거)"),
        ("CONVERT_BEFORE_AGG", "집계 전에 참조 컬럼 통화/단위로 변환"),
        ("NOT_APPLICABLE", "금액·수량 아님"),
    ],
    "ROUNDING": [
        ("ROUND_HALF_UP", "반올림"), ("ROUND_HALF_EVEN", "은행가 반올림"), ("TRUNCATE", "버림"), ("CEILING", "올림"),
        ("NOT_APPLICABLE", "정수/문자 결과"),
    ],
    "CONV_KIND": [("CURRENCY", "통화 변환"), ("UNIT", "단위 변환")],
    "PLACEMENT": [
        ("SHOW", "테이블(리스트/하위 테이블)에 표시"), ("SHOW_AND_OP", "테이블 + Object Page 섹션"),
        ("OP_ONLY", "Object Page 섹션에만"), ("HIDDEN", "표시 안 함 (필터·계산·참조용)"),
    ],
    "ASIS_PARAM_TYPE": [
        ("PARAMETER", "PARAMETERS"), ("SELECT_OPTIONS", "SELECT-OPTIONS"), ("CHECKBOX", "AS CHECKBOX"),
        ("RADIOBUTTON", "RADIOBUTTON"), ("NONE", "As-Is 에 없음 (신규 필터)"),
    ],
    "INPUT_KIND": [
        ("SINGLE", "단일값"), ("MULTI_VALUE", "여러 단일값 (NO INTERVALS)"), ("RANGE", "범위·다중 (select-options)"),
        ("SINGLE_INTERVAL", "범위 1개 (NO-EXTENSION)"),
    ],
    "EMPTY_MEANING": [
        ("NO_FILTER", "비우면 조건 없음"), ("MATCH_INITIAL", "비우면 초기값인 행만 (PARAMETERS 기본 동작!)"),
    ],
    "SF_TOBE": [
        ("FILTER_FIELD", "@UI.selectionField"), ("MANDATORY_FILTER", "@Consumption.filter.mandatory"),
        ("CDS_PARAMETER", "CDS 파라미터"), ("REMOVED", "제거 (사유 필수)"),
    ],
    "SECTION_TYPE": [
        ("HEADER_FIELD_GROUP", "헤더 필드 그룹"), ("HEADER_DATAPOINT", "헤더 KPI"),
        ("FIELD_GROUP", "본문 필드 그룹"), ("SUBTABLE", "하위 테이블"),
    ],
    "BR_TYPE": [
        ("INPUT_CHECK", "입력 체크"), ("VALIDATION", "저장 전 검증"), ("DETERMINATION", "값 자동 세팅"),
        ("ACTION", "버튼"), ("NAVIGATION", "핫스팟/이동"), ("FEATURE_CONTROL", "활성 제어"),
        ("AUTHORIZATION", "권한"), ("NUMBERING", "채번"), ("LOCK", "잠금"),
    ],
    "BR_TRIGGER": [
        ("SELECTION_SCREEN", "선택화면"), ("ON_MODIFY_CREATE", "생성 시 즉시"), ("ON_MODIFY_UPDATE", "변경 시 즉시 (트리거 컬럼 필수)"),
        ("ON_SAVE_CREATE", "저장 (생성)"), ("ON_SAVE_UPDATE", "저장 (변경, 트리거 컬럼 필수)"), ("ON_DELETE", "삭제"),
        ("USER_ACTION", "사용자 클릭"), ("ALWAYS", "항상 (조회 시)"), ("JOB_RUN", "배치 실행 (처리 단위마다)"),
    ],
    "BR_TOBE": [
        ("UI_ANNOTATION", "UI 주석"), ("BDEF_VALIDATION", "validation"), ("BDEF_DETERMINATION", "determination"),
        ("BDEF_ACTION", "action"), ("BDEF_FEATURE_CONTROL", "features"), ("BDEF_AUTHORIZATION", "authorization master"),
        ("DCL", "CDS 접근 제어"), ("BDEF_NUMBERING", "numbering"), ("BDEF_LOCK", "lock master"),
        ("QUERY_PROVIDER_CHECK", "Custom Entity 쿼리에서 체크"), ("JOB_CLASS", "Application Job 클래스"),
        ("REMOVED", "제거 (ISS 결정 필수)"),
    ],
    "WR_OPERATION": [
        ("INSERT", "INSERT"), ("UPDATE", "UPDATE"), ("MODIFY", "MODIFY"), ("DELETE", "DELETE"),
        ("BAPI_CALL", "BAPI"), ("FM_UPDATE_TASK", "IN UPDATE TASK"),
    ],
    "WR_TOBE": [
        ("MANAGED_SAVE", "managed 저장"), ("UNMANAGED_SAVE", "save_modified 구현"), ("ADDITIONAL_SAVE", "additional save"),
        ("EML_RELEASED_BO", "릴리스 BO 에 EML"), ("RELEASED_API_IN_SAVE", "save 단계 릴리스 API"),
        ("EML_IN_JOB", "배치 클래스에서 EML + COMMIT ENTITIES (처리 단위별 커밋)"), ("SQL_IN_JOB", "배치 클래스에서 Z 테이블 UPDATE + COMMIT WORK"),
    ],
    "WFM_SOURCE": [("COLUMN", "테이블 컬럼"), ("CONST", "리터럴"), ("SYSTEM", "$SY.xxx"), ("UI_INPUT", "사용자 입력")],
    "MSG_TYPE": [("E", "에러"), ("W", "경고"), ("I", "정보"), ("S", "성공"), ("A", "중단 (RAP 없음)")],
    "MSG_TOBE": [
        ("REPORTED_FAILED", "reported + failed"), ("REPORTED_ONLY", "reported 만"),
        ("APPLICATION_LOG", "Application Log"), ("NOT_USED", "미사용 (사유 필수)"),
    ],
    "TEST_METHOD": [
        ("ABAP_UNIT_CDS_TEST_ENV", "ABAP Unit + CDS test double"), ("ABAP_UNIT_EML", "ABAP Unit + EML"),
        ("ODATA_CALL", "OData 호출 비교"), ("MANUAL_UI", "수동 UI"),
        ("E2E_SYSTEM", "실시스템 E2E (수신 데이터 → 배치 → 결과 조회)"),
    ],
    "ISS_KIND": [("QUESTION", "질문"), ("DECISION", "결정"), ("RISK", "위험"), ("ASSUMPTION", "가정")],
    "ISS_STATUS": [("OPEN", "미결 → FAIL"), ("CLOSED", "종결 (결과 필수)")],
}

# ---------------------------------------------------------------- 1_개요
OVERVIEW = [
    ("program_id", "As-Is 프로그램", "Y", None, r"^([ZY][A-Z0-9_/]+|-)$", "REPORT 이름 (신규면 -)"),
    ("tcode", "As-Is T-code", "N", None, None, "없으면 -"),
    ("program_type", "프로그램 유형", "Y", "PROGRAM_TYPE", None, ""),
    ("process_type", "처리 유형", "Y", "PROCESS_TYPE", None, "DB 변경이 있으면 READ_ONLY 금지"),
    ("summary", "업무 목적", "Y", None, None, "누가, 무엇을 위해, 무엇을 보는지/바꾸는지"),
    ("tobe_bo_type", "To-Be 구현 유형", "Y", "BO_TYPE", None, ""),
    ("draft", "Draft 사용", "Y", "YN", None, "조회 전용이면 N"),
    ("object_page", "Object Page 사용", "Y", "YN", None, "Y 면 7_OP레이아웃 필수"),
    ("tobe_package", "To-Be 패키지", "Y", None, r"^Z[A-Z0-9_]+$", ""),
    ("tobe_service_def", "서비스 정의", "Y", None, r"^Z[A-Z0-9_]+$", "ZUI_..."),
    ("tobe_binding", "서비스 바인딩", "Y", None, r"^Z[A-Z0-9_]+$", "ZUI_..._O4"),
    ("data_volume", "예상 데이터량", "Y", None, None, "1회 결과 건수 + 주요 소스 건수"),
    ("author", "작성자", "Y", None, None, ""),
    ("reviewer", "검토자", "Y", None, None, ""),
    ("version", "버전", "Y", None, None, "변경이력 최신 버전과 일치"),
]

SHEETS = {}


def sheet(name, title, desc, cols, id_key=None):
    SHEETS[name] = dict(name=name, title=title, desc=desc, cols=cols, id_key=id_key)


COLNAME_RE = r"^[A-Z][A-Z0-9_]*$"

sheet("2_소스객체", "2. 소스 객체 (SRC)",
      "As-Is 가 읽거나 쓰거나 호출하는 테이블·뷰·함수. 별칭은 필드 참조(별칭.필드)에 쓰임. 키 필드는 경로의 유일성 검사에 쓰임",
      [col("alias", "별칭", 8, "Y", dash=False, pattern=r"^[A-Z][A-Z0-9_]{0,9}$", note="대문자 1~10자, 유일"),
       col("object_name", "As-Is 객체명", 14, "Y", dash=False),
       col("object_type", "객체 유형", 11, "Y", "OBJECT_TYPE", dash=False),
       col("usage", "용도", 10, "Y", "USAGE", dash=False),
       col("key_fields", "키 필드", 20, "C", note="TABLE/DB_VIEW/CDS_VIEW 면 필수. MANDT 제외, 콤마 (예: MATNR, SPRAS)"),
       col("cloud_status", "Cloud 릴리스", 13, "Y", "CLOUD_STATUS", dash=False),
       col("tobe_object", "To-Be 대체 객체", 22, "C", note="NOT_RELEASED/DEPRECATED 면 필수"),
       col("tobe_status", "대체 상태", 10, "C", "TOBE_STATUS"),
       col("desc", "설명", 24)], id_key="alias")

sheet("2-1_필드매핑", "2-1. 소스 필드 매핑 (SFM)",
      "릴리스 안 된 소스의 필드는 설계서 어디에서 쓰든 여기서 To-Be 필드로 매핑",
      [col("alias", "별칭", 8, "Y", dash=False),
       col("asis_field", "As-Is 필드", 12, "Y", dash=False, pattern=r"^[A-Z][A-Z0-9_]*$"),
       col("asis_type", "데이터 엘리먼트", 14, "Y", dash=False),
       col("tobe_field", "To-Be 필드", 28, "Y", note="IMPLIED 면 -"),
       col("conversion", "값 변환", 13, "Y", "CONVERSION", dash=False),
       col("conversion_rule", "변환 규칙", 30, "C", note="NONE 이 아니면 필수"),
       col("desc", "설명", 24)])

sheet("3_테이블", "3. 테이블 = 행 정의 (TBL)",
      "화면의 테이블마다 1행: 한 행이 무엇인지(기준 소스·grain), 하위 테이블이면 상위와의 연결",
      [col("table_id", "테이블 ID", 8, "Y", dash=False, pattern=r"^T\d{2}$"),
       col("role", "역할", 13, "Y", "TABLE_ROLE", dash=False),
       col("label", "화면 제목", 16, "Y", dash=False),
       col("base_alias", "기준 소스", 9, "Y", dash=False, note="2_소스객체 별칭. 테이블 1행 = 이 소스 1행"),
       col("grain", "grain", 22, "Y", dash=False, note="기준별칭.필드, 콤마. 키=Y 컬럼과 일치해야 함"),
       col("parent_table", "상위 테이블", 9, "C", note="OP_SUBTABLE 이면 필수"),
       col("parent_link", "상위 연결", 26, "C", note="OP_SUBTABLE: 기준별칭.필드 = 상위컬럼, 콤마"),
       col("sort", "기본 정렬", 22, "Y", note="컬럼 ASC|DESC, 콤마. 없으면 -"),
       col("asis_location", "As-Is 근거", 24, "Y", dash=False, note="출력 내부테이블/SELECT 위치"),
       col("tobe_entity", "To-Be CDS", 22, "Y", dash=False, pattern=r"^Z[A-Z0-9_]+$"),
       col("desc", "설명", 24)], id_key="table_id")

sheet("3-1_행조건", "3-1. 행 고정 조건 (RC)",
      "선택필드와 무관하게 항상 적용되는 조건 (예: 삭제 플래그 제외). 같은 테이블·같은 그룹은 AND, 그룹끼리는 OR",
      [col("table_id", "테이블 ID", 8, "Y", dash=False),
       col("group", "그룹", 5, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("field", "필드", 18, "Y", dash=False, note="기준별칭.필드 또는 to-one _경로.필드"),
       col("operator", "연산자", 13, "Y", "OPERATOR", dash=False),
       col("value_type", "값 유형", 9, "Y", "COND_VALUE_TYPE", dash=False),
       col("value1", "값1", 14, "C"),
       col("value2", "값2", 10, "C", note="BT/NOT_BT 면 필수"),
       col("asis_location", "As-Is 근거", 22, "Y", dash=False),
       col("desc", "설명", 24)])

sheet("4_경로", "4. 경로 (PATH = association)",
      "기준 소스에서 다른 소스로 가는 길. 한 번만 정의하고 컬럼이 _경로.필드 로 참조. to-one 경로는 '여러 건 일치' 를 반드시 막아야 함",
      [col("path_id", "경로", 16, "Y", dash=False, pattern=r"^_[A-Z][A-Za-z0-9]*$", note="_로 시작, 예 _Customer"),
       col("from", "출발", 10, "Y", dash=False,
           note="기준 소스 별칭 / 앞에 정의한 to-one 경로 / 테이블 ID (그 테이블의 도출 컬럼으로 조건 → To-Be 2층 CDS)"),
       col("target_alias", "대상", 9, "Y", dash=False, note="소스 별칭 또는 테이블 ID (다른 테이블의 결과 행)"),
       col("cardinality", "카디널리티", 9, "Y", "CARDINALITY", dash=False),
       col("multi_match", "여러 건 일치 방지", 15, "C", "MULTI_MATCH", note="to-one 이면 필수"),
       col("pick_order", "선택 기준", 18, "C", note="PICK_BY: 대상별칭.필드 ASC|DESC"),
       col("unique_reason", "유일 근거", 24, "C", note="UNIQUE_BY_RULE 이면 필수"),
       col("asis_method", "As-Is 구현", 16, "Y", "PATH_ASIS", dash=False),
       col("fae_empty", "FAE 빈 테이블", 16, "C", "FAE_EMPTY", note="FOR_ALL_ENTRIES 면 필수"),
       col("tobe_impl", "To-Be 구현", 15, "Y", "PATH_TOBE", dash=False),
       col("desc", "설명", 24)], id_key="path_id")

sheet("4-1_경로조건", "4-1. 경로 조건 (PC)",
      "경로의 ON 조건. 같은 경로의 행은 AND. 대상 필드 = 출발 쪽 필드/상수/시스템값",
      [col("path_id", "경로", 16, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("target_field", "대상 필드", 22, "Y", dash=False, note="대상별칭.필드 또는 대상테이블.컬럼"),
       col("operator", "연산자", 8, "Y", "JOIN_OPERATOR", dash=False),
       col("source_type", "값 유형", 9, "Y", "PATH_SOURCE_TYPE", dash=False),
       col("source_value", "값", 20, "Y", dash=False, note="FIELD: 출발 쪽 별칭.필드 또는 _경로.필드 / COLUMN: 출발 테이블 컬럼명"),
       col("desc", "설명", 24)])

sheet("5_컬럼", "5. 컬럼 (COL)",
      "화면 컬럼 하나 = 1행. 도출 유형을 고르면 그 유형의 ◇ 칸이 필수가 됨. 계산·분기·필터에 필요한 값도 숨김 컬럼(HIDDEN)으로 정의",
      [col("table_id", "테이블", 7, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("column", "컬럼", 13, "Y", dash=False, pattern=COLNAME_RE),
       col("label", "라벨", 11, "Y", dash=False),
       col("data_type", "타입", 7, "Y", "DATA_TYPE", dash=False),
       col("length", "길이", 7, "Y", dash=False, pattern=r"^\d+(,\d+)?$", note="DEC/CURR/QUAN 은 15,2 형식"),
       col("ref_column", "참조 통화/단위", 10, "C", note="CURR/QUAN 이면 같은 테이블의 CUKY/UNIT 컬럼"),
       col("key_flag", "키", 4, "Y", "YN", dash=False),
       col("derivation", "도출 유형", 12, "Y", "DERIVATION", dash=False),
       col("source", "원천", 20, "C",
           note="DIRECT: 기준별칭.필드 / LOOKUP·TEXT: _경로.필드 / AGGREGATE: _경로.필드 또는 _경로.* / CONSTANT: 리터럴"),
       col("no_match", "미일치 처리", 14, "C", "NO_MATCH", note="LOOKUP/TEXT 면 필수"),
       col("no_match_value", "미일치 값", 12, "C", note="미일치 처리 LITERAL 이면 리터럴"),
       col("code_column", "코드 컬럼", 10, "C", note="TEXT 면 필수: 이 텍스트의 코드 컬럼"),
       col("agg_function", "집계 함수", 10, "C", "AGG_FUNCTION", note="AGGREGATE 면 필수"),
       col("agg_empty_value", "0건 값", 8, "C", note="AGGREGATE 면 필수 (대상 행 없을 때)"),
       col("agg_uom", "집계 통화/단위", 18, "C", "AGG_UOM", note="AGGREGATE 면 필수"),
       col("expression", "산식", 22, "C", note="CALC: 같은 테이블 컬럼명·숫자·리터럴·+-*/() 만"),
       col("null_handling", "NULL/초기값 처리", 20, "C", note="CALC/CASE/CONVERSION 면 필수"),
       col("zero_div", "0 나누기 값", 10, "C", note="산식에 / 가 있으면 필수 (리터럴)"),
       col("rounding", "반올림", 14, "C", "ROUNDING", note="CALC/CONVERSION 면 필수"),
       col("conv_kind", "변환 종류", 9, "C", "CONV_KIND", note="CONVERSION 면 필수"),
       col("conv_source", "변환할 컬럼", 10, "C", note="CONVERSION: 변환할 컬럼"),
       col("conv_target", "변환 목표", 12, "C", note="CONVERSION: 리터럴('KRW') 또는 컬럼"),
       col("conv_rate_type", "환율 유형", 8, "C", note="CURRENCY 면 필수 (예 'M')"),
       col("conv_date", "환산 기준일", 12, "C", note="CURRENCY 면 필수: 컬럼 또는 $SY.DATUM"),
       col("crit_target", "색상 대상", 10, "C", note="CRITICALITY 면 필수: 색을 칠할 컬럼"),
       col("status_ok_value", "OK 값", 9, "C", note="COMPARE_STATUS 면 필수: 모든 비교 규칙 통과 시 값 (리터럴)"),
       col("placement", "표시", 12, "Y", "PLACEMENT", dash=False),
       col("position", "위치", 6, "C", pattern=r"^\d+$", note="SHOW/SHOW_AND_OP 면 필수"),
       col("op_section", "OP 섹션", 7, "C", note="SHOW_AND_OP/OP_ONLY 면 필수"),
       col("action", "클릭 동작", 8, "C", note="핫스팟/링크면 BR ID"),
       col("asis_origin", "As-Is 근거", 22, "Y", dash=False, note="ALV 필드·FORM 등 (추적용)"),
       col("tobe_element", "To-Be 요소", 18, "Y", dash=False, pattern=r"^[A-Za-z][A-Za-z0-9_]*$"),
       col("desc", "설명", 22)])

sheet("5-1_분기", "5-1. 분기 (CASE / CRITICALITY)",
      "CASE·CRITICALITY 컬럼의 WHEN. 조건은 같은 테이블 컬럼으로만. 같은 분기의 조건은 AND, 분기는 번호 순 평가, 마지막은 ELSE",
      [col("table_id", "테이블", 7, "Y", dash=False),
       col("column", "컬럼", 13, "Y", dash=False),
       col("branch", "분기", 5, "Y", dash=False),
       col("cond_seq", "조건순번", 6, "Y", dash=False),
       col("cond_column", "조건 컬럼", 13, "Y", dash=False, note="같은 테이블 컬럼, ELSE 분기는 ELSE"),
       col("operator", "연산자", 12, "Y", "OPERATOR", note="ELSE 는 -"),
       col("value_type", "값 유형", 9, "Y", "BRANCH_VALUE_TYPE", note="ELSE 는 -"),
       col("value1", "값1", 12, "C"),
       col("value2", "값2", 10, "C"),
       col("result", "결과", 14, "C", note="조건순번 1 행에 필수: 리터럴 또는 컬럼. CRITICALITY 는 0~3"),
       col("desc", "설명", 22)])

sheet("5-2_비교규칙", "5-2. 비교 규칙 (CMP)",
      "COMPARE_STATUS 컬럼의 규칙. 순번대로 평가해서 처음 실패한 규칙의 오류 코드가 상태값이 됨 (순번 = 우선순위)",
      [col("cmp_id", "규칙 ID", 7, "Y", dash=False, pattern=r"^CM\d{2}$"),
       col("table_id", "테이블", 7, "Y", dash=False),
       col("status_column", "상태 컬럼", 13, "Y", dash=False, note="COMPARE_STATUS 컬럼"),
       col("seq", "순번", 5, "Y", dash=False, pattern=r"^\d+$"),
       col("left_column", "왼쪽 컬럼", 15, "Y", dash=False),
       col("check", "통과 조건", 11, "Y", "CHECK_TYPE", dash=False),
       col("right_type", "오른쪽 유형", 10, "Y", "CMP_RIGHT_TYPE", dash=False),
       col("right_value", "오른쪽", 14, "C", note="COLUMN: 컬럼명 / CONST: 리터럴"),
       col("tolerance", "허용오차", 8, "C", note="TOL_ABS/TOL_PCT 면 필수 (숫자)"),
       col("error_code", "실패 시 코드", 20, "Y", dash=False, note="리터럴, 상태 컬럼 안에서 유일"),
       col("severity", "심각도", 9, "Y", "SEVERITY", dash=False),
       col("asis_origin", "근거", 20, "Y", dash=False, note="As-Is 체크 로직 또는 요구사항"),
       col("desc", "설명", 24)], id_key="cmp_id")

sheet("6_선택필드", "6. 선택필드 (SF)",
      "List Report 필터. 대상은 반드시 컬럼(숨김 가능). As-Is 선택화면 항목과 1:1 추적",
      [col("sf_id", "ID", 6, "Y", dash=False, pattern=r"^SF\d{2}$"),
       col("asis_param", "As-Is 항목", 10, "Y", note="S_xxx / P_xxx, 신규면 -"),
       col("asis_type", "As-Is 유형", 14, "Y", "ASIS_PARAM_TYPE", dash=False),
       col("table_id", "테이블", 7, "Y", dash=False),
       col("target_column", "대상 컬럼", 13, "Y", dash=False),
       col("input_kind", "입력 방식", 14, "Y", "INPUT_KIND", dash=False),
       col("mandatory", "필수", 5, "Y", "YN", dash=False),
       col("default", "To-Be 기본값", 18, "Y", note="리터럴, $SY.DATUM - 30 같은 식, 없으면 -"),
       col("empty_meaning", "빈 값 의미", 14, "C", "EMPTY_MEANING", note="필수 N 이면 필수"),
       col("value_mapping", "As-Is 값 → 필터", 28, "C", note="CHECKBOX/RADIOBUTTON 이면 필수. 예) 'X' → EQ 'OPEN'; ' ' → 조건 없음"),
       col("value_help", "값 도움말", 22, "Y", note="CDS VH 이름, 없으면 -"),
       col("check_rule", "입력 체크", 8, "Y", note="BR ID, 없으면 -"),
       col("tobe_impl", "To-Be 구현", 17, "Y", "SF_TOBE", dash=False),
       col("removal_reason", "제거 사유", 18, "C", note="REMOVED 면 필수"),
       col("desc", "설명", 24)], id_key="sf_id")

sheet("7_OP레이아웃", "7. Object Page 레이아웃 (OPL)",
      "Object Page 섹션. 필드 그룹의 내용은 5_컬럼의 OP 섹션으로, 하위 테이블은 3_테이블 ID 로",
      [col("section_id", "섹션 ID", 7, "Y", dash=False, pattern=r"^S\d{2}$"),
       col("table_id", "테이블", 7, "Y", dash=False, note="이 Object Page 의 테이블 (보통 LR_MAIN)"),
       col("seq", "순번", 5, "Y", dash=False),
       col("section_type", "유형", 18, "Y", "SECTION_TYPE", dash=False),
       col("label", "제목", 16, "Y", dash=False),
       col("subtable", "하위 테이블", 9, "C", note="SUBTABLE 이면 3_테이블 ID"),
       col("desc", "설명", 24)], id_key="section_id")

sheet("8_업무규칙", "8. 업무 규칙 (BR)",
      "입력 체크·권한·버튼·핫스팟·검증 등 이벤트 로직과 To-Be 구현 위치. 조건은 T01.컬럼 / $P / $SY 로",
      [col("br_id", "규칙 ID", 7, "Y", dash=False, pattern=r"^BR\d{2}$"),
       col("rule_type", "유형", 14, "Y", "BR_TYPE", dash=False),
       col("asis_location", "As-Is 위치", 24, "Y", dash=False),
       col("target", "대상", 14, "Y", dash=False, note="T01 / T01.컬럼 / SF01"),
       col("trigger", "트리거", 16, "Y", "BR_TRIGGER", dash=False),
       col("trigger_columns", "트리거 컬럼", 14, "C", note="UPDATE 트리거면 필수 (T01.컬럼)"),
       col("condition", "조건", 28, "Y", dash=False, note="ALWAYS 또는 T01.컬럼 / $P.xxx / $SY.xxx 를 포함한 식"),
       col("outcome", "결과 동작", 26, "Y", dash=False),
       col("message_id", "메시지", 7, "C", note="INPUT_CHECK/VALIDATION/AUTHORIZATION 이면 필수"),
       col("tobe_impl", "To-Be 구현", 18, "Y", "BR_TOBE", dash=False),
       col("tobe_name", "To-Be 이름", 22, "Y", note="REMOVED 면 -"),
       col("desc", "설명", 24)], id_key="br_id")

sheet("9_DB변경", "9. DB 변경 (WR)",
      "INSERT/UPDATE/BAPI. 커밋 위치·잠금·롤백 필수 (RAP 핸들러에서는 COMMIT 금지 → save sequence)",
      [col("wr_id", "변경 ID", 7, "Y", dash=False, pattern=r"^WR\d{2}$"),
       col("target_alias", "대상 별칭", 9, "Y", dash=False),
       col("operation", "작업", 14, "Y", "WR_OPERATION", dash=False),
       col("row_source", "행 원천", 9, "Y", dash=False, note="테이블 ID 또는 UI_INPUT"),
       col("key_fields", "키 필드", 18, "Y", dash=False),
       col("asis_commit", "As-Is 커밋 위치", 20, "Y", dash=False),
       col("lock_object", "잠금 객체", 14, "Y", dash=False),
       col("error_rollback", "오류 시 롤백 범위", 20, "Y", dash=False),
       col("tobe_impl", "To-Be 구현", 18, "Y", "WR_TOBE", dash=False),
       col("tobe_target", "To-Be 대상", 20, "Y", dash=False),
       col("desc", "설명", 24)], id_key="wr_id")

sheet("9-1_쓰기필드", "9-1. 쓰기 필드 (WFM)", "DB 변경 대상 필드별 값의 원천",
      [col("wr_id", "변경 ID", 7, "Y", dash=False),
       col("target_field", "대상 필드", 14, "Y", dash=False),
       col("source_type", "원천 유형", 10, "Y", "WFM_SOURCE", dash=False),
       col("source", "원천", 20, "Y", dash=False, note="COLUMN: 행 원천 테이블의 컬럼명"),
       col("desc", "설명", 24)])

sheet("10_메시지", "10. 메시지 (MSG)", "텍스트의 &1~&4 개수 = 변수 개수",
      [col("msg_id", "ID", 6, "Y", dash=False, pattern=r"^M\d{2}$"),
       col("msg_class", "클래스", 10, "Y", dash=False),
       col("msg_no", "번호", 6, "Y", dash=False, pattern=r"^\d{3}$"),
       col("msg_type", "유형", 5, "Y", "MSG_TYPE", dash=False),
       col("text", "텍스트", 30, "Y", dash=False),
       col("var1", "&1", 12, "C"), col("var2", "&2", 10, "C"), col("var3", "&3", 10, "C"), col("var4", "&4", 10, "C"),
       col("tobe_handling", "To-Be 처리", 16, "Y", "MSG_TOBE", dash=False),
       col("desc", "설명", 24)], id_key="msg_id")

sheet("11_테스트케이스", "11. 테스트 케이스 (TC)",
      "필수 대상: 모든 테이블, DIRECT·CONSTANT·미일치 불가 LOOKUP 이 아닌 컬럼(CASE·CRITICALITY 는 분기 수, AGGREGATE 는 2건: 0건 포함), 비교 규칙(CMxx), 값 매핑 선택필드, 업무규칙, DB 변경",
      [col("tc_id", "TC ID", 6, "Y", dash=False, pattern=r"^TC\d{2}$"),
       col("targets", "대상", 30, "Y", dash=False, note="T01 / T01.컬럼 / CM01 / SF01 / BR01 / WR01, 콤마"),
       col("precondition", "전제 데이터", 30, "Y", dash=False),
       col("input", "입력값", 24, "Y", dash=False),
       col("expected", "기대 결과", 32, "Y", dash=False),
       col("test_method", "검증 방법", 18, "Y", "TEST_METHOD", dash=False)], id_key="tc_id")

sheet("12_이슈결정", "12. 이슈·결정 (ISS)", "OPEN 이 하나라도 있으면 FAIL",
      [col("iss_id", "ID", 7, "Y", dash=False, pattern=r"^ISS\d{2}$"),
       col("kind", "구분", 10, "Y", "ISS_KIND", dash=False),
       col("content", "내용", 36, "Y", dash=False),
       col("related", "관련 ID", 16),
       col("status", "상태", 8, "Y", "ISS_STATUS", dash=False),
       col("resolution", "결과", 36, "C", note="CLOSED 면 필수"),
       col("owner", "담당", 10, "Y", dash=False)], id_key="iss_id")

sheet("13_변경이력", "13. 변경이력", "설계서 버전 관리",
      [col("version", "버전", 8, "Y", dash=False), col("date", "변경일", 12, "Y", dash=False),
       col("author", "변경자", 10, "Y", dash=False), col("sheets", "변경 시트", 14, "Y", dash=False),
       col("content", "변경 내용", 40, "Y", dash=False)])

SYS_FIELDS = {"DATUM", "UZEIT", "UNAME", "LANGU", "MANDT", "TZONE"}

BANNED_WORDS = ["TBD", "TODO", "미정", "추후", "적절히", "알아서", "필요시", "필요 시", "상황에 따라",
                "확인필요", "확인 필요", "???", "등등"]

# 도출 유형별 필수 칸 (검사기·가이드 공용)
DERIVATION_REQUIRED = {
    "DIRECT": ["source"],
    "LOOKUP": ["source", "no_match"],
    "TEXT": ["source", "no_match", "code_column"],
    "AGGREGATE": ["source", "agg_function", "agg_empty_value", "agg_uom"],
    "CALC": ["expression", "null_handling", "rounding"],
    "CASE": ["null_handling"],
    "CONVERSION": ["conv_kind", "conv_source", "conv_target", "null_handling", "rounding"],
    "CRITICALITY": ["crit_target"],
    "CONSTANT": ["source"],
    "COMPARE_STATUS": ["status_ok_value"],
}

RULES = {
    "G01": "필수 칸(*) 비어 있음",
    "G02": "'-' 를 쓸 수 없는 칸에 '-'",
    "G03": "코드표에 없는 값",
    "G04": "형식 불일치",
    "G05": "모호한 표현 (TBD·미정·추후·적절히 등)",
    "G06": "ID/이름 중복",
    "G07": "참조 대상이 존재하지 않음",
    "G08": "조건부 필수 칸 비어 있음 (도출 유형·연산자 등에 따라 필수)",
    "OV01": "처리 유형과 구현 유형/DB 변경이 모순",
    "OV02": "조회 전용 구현 유형인데 Draft=Y 또는 BDEF 계열 To-Be",
    "OV03": "Object Page 사용 여부와 7_OP레이아웃 불일치",
    "SRC01": "릴리스 안 된 소스에 대체 객체 없음",
    "SRC02": "릴리스 안 된 소스의 필드를 쓰는데 2-1 필드매핑 없음",
    "SRC03": "쓰이지 않는 소스",
    "SRC04": "필드매핑 변환 유형과 To-Be 필드·쓰임이 안 맞음 (IMPLIED 는 행 조건에서만, 나머지는 필드명)",
    "TBL01": "LR_MAIN 이 정확히 1개가 아님 / 하위 테이블의 상위 연결 오류",
    "TBL02": "grain 이 기준 소스 필드가 아니거나 키=Y 컬럼과 다름",
    "TBL03": "정렬 컬럼이 테이블에 없음",
    "PATH01": "경로 출발이 기준 소스/앞 경로가 아님 (순서·순환·to-many 출발)",
    "PATH02": "경로에 출발 쪽과 대상을 잇는 FIELD 조건이 없음 (cross join)",
    "PATH03": "to-one 경로인데 대상 키 필드 조건 누락 → 여러 건 일치로 행 중복 (예: 텍스트 언어 조건)",
    "PATH04": "경로 조건의 대상/출발 필드가 맞지 않음",
    "PATH05": "쓰이지 않는 경로",
    "COL01": "원천이 도출 유형과 맞지 않음 (DIRECT=기준 소스, LOOKUP/TEXT=to-one 경로, AGGREGATE=to-many 경로)",
    "COL02": "to-many 경로를 집계 없이 사용 → 행 중복",
    "COL03": "CURR/QUAN 의 참조 통화/단위 컬럼이 없거나 타입이 틀림",
    "COL04": "산식에 컬럼·숫자·리터럴·연산자 외의 것 / 없는 컬럼",
    "COL05": "분기 오류 (분기 없음, ELSE 누락·위치, CRITICALITY 결과가 0~3 아님)",
    "COL06": "컬럼 간 순환 참조",
    "COL07": "표시 위치 오류 (위치 번호, OP 섹션)",
    "COL08": "TEXT 경로에 언어 조건($SY.LANGU) 없음",
    "COL09": "쓰이지 않는 숨김 컬럼",
    "CMP01": "비교 규칙 오류 (상태 컬럼이 COMPARE_STATUS 아님, 컬럼 없음, 오른쪽 값·허용오차 누락, 순번·코드 중복)",
    "CMP02": "COMPARE_STATUS 컬럼에 비교 규칙이 없음",
    "SF01": "선택필드 입력 방식이 As-Is 유형과 맞지 않음",
    "SF02": "빈 값 의미가 As-Is 와 다를 수 있음 (PARAMETERS 는 비면 초기값 비교)",
    "BR01": "REMOVED 인데 관련 CLOSED 결정(12_이슈결정) 없음",
    "BR02": "조건이 ALWAYS 도 아니고 참조도 없음 (말로만 쓴 조건)",
    "WR01": "DB 변경에 9-1 필드가 없거나 키 필드 누락",
    "MSG01": "메시지 변수 개수 불일치",
    "MSG02": "쓰이지 않는 메시지",
    "TC01": "테스트 케이스 없는 대상",
    "TC02": "분기 수/0건 케이스만큼 테스트 케이스가 없음",
    "ISS01": "OPEN 이슈 존재",
}
