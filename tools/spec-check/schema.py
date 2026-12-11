"""Classic ABAP → RAP 전환 설계서: 시트·컬럼·코드값·검증 규칙 정의 (템플릿 생성기와 검사기가 공유).

시트 레이아웃 (1_개요 제외):
  1행 제목, 2행 설명, 4행 헤더(사람용), 5행 컬럼 키(기계용, 수정 금지), 6행부터 데이터.
컬럼 req: 'Y' 항상 필수, 'C' 조건부 필수(규칙에서 검사), 'N' 선택.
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
        ("REPORT_ALV", "선택화면 + ALV 출력 리포트"),
        ("REPORT_LIST", "WRITE 리스트 리포트"),
        ("DIALOG", "Dynpro 화면 프로그램 (모듈풀)"),
        ("BATCH", "백그라운드 잡 전용"),
        ("INTERFACE", "RFC/IDoc/파일 인터페이스"),
        ("FORM_OUTPUT", "양식 출력 (SmartForms/Adobe)"),
    ],
    "PROCESS_TYPE": [
        ("READ_ONLY", "조회만 (DB 변경 없음)"),
        ("CREATE_CHANGE", "생성·변경·삭제"),
        ("MIXED", "조회 후 일부 변경"),
    ],
    "BO_TYPE": [
        ("QUERY_ONLY_CDS", "BDEF 없는 조회 전용 CDS + 서비스"),
        ("CUSTOM_ENTITY", "Custom Entity + Query Provider (ABAP 로 조회)"),
        ("MANAGED", "managed BO"),
        ("MANAGED_UNMANAGED_SAVE", "managed + with unmanaged save"),
        ("MANAGED_ADDITIONAL_SAVE", "managed + with additional save"),
        ("UNMANAGED", "unmanaged BO (레거시 로직 재사용)"),
    ],
    "OBJECT_TYPE": [
        ("TABLE", "투명 테이블"), ("DB_VIEW", "DDIC 뷰"), ("CDS_VIEW", "CDS 뷰/엔티티"),
        ("FUNCTION", "함수 모듈"), ("BAPI", "BAPI"), ("CLASS", "클래스/메서드"), ("BADI", "BAdI/User-exit"),
    ],
    "USAGE": [("READ", "읽기"), ("WRITE", "쓰기"), ("READ_WRITE", "읽기·쓰기"), ("CALL", "호출")],
    "CLOUD_STATUS": [
        ("RELEASED", "ABAP Cloud 에서 사용 가능 (C1 release)"),
        ("NOT_RELEASED", "릴리스 안 됨 → 대체 필수"),
        ("DEPRECATED", "폐기 예정 → 대체 필수"),
        ("CUSTOM_Z", "자체 Z 객체 (Cloud 언어 버전)"),
    ],
    "TOBE_STATUS": [("RELEASED", "릴리스된 표준 객체"), ("CUSTOM_Z", "기존 Z 객체"), ("NEW_Z", "신규 개발할 Z 객체")],
    "CONVERSION": [
        ("NONE", "값 그대로"), ("ALPHA", "앞자리 0 채움/제거"), ("UNIT", "단위 ISO/내부 코드 변환"),
        ("CURRENCY_SHIFT", "통화 소수점 이동"), ("TYPE_CAST", "타입·길이 변경"), ("OTHER", "기타 (규칙 필수)"),
    ],
    "SEL_TYPE": [
        ("PARAMETER", "PARAMETERS 단일값"), ("SELECT_OPTIONS", "SELECT-OPTIONS 범위"),
        ("CHECKBOX", "AS CHECKBOX"), ("RADIOBUTTON", "RADIOBUTTON GROUP"),
    ],
    "SELOPT_RESTRICT": [
        ("FULL", "제한 없음"), ("NO_INTERVALS", "NO INTERVALS"), ("NO_EXTENSION", "NO-EXTENSION"),
        ("SINGLE_VALUE", "NO INTERVALS + NO-EXTENSION"),
    ],
    "SEL_TOBE": [
        ("FILTER_FIELD", "@UI.selectionField 필터"), ("MANDATORY_FILTER", "@Consumption.filter.mandatory"),
        ("CDS_PARAMETER", "CDS 파라미터"), ("ACTION_PARAMETER", "액션 파라미터 (abstract entity)"),
        ("UI_DEFAULT", "필터 기본값만"), ("REMOVED", "To-Be 에서 제거 (사유 필수)"),
    ],
    "STEP_TYPE": [
        ("READ", "소스 1개 읽기 (WHERE 는 4-2)"),
        ("JOIN", "왼쪽 결과셋 + 오른쪽 소스 결합 (조건은 4-1)"),
        ("FILTER", "앞 결과셋 행 제거 (조건은 4-2)"),
        ("AGGREGATE", "GROUP BY / 집계 (4-3)"),
        ("UNION", "두 결과셋 합치기"),
        ("DEDUP", "중복 제거 (기준 키 필수)"),
        ("FM_CALL", "함수/메서드 호출로 값 보강"),
    ],
    "JOIN_TYPE": [("INNER", "양쪽 일치만"), ("LEFT_OUTER", "왼쪽 행 유지, 미일치 시 오른쪽 NULL")],
    "CARDINALITY": [
        ("1:1", "왼쪽 1행 ↔ 오른쪽 최대 1행 (행 수 불변)"),
        ("N:1", "왼쪽 여러 행 → 오른쪽 1행 (행 수 불변)"),
        ("1:N", "왼쪽 1행 → 오른쪽 여러 행 (행 증가, grain 에 오른쪽 키 추가)"),
        ("N:M", "다대다 (행 폭증, 사유 필수)"),
    ],
    "ASIS_METHOD": [
        ("SELECT", "SELECT 단일 테이블"), ("SELECT_JOIN", "SELECT ... JOIN"),
        ("FOR_ALL_ENTRIES", "FOR ALL ENTRIES IN"), ("LOOP_READ_TABLE", "LOOP + READ TABLE"),
        ("SELECT_IN_LOOP", "LOOP 안 SELECT SINGLE"), ("FM_CALL", "함수 호출"),
        ("LOOP_DELETE", "LOOP/DELETE WHERE 로 필터"), ("COLLECT", "COLLECT 집계"),
        ("SORT_DELETE_ADJACENT", "SORT + DELETE ADJACENT DUPLICATES"),
    ],
    "FAE_EMPTY": [
        ("SKIP_SELECT", "드라이버 테이블이 비면 SELECT 안 함 (IS NOT INITIAL 체크 있음)"),
        ("SELECT_ALL_INTENDED", "빈 테이블이면 전건 조회가 의도된 동작"),
    ],
    "STEP_TOBE": [
        ("CDS_SELECT", "CDS select from"), ("CDS_JOIN", "CDS join"), ("CDS_ASSOCIATION", "CDS association 경로"),
        ("CDS_WHERE", "CDS where"), ("CDS_AGGREGATION", "CDS group by / 집계"), ("CDS_UNION", "CDS union"),
        ("QUERY_PROVIDER_ABAP", "Custom Entity 쿼리 클래스에서 ABAP"),
    ],
    "OPERATOR": [
        ("EQ", "="), ("NE", "<>"), ("GT", ">"), ("GE", ">="), ("LT", "<"), ("LE", "<="),
        ("BT", "BETWEEN 값1 AND 값2"), ("NOT_BT", "NOT BETWEEN"),
        ("IN_SELOPT", "IN select-options (값=$P.S_xxx)"), ("IN_LIST", "IN ('A','B') 값1에 콤마 목록"),
        ("CP", "패턴 일치 (*,+)"), ("NP", "패턴 불일치"),
        ("IS_INITIAL", "초기값"), ("IS_NOT_INITIAL", "초기값 아님"),
        ("IS_NULL", "NULL (outer join 미일치)"), ("IS_NOT_NULL", "NULL 아님"),
    ],
    "JOIN_OPERATOR": [("EQ", "="), ("NE", "<>"), ("GT", ">"), ("GE", ">="), ("LT", "<"), ("LE", "<=")],
    "VALUE_TYPE": [
        ("CONST", "리터럴 ('X', 100, '20260101')"), ("PARAM", "선택조건 $P.xxx"),
        ("SYSTEM", "$SY.DATUM / $SY.LANGU 등"), ("FIELD", "다른 필드 ALIAS.FIELD"), ("NONE", "값 없음 (IS_* 연산자)"),
    ],
    "JOIN_RIGHT_TYPE": [("FIELD", "필드"), ("CONST", "리터럴"), ("PARAM", "$P.xxx"), ("SYSTEM", "$SY.xxx")],
    "EMPTY_PARAM": [
        ("IGNORE_CONDITION", "값이 비면 조건 무시 (select-options 기본 동작)"),
        ("MATCH_INITIAL_ONLY", "값이 비면 초기값과 비교 (PARAMETERS 기본 동작!)"),
        ("ERROR", "필수 입력이므로 빈 값 없음"),
    ],
    "FILTER_POS": [("WHERE", "WHERE 절"), ("ON", "JOIN ON 절 (outer join 에서 행 유지)")],
    "AGG_TYPE": [
        ("GROUP_BY", "그룹 기준"), ("SUM", "합계"), ("COUNT", "건수"), ("COUNT_DISTINCT", "고유 건수"),
        ("MIN", "최소"), ("MAX", "최대"), ("AVG", "평균"),
    ],
    "VALUE_KIND": [("AMOUNT", "금액"), ("QUANTITY", "수량"), ("NUMBER", "기타 숫자"), ("CHAR", "문자"), ("DATE", "날짜")],
    "OUTPUT_TYPE": [
        ("ALV_GRID", "ALV 그리드"), ("ALV_HIERSEQ", "계층 ALV"), ("ALV_TREE", "ALV 트리"),
        ("LIST_WRITE", "WRITE 리스트"), ("FILE_DOWNLOAD", "파일 다운로드"), ("FORM", "양식"), ("IDOC_INTERFACE", "IDoc/인터페이스"),
    ],
    "OUT_TOBE": [
        ("LIST_REPORT", "FE List Report"), ("LIST_REPORT_OBJECT_PAGE", "List Report + Object Page"),
        ("ANALYTICAL_LIST", "Analytical List Page"), ("WORKLIST", "Worklist"),
        ("API_ONLY", "OData/API 만"), ("REMOVED", "제거 (사유 필수)"),
    ],
    "DATA_TYPE": [
        ("CHAR", "문자"), ("NUMC", "숫자문자"), ("DATS", "날짜"), ("TIMS", "시간"), ("DEC", "packed"),
        ("INT", "정수"), ("CURR", "금액 (참조 통화 필수)"), ("QUAN", "수량 (참조 단위 필수)"),
        ("CUKY", "통화키"), ("UNIT", "단위"), ("STRING", "문자열"), ("FLTP", "부동소수"),
    ],
    "SOURCE_TYPE": [
        ("DIRECT", "ALIAS.FIELD 그대로"), ("DERIVED", "6_파생규칙 DRxx"),
        ("AGGREGATED", "4-3 집계 결과 DSxx.결과필드"), ("CONSTANT", "리터럴"), ("PARAM", "$P.xxx"),
    ],
    "ALV_FEATURE": [
        ("NONE", "없음"), ("HOTSPOT", "핫스팟 (동작 필수)"), ("SUM", "합계 표시"),
        ("SUBTOTAL_KEY", "소계 기준"), ("ICON", "아이콘"), ("CHECKBOX", "체크박스"), ("EDITABLE", "편집 가능"),
    ],
    "RULE_TYPE": [
        ("CASE", "조건 분기 (6-1 필수)"), ("ARITHMETIC", "사칙연산"), ("CONCAT", "문자 결합"),
        ("SUBSTRING", "부분 문자열"), ("CONVERSION_EXIT", "변환 출구 (ALPHA 등)"), ("DATE_CALC", "날짜 계산"),
        ("CURRENCY_CONV", "환율 변환 (변환 파라미터 필수)"), ("UNIT_CONV", "단위 변환 (변환 파라미터 필수)"),
        ("TEXT_LOOKUP", "텍스트 조회"), ("FM_CALL", "함수 호출 결과"), ("CONSTANT_MAP", "코드 → 고정값 매핑"),
    ],
    "ROUNDING": [
        ("ROUND_HALF_UP", "반올림"), ("ROUND_HALF_EVEN", "은행가 반올림"), ("TRUNCATE", "버림"),
        ("CEILING", "올림"), ("NOT_APPLICABLE", "정수/문자 결과"),
    ],
    "DR_TOBE": [
        ("CDS_EXPRESSION", "CDS 식"), ("CDS_CASE", "CDS CASE"), ("VIRTUAL_ELEMENT", "가상 요소 (ABAP 클래스)"),
        ("DETERMINATION", "BDEF determination"), ("ABAP_QUERY_PROVIDER", "Custom Entity 쿼리 클래스"),
    ],
    "BR_TYPE": [
        ("INPUT_CHECK", "선택화면/입력 체크"), ("VALIDATION", "저장 전 검증"), ("DETERMINATION", "값 자동 세팅"),
        ("ACTION", "버튼 처리"), ("NAVIGATION", "핫스팟/더블클릭 이동"), ("FEATURE_CONTROL", "필드/버튼 활성 제어"),
        ("AUTHORIZATION", "권한 체크"), ("NUMBERING", "채번"), ("LOCK", "잠금"),
    ],
    "BR_TRIGGER": [
        ("SELECTION_SCREEN", "선택화면 이벤트"), ("ON_MODIFY_CREATE", "생성 시 즉시"),
        ("ON_MODIFY_UPDATE", "필드 변경 시 즉시 (트리거 필드 필수)"), ("ON_SAVE_CREATE", "저장 시 (생성)"),
        ("ON_SAVE_UPDATE", "저장 시 (변경, 트리거 필드 필수)"), ("ON_DELETE", "삭제 시"),
        ("USER_ACTION", "사용자 버튼/클릭"), ("ALWAYS", "항상 (조회 시)"),
    ],
    "BR_TOBE": [
        ("CDS_MANDATORY_FILTER", "필수 필터"), ("UI_ANNOTATION", "UI 주석 (semanticObject 등)"),
        ("BDEF_VALIDATION", "validation"), ("BDEF_DETERMINATION", "determination"), ("BDEF_ACTION", "action"),
        ("BDEF_FEATURE_CONTROL", "features"), ("BDEF_AUTHORIZATION", "authorization master"),
        ("DCL", "CDS 접근 제어 (DCL)"), ("BDEF_NUMBERING", "early/late numbering"), ("BDEF_LOCK", "lock master"),
        ("QUERY_PROVIDER_CHECK", "Custom Entity 쿼리에서 체크"), ("REMOVED", "제거 (ISS 결정 필수)"),
    ],
    "WR_OPERATION": [
        ("INSERT", "INSERT"), ("UPDATE", "UPDATE"), ("MODIFY", "MODIFY"), ("DELETE", "DELETE"),
        ("BAPI_CALL", "BAPI 호출"), ("FM_UPDATE_TASK", "IN UPDATE TASK 함수"),
    ],
    "WR_TOBE": [
        ("MANAGED_SAVE", "managed 프레임워크 저장"), ("UNMANAGED_SAVE", "save_modified 직접 구현"),
        ("ADDITIONAL_SAVE", "additional save"), ("EML_RELEASED_BO", "릴리스된 표준 BO 에 EML"),
        ("RELEASED_API_IN_SAVE", "save 단계에서 릴리스 API 호출"),
    ],
    "WFM_SOURCE": [
        ("FIELD", "ALIAS.FIELD"), ("PARAM", "$P.xxx"), ("DR", "DRxx"), ("CONST", "리터럴"),
        ("SYSTEM", "$SY.xxx"), ("UI_INPUT", "사용자 입력 필드"),
    ],
    "MSG_TYPE": [("E", "에러"), ("W", "경고"), ("I", "정보"), ("S", "성공"), ("A", "중단 (RAP 에 없음)")],
    "MSG_TOBE": [
        ("REPORTED_FAILED", "reported + failed"), ("REPORTED_ONLY", "reported 만 (경고/정보)"),
        ("APPLICATION_LOG", "Application Log (CL_BALI_*)"), ("NOT_USED", "To-Be 미사용 (사유 필수)"),
    ],
    "TEST_METHOD": [
        ("ABAP_UNIT_CDS_TEST_ENV", "ABAP Unit + CDS test double"), ("ABAP_UNIT_EML", "ABAP Unit + EML"),
        ("ODATA_CALL", "OData 호출 비교"), ("MANUAL_UI", "수동 UI 테스트"),
    ],
    "ISS_KIND": [("QUESTION", "확인 질문"), ("DECISION", "설계 결정"), ("RISK", "위험"), ("ASSUMPTION", "가정")],
    "ISS_STATUS": [("OPEN", "미결 → 설계서 FAIL"), ("CLOSED", "종결 (결과 필수)")],
}

# ---------------------------------------------------------------- 1_개요 (항목/값 형식)
OVERVIEW = [
    # key, label, req, codes, pattern, note
    ("program_id", "As-Is 프로그램", "Y", None, r"^[ZY][A-Z0-9_/]+$", "REPORT 이름"),
    ("tcode", "As-Is T-code", "N", None, None, "없으면 -"),
    ("program_type", "프로그램 유형", "Y", "PROGRAM_TYPE", None, ""),
    ("process_type", "처리 유형", "Y", "PROCESS_TYPE", None, "DB 변경이 있으면 READ_ONLY 금지"),
    ("summary", "업무 목적", "Y", None, None, "누가, 무엇을 위해, 무엇을 보는지/바꾸는지 1~3문장"),
    ("tobe_bo_type", "To-Be 구현 유형", "Y", "BO_TYPE", None, ""),
    ("draft", "Draft 사용", "Y", "YN", None, "조회 전용이면 N"),
    ("tobe_package", "To-Be 패키지", "Y", None, r"^Z[A-Z0-9_]+$", ""),
    ("tobe_main_cds", "To-Be 메인 CDS", "Y", None, r"^Z[A-Z0-9_]+$", "BO 면 ZR_, 조회 전용이면 ZC_"),
    ("tobe_service_def", "서비스 정의", "Y", None, r"^Z[A-Z0-9_]+$", "ZUI_..."),
    ("tobe_binding", "서비스 바인딩", "Y", None, r"^Z[A-Z0-9_]+$", "ZUI_..._O4"),
    ("data_volume", "예상 데이터량", "Y", None, None, "1회 결과 건수 + 주요 소스 건수 (성능 설계 근거)"),
    ("author", "작성자", "Y", None, None, ""),
    ("reviewer", "검토자", "Y", None, None, ""),
    ("version", "버전", "Y", None, None, "12_변경이력 최신 버전과 일치"),
]

# ---------------------------------------------------------------- 시트 정의
SHEETS = {}


def sheet(name, title, desc, cols, id_key=None):
    SHEETS[name] = dict(name=name, title=title, desc=desc, cols=cols, id_key=id_key)


ALIAS_RE = r"^[A-Z][A-Z0-9_]{0,9}$"

sheet("2_소스객체", "2. 소스 객체 (SRC)",
      "As-Is 가 읽거나 쓰거나 호출하는 모든 테이블·뷰·함수·클래스. 별칭은 설계서 전체에서 필드 참조(ALIAS.FIELD)에 사용",
      [col("alias", "별칭", 8, "Y", pattern=ALIAS_RE, dash=False, note="대문자 1~10자, 설계서 전체에서 유일. 필드는 항상 별칭.필드 로 참조"),
       col("object_name", "As-Is 객체명", 16, "Y", dash=False),
       col("object_type", "객체 유형", 11, "Y", "OBJECT_TYPE", dash=False),
       col("usage", "용도", 10, "Y", "USAGE", dash=False),
       col("cloud_status", "Cloud 릴리스", 14, "Y", "CLOUD_STATUS", dash=False,
           note="ADT 의 API State 탭 또는 released API 목록으로 확인"),
       col("tobe_object", "To-Be 대체 객체", 20, "C", note="NOT_RELEASED/DEPRECATED 이면 필수"),
       col("tobe_status", "대체 객체 상태", 12, "C", "TOBE_STATUS"),
       col("desc", "설명", 30)], id_key="alias")

sheet("2-1_필드매핑", "2-1. 소스 필드 매핑 (SFM)",
      "릴리스 안 된 소스의 필드는 설계서 어디에서 쓰든 여기서 To-Be 필드로 매핑해야 함",
      [col("alias", "별칭", 8, "Y", dash=False),
       col("asis_field", "As-Is 필드", 14, "Y", dash=False, pattern=r"^[A-Z][A-Z0-9_]*$"),
       col("asis_type", "데이터 엘리먼트", 16, "Y", dash=False),
       col("tobe_field", "To-Be 필드", 24, "Y", dash=False, note="대체 객체(2_소스객체)의 요소명"),
       col("conversion", "값 변환", 14, "Y", "CONVERSION", dash=False),
       col("conversion_rule", "변환 규칙", 30, "C", note="conversion 이 NONE 이 아니면 필수"),
       col("desc", "설명", 30)])

sheet("3_선택조건", "3. 선택조건 (SEL)",
      "선택화면 PARAMETERS / SELECT-OPTIONS. 식에서는 $P.이름 으로 참조",
      [col("no", "No", 5, "Y", dash=False),
       col("name", "이름", 12, "Y", dash=False, pattern=r"^[SPR]_[A-Z0-9_]+$", note="S_ / P_ / R_ 접두사"),
       col("sel_type", "유형", 15, "Y", "SEL_TYPE", dash=False),
       col("ref_field", "참조 필드/타입", 16, "Y", dash=False, note="ALIAS.FIELD 또는 데이터 엘리먼트"),
       col("label", "화면 라벨", 14, "Y", dash=False),
       col("mandatory", "필수", 6, "Y", "YN", dash=False),
       col("default", "기본값", 18, "Y", note="없으면 - . 식이면 $SY.DATUM - 30 처럼"),
       col("selopt_restrict", "범위 제한", 14, "C", "SELOPT_RESTRICT", note="SELECT_OPTIONS 이면 필수"),
       col("radio_group", "라디오 그룹", 10, "C", note="RADIOBUTTON 이면 필수"),
       col("check_rule", "입력 체크 규칙", 12, "Y", note="7_업무규칙 BR ID, 없으면 -"),
       col("tobe_impl", "To-Be 구현", 18, "Y", "SEL_TOBE", dash=False),
       col("tobe_element", "To-Be 요소", 18, "C", note="REMOVED 가 아니면 필수"),
       col("removal_reason", "제거 사유", 20, "C", note="REMOVED 이면 필수 (ISS ID 포함)"),
       col("desc", "설명", 24)], id_key="name")

sheet("4_데이터흐름", "4. 데이터 흐름 (DS)",
      "출력 테이블이 만들어지는 과정을 단계별로. 한 행 = 한 단계. 입력은 앞 단계 DS ID 또는 소스 별칭만 가능",
      [col("step_id", "단계 ID", 8, "Y", dash=False, pattern=r"^DS\d{2,}$"),
       col("step_type", "단계 유형", 11, "Y", "STEP_TYPE", dash=False),
       col("left_input", "입력(왼쪽)", 10, "Y", dash=False, note="READ: 소스 별칭 / 그 외: 앞 단계 DS ID"),
       col("right_input", "입력(오른쪽)", 10, "C", note="JOIN: 소스 별칭 또는 DS ID, UNION: DS ID"),
       col("join_type", "조인 유형", 12, "C", "JOIN_TYPE"),
       col("cardinality", "카디널리티", 9, "C", "CARDINALITY", note="왼쪽:오른쪽. 왼쪽 1행이 오른쪽 몇 행과 일치하는가"),
       col("grain", "결과 grain", 22, "Y", dash=False, note="이 단계 결과 1행을 유일하게 만드는 필드 (ALIAS.FIELD, 콤마)"),
       col("no_match_handling", "미일치 처리", 26, "C", note="LEFT_OUTER: 오른쪽 필드가 NULL 일 때 출력값"),
       col("asis_method", "As-Is 구현", 19, "Y", "ASIS_METHOD", dash=False),
       col("fae_empty_handling", "FAE 빈 테이블", 16, "C", "FAE_EMPTY", note="FOR_ALL_ENTRIES 이면 필수"),
       col("dedup_keys", "중복제거 키", 18, "C", note="DEDUP 이면 필수 (ALIAS.FIELD, 콤마)"),
       col("tobe_impl", "To-Be 구현", 16, "Y", "STEP_TOBE", dash=False),
       col("desc", "설명", 30, "Y", dash=False)], id_key="step_id")

sheet("4-1_조인조건", "4-1. 조인 조건 (JC)",
      "JOIN 단계의 ON 조건. 같은 단계 ID 의 행은 AND",
      [col("step_id", "단계 ID", 8, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("left_field", "필드", 16, "Y", dash=False, note="ALIAS.FIELD"),
       col("operator", "연산자", 8, "Y", "JOIN_OPERATOR", dash=False),
       col("right_type", "비교 대상 유형", 12, "Y", "JOIN_RIGHT_TYPE", dash=False),
       col("right_value", "비교 대상", 18, "Y", dash=False),
       col("desc", "설명", 30)])

sheet("4-2_필터조건", "4-2. 필터 조건 (FC)",
      "WHERE/필터 조건. 같은 단계·같은 그룹은 AND, 그룹끼리는 OR",
      [col("step_id", "단계 ID", 8, "Y", dash=False),
       col("group", "그룹", 6, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("field", "필드", 16, "Y", dash=False, note="ALIAS.FIELD"),
       col("operator", "연산자", 14, "Y", "OPERATOR", dash=False),
       col("value_type", "값 유형", 10, "Y", "VALUE_TYPE", dash=False),
       col("value1", "값1", 16, "C"),
       col("value2", "값2", 12, "C", note="BT/NOT_BT 이면 필수"),
       col("apply_when", "적용 조건", 20, "Y", dash=False, note="ALWAYS 또는 $P.P_FLAG = 'X' 같은 식"),
       col("empty_param_handling", "파라미터 빈값", 18, "C", "EMPTY_PARAM", note="값 유형 PARAM 이면 필수"),
       col("position", "위치", 8, "C", "FILTER_POS", note="JOIN 단계면 필수"),
       col("desc", "설명", 26)])

sheet("4-3_집계", "4-3. 집계 (AG)",
      "AGGREGATE 단계의 GROUP BY 와 집계 함수. 집계 결과는 DSxx.결과필드 로 참조",
      [col("step_id", "단계 ID", 8, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("agg_type", "구분", 14, "Y", "AGG_TYPE", dash=False),
       col("field", "필드", 16, "Y", dash=False, note="ALIAS.FIELD, COUNT 는 *"),
       col("value_kind", "값 종류", 10, "Y", "VALUE_KIND", dash=False),
       col("ref_field", "통화/단위 필드", 16, "C", note="AMOUNT/QUANTITY 의 SUM/AVG/MIN/MAX 면 필수, 같은 단계 GROUP_BY 에 있어야 함"),
       col("result_name", "결과 필드명", 16, "Y", dash=False, pattern=r"^[A-Z][A-Z0-9_]*$"),
       col("desc", "설명", 26)])

sheet("5_출력", "5. 출력 정의 (OUT)",
      "ALV/리스트/파일 출력 단위. 최종 단계 DS 를 지정",
      [col("output_id", "출력 ID", 8, "Y", dash=False, pattern=r"^O\d{2,}$"),
       col("output_type", "출력 유형", 12, "Y", "OUTPUT_TYPE", dash=False),
       col("final_step", "최종 단계", 9, "Y", dash=False),
       col("grain", "행 grain", 22, "Y", dash=False, note="최종 단계 grain 과 같아야 함"),
       col("sort", "기본 정렬", 24, "Y", note="ALIAS.FIELD ASC|DESC, 콤마. 없으면 -"),
       col("layout_variant", "레이아웃 변형", 8, "Y", "YN", dash=False),
       col("tobe_ui", "To-Be UI", 18, "Y", "OUT_TOBE", dash=False),
       col("tobe_cds", "To-Be CDS", 22, "C", pattern=r"^Z[A-Z0-9_]+$", note="REMOVED 가 아니면 필수"),
       col("desc", "설명", 30)], id_key="output_id")

sheet("5-1_출력필드", "5-1. 출력 필드 (OF)",
      "출력 컬럼 하나하나의 원천과 To-Be 요소. 원천은 반드시 구조화된 참조",
      [col("output_id", "출력 ID", 8, "Y", dash=False),
       col("seq", "순번", 5, "Y", dash=False),
       col("field_name", "필드명", 14, "Y", dash=False, pattern=r"^[A-Z][A-Z0-9_]*$"),
       col("label", "헤더 라벨", 12, "Y", dash=False),
       col("data_type", "타입", 7, "Y", "DATA_TYPE", dash=False),
       col("length", "길이", 7, "Y", dash=False, pattern=r"^\d+(,\d+)?$", note="DEC/CURR/QUAN 은 전체,소수 (15,2)"),
       col("source_type", "원천 유형", 11, "Y", "SOURCE_TYPE", dash=False),
       col("source", "원천", 16, "Y", dash=False, note="DIRECT: ALIAS.FIELD / DERIVED: DRxx / AGGREGATED: DSxx.결과 / PARAM: $P.xxx / CONSTANT: 리터럴"),
       col("ref_field", "참조 통화/단위", 10, "C", note="CURR/QUAN 이면 필수: 같은 출력의 CUKY/UNIT 필드명"),
       col("key_flag", "키", 5, "Y", "YN", dash=False),
       col("visible", "기본 표시", 6, "Y", "YN", dash=False),
       col("alv_feature", "ALV 기능", 12, "Y", "ALV_FEATURE", dash=False),
       col("feature_action", "기능 동작", 12, "C", note="HOTSPOT/EDITABLE 이면 BR ID"),
       col("tobe_element", "To-Be 요소", 20, "Y", dash=False, pattern=r"^[A-Za-z][A-Za-z0-9_]*$"),
       col("tobe_position", "lineItem 위치", 8, "C", pattern=r"^\d+$", note="표시 Y 면 필수"),
       col("tobe_filter", "필터", 5, "Y", "YN", dash=False),
       col("desc", "설명", 24)])

sheet("6_파생규칙", "6. 파생 규칙 (DR)",
      "계산·변환·분기로 만들어지는 값. 식에서 쓰는 모든 참조는 입력 필드에 나열",
      [col("dr_id", "규칙 ID", 7, "Y", dash=False, pattern=r"^DR\d{2,}$"),
       col("target_field", "결과 필드", 14, "Y", dash=False),
       col("rule_type", "규칙 유형", 14, "Y", "RULE_TYPE", dash=False),
       col("inputs", "입력", 22, "Y", dash=False, note="ALIAS.FIELD / $P.xxx / $SY.xxx / DRxx, 콤마"),
       col("expression", "산식", 30, "Y", dash=False, note="CASE 는 'CASE → 6-1' 로 쓰고 분기는 6-1 에"),
       col("result_type", "결과 타입", 11, "Y", dash=False, pattern=r"^[A-Z]+\(\d+(,\d+)?\)$", note="CHAR(10), CURR(15,2) 형식"),
       col("null_handling", "NULL/초기값 처리", 26, "Y", dash=False, note="입력이 NULL·초기값일 때 결과"),
       col("zero_div_handling", "0 나누기 처리", 18, "C", note="산식에 / 가 있으면 필수"),
       col("rounding", "반올림", 14, "C", "ROUNDING", note="ARITHMETIC 이면 필수"),
       col("conv_params", "변환 파라미터", 22, "C", note="CURRENCY_CONV/UNIT_CONV: 대상, 환율유형, 기준일"),
       col("tobe_impl", "To-Be 구현", 16, "Y", "DR_TOBE", dash=False),
       col("tobe_class", "To-Be 클래스", 18, "C", pattern=r"^Z[A-Z0-9_]+$", note="VIRTUAL_ELEMENT/ABAP_QUERY_PROVIDER 면 필수"),
       col("desc", "설명", 28)], id_key="dr_id")

sheet("6-1_분기조건", "6-1. 분기 조건 (DRC)",
      "CASE 규칙의 WHEN 분기. 같은 분기번호의 조건은 AND, 분기는 번호 순서대로 평가, 마지막은 ELSE",
      [col("dr_id", "규칙 ID", 7, "Y", dash=False),
       col("branch", "분기", 5, "Y", dash=False),
       col("cond_seq", "조건순번", 6, "Y", dash=False),
       col("field", "필드", 16, "Y", dash=False, note="ALIAS.FIELD 등, ELSE 분기는 ELSE"),
       col("operator", "연산자", 14, "Y", "OPERATOR", note="ELSE 분기는 -"),
       col("value_type", "값 유형", 10, "Y", "VALUE_TYPE"),
       col("value1", "값1", 14, "C"),
       col("value2", "값2", 10, "C"),
       col("result", "결과값", 18, "C", note="조건순번 1 행에 필수 (리터럴 또는 참조)"),
       col("desc", "설명", 24)])

sheet("7_업무규칙", "7. 업무 규칙 (BR)",
      "입력 체크·검증·권한·버튼·핫스팟 등 As-Is 이벤트 로직과 To-Be 구현 위치",
      [col("br_id", "규칙 ID", 7, "Y", dash=False, pattern=r"^BR\d{2,}$"),
       col("rule_type", "유형", 14, "Y", "BR_TYPE", dash=False),
       col("asis_location", "As-Is 위치", 24, "Y", dash=False, note="이벤트/FORM/MODULE 이름"),
       col("target", "대상", 14, "Y", dash=False, note="필드·파라미터·엔티티"),
       col("trigger", "트리거", 16, "Y", "BR_TRIGGER", dash=False),
       col("trigger_fields", "트리거 필드", 16, "C", note="ON_MODIFY_UPDATE/ON_SAVE_UPDATE 면 필수"),
       col("condition", "조건", 28, "Y", dash=False, note="ALWAYS 또는 참조를 포함한 식"),
       col("outcome", "결과 동작", 26, "Y", dash=False),
       col("message_id", "메시지", 7, "C", note="INPUT_CHECK/VALIDATION/AUTHORIZATION 이면 MSG ID"),
       col("dr_ref", "파생규칙", 7, "C", note="DETERMINATION 이면 DR ID"),
       col("tobe_impl", "To-Be 구현", 18, "Y", "BR_TOBE", dash=False),
       col("tobe_name", "To-Be 이름", 22, "Y", note="REMOVED 면 -"),
       col("desc", "설명", 26)], id_key="br_id")

sheet("8_DB변경", "8. DB 변경 (WR)",
      "INSERT/UPDATE/DELETE/BAPI. 커밋 위치와 잠금을 반드시 기술 (RAP 핸들러에서는 COMMIT 금지)",
      [col("wr_id", "변경 ID", 7, "Y", dash=False, pattern=r"^WR\d{2,}$"),
       col("target_alias", "대상 별칭", 9, "Y", dash=False),
       col("operation", "작업", 14, "Y", "WR_OPERATION", dash=False),
       col("row_source", "행 원천", 10, "Y", dash=False, note="DS ID 또는 UI_INPUT"),
       col("key_fields", "키 필드", 18, "Y", dash=False, note="대상 필드명, 콤마 (8-1 에 있어야 함)"),
       col("asis_commit", "As-Is 커밋 위치", 22, "Y", dash=False),
       col("lock_object", "잠금 객체", 14, "Y", dash=False, note="ENQUEUE 객체, 없으면 사유"),
       col("error_rollback", "오류 시 롤백 범위", 20, "Y", dash=False),
       col("tobe_impl", "To-Be 구현", 18, "Y", "WR_TOBE", dash=False),
       col("tobe_target", "To-Be 대상", 20, "Y", dash=False),
       col("desc", "설명", 24)], id_key="wr_id")

sheet("8-1_쓰기필드", "8-1. 쓰기 필드 매핑 (WFM)",
      "DB 변경 대상 필드별 값의 원천",
      [col("wr_id", "변경 ID", 7, "Y", dash=False),
       col("target_field", "대상 필드", 14, "Y", dash=False),
       col("source_type", "원천 유형", 10, "Y", "WFM_SOURCE", dash=False),
       col("source", "원천", 20, "Y", dash=False),
       col("desc", "설명", 26)])

sheet("9_메시지", "9. 메시지 (MSG)",
      "As-Is MESSAGE 문. 텍스트의 &1~&4 개수와 변수 개수가 같아야 함",
      [col("msg_id", "ID", 6, "Y", dash=False, pattern=r"^M\d{2,}$"),
       col("msg_class", "메시지 클래스", 12, "Y", dash=False),
       col("msg_no", "번호", 6, "Y", dash=False, pattern=r"^\d{3}$"),
       col("msg_type", "유형", 5, "Y", "MSG_TYPE", dash=False),
       col("text", "텍스트", 30, "Y", dash=False),
       col("var1", "&1", 12, "C"), col("var2", "&2", 10, "C"),
       col("var3", "&3", 10, "C"), col("var4", "&4", 10, "C"),
       col("tobe_handling", "To-Be 처리", 16, "Y", "MSG_TOBE", dash=False),
       col("desc", "설명", 24)], id_key="msg_id")

sheet("10_테스트케이스", "10. 테스트 케이스 (TC)",
      "규칙마다 최소 1건. CASE 규칙은 분기 수만큼. As-Is 결과와 To-Be 결과가 같아야 함",
      [col("tc_id", "TC ID", 6, "Y", dash=False, pattern=r"^TC\d{2,}$"),
       col("targets", "대상 ID", 16, "Y", dash=False, note="DS/DR/BR/WR ID, 콤마"),
       col("precondition", "전제 데이터", 30, "Y", dash=False),
       col("input", "입력값", 26, "Y", dash=False),
       col("expected", "기대 결과", 34, "Y", dash=False),
       col("test_method", "To-Be 검증 방법", 18, "Y", "TEST_METHOD", dash=False)], id_key="tc_id")

sheet("11_이슈결정", "11. 이슈·결정 (ISS)",
      "OPEN 이 하나라도 있으면 설계서 FAIL",
      [col("iss_id", "ID", 7, "Y", dash=False, pattern=r"^ISS\d{2,}$"),
       col("kind", "구분", 11, "Y", "ISS_KIND", dash=False),
       col("content", "내용", 36, "Y", dash=False),
       col("related", "관련 ID", 14),
       col("status", "상태", 8, "Y", "ISS_STATUS", dash=False),
       col("resolution", "결과", 36, "C", note="CLOSED 면 필수"),
       col("owner", "담당", 10, "Y", dash=False)], id_key="iss_id")

sheet("12_변경이력", "12. 변경이력", "설계서 버전 관리",
      [col("version", "버전", 8, "Y", dash=False), col("date", "변경일", 12, "Y", dash=False),
       col("author", "변경자", 10, "Y", dash=False), col("sheets", "변경 시트", 14, "Y", dash=False),
       col("content", "변경 내용", 40, "Y", dash=False)])

SYS_FIELDS = {"DATUM", "UZEIT", "UNAME", "LANGU", "MANDT", "TZONE"}

# 모호한 표현 금지 (작성가이드·변경이력 제외 전 시트)
BANNED_WORDS = ["TBD", "TODO", "미정", "추후", "적절히", "알아서", "필요시", "필요 시", "상황에 따라",
                "확인필요", "확인 필요", "???", "등등", "기타 등"]

# ---------------------------------------------------------------- 검증 규칙 카탈로그
RULES = {
    "G01": "필수 칸(*) 비어 있음",
    "G02": "'-' 를 쓸 수 없는 칸에 '-'",
    "G03": "코드표에 없는 값",
    "G04": "형식(정규식) 불일치",
    "G05": "모호한 표현 사용 (TBD·미정·추후·적절히 등)",
    "G06": "ID 중복",
    "G07": "참조한 ID/별칭/파라미터가 존재하지 않음",
    "G08": "조건부 필수 칸 비어 있음",
    "OV01": "READ_ONLY 인데 DB 변경(8_DB변경) 있음 / 변경 처리인데 조회 전용 구현 유형",
    "OV02": "조회 전용 구현 유형에서 Draft=Y 또는 BDEF 계열 To-Be 사용",
    "SRC01": "릴리스 안 된 소스에 대체 객체 없음",
    "SRC02": "릴리스 안 된 소스의 필드를 쓰는데 2-1 필드매핑 없음",
    "SRC03": "선언했지만 어디에서도 쓰지 않은 소스",
    "SEL01": "선택조건이 로직(필터·식·규칙)에서 한 번도 쓰이지 않음",
    "SEL02": "REMOVED 처리한 선택조건을 로직에서 사용",
    "DS01": "단계 입력이 앞 단계/소스가 아님 (순서·순환 오류)",
    "DS02": "JOIN 인데 조인 조건(4-1) 없음 / FILTER 인데 조건(4-2) 없음 / AGGREGATE 인데 4-3 없음",
    "DS03": "grain 이 카디널리티와 맞지 않음 (1:N 은 오른쪽 키 추가, N:1·1:1 은 불변)",
    "DS04": "N:M 조인 — 행 폭증 위험, 설명에 사유 필요",
    "DS05": "최종 단계가 아닌데 뒤에서 쓰이지 않는 단계 (고아 단계)",
    "DS06": "필드 별칭이 그 단계에서 사용 가능한 소스가 아님",
    "JC01": "조인 조건이 왼쪽·오른쪽 입력을 연결하지 않음",
    "FC01": "연산자와 값 유형 불일치 (IN_SELOPT↔SELECT_OPTIONS, IS_*↔NONE, BT↔값2 등)",
    "FC02": "LEFT_OUTER 오른쪽 필드를 WHERE 에서 필터 → INNER 와 같아짐 (경고)",
    "FC03": "PARAMETERS 빈 값 처리 누락/모순 (빈 PARAMETERS 는 초기값과 비교됨)",
    "AG01": "금액/수량 집계에 통화/단위 GROUP BY 누락",
    "OUT01": "출력 grain 이 최종 단계 grain 과 다름",
    "OUT02": "키 필드(키=Y)의 원천이 출력 grain 과 일치하지 않음",
    "OUT03": "CURR/QUAN 필드의 참조 통화/단위 필드가 없거나 타입이 틀림",
    "OUT04": "출력 필드 원천이 원천 유형과 맞지 않거나 최종 단계에서 사용할 수 없음",
    "DR01": "산식에 입력에 없는 참조 사용 / 입력 참조 오류",
    "DR02": "CASE 인데 분기(6-1) 없음 또는 ELSE 가 마지막 1개가 아님",
    "DR03": "파생 규칙 순환 참조",
    "DR04": "쓰이지 않는 파생 규칙",
    "BR01": "To-Be REMOVED 인데 관련 ISS 결정(CLOSED) 없음",
    "BR02": "조건이 ALWAYS 도 아니고 구조화된 참조(ALIAS.FIELD/$P/$SY/DR)도 없음 (말로만 쓴 조건)",
    "BR03": "조회 전용 구현 유형인데 BDEF 계열 To-Be 사용",
    "WR01": "DB 변경에 8-1 필드 매핑이 없거나 키 필드가 매핑에 없음",
    "MSG01": "메시지 텍스트의 &n 개수와 변수 개수 불일치",
    "MSG02": "정의했지만 쓰이지 않는 메시지",
    "TC01": "테스트 케이스가 없는 규칙/단계 (DR, BR, WR, LEFT_OUTER 조인, 조건부 필터 단계)",
    "TC02": "CASE 규칙의 테스트 케이스 수 < 분기 수",
    "ISS01": "OPEN 이슈 존재",
}
