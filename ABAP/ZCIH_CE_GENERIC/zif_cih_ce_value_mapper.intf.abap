"! <p class="shorttext synchronized">Custom entity query: filter value mapping hook</p>
"! ZCL_CIH_CE_QUERY_HELPER 에 넘기면 $filter 를 필터 트리로 직접 SQL 로 만들면서 값마다 이 메서드를 호출한다.
"! DDIC 변환 루틴(ALPHA 등)은 요소를 해당 데이터 요소로 타이핑하면 RAP 가 먼저 처리하므로,
"! 여기서는 프레임워크가 모르는 변환(코드 매핑, 자릿수 맞춤, 소스 형식 차이 등)만 하면 된다.
INTERFACE zif_cih_ce_value_mapper PUBLIC.

  CONSTANTS:
    BEGIN OF co_operator,
      equals          TYPE string VALUE `EQ`,
      less_than       TYPE string VALUE `LT`,
      greater_than    TYPE string VALUE `GT`,
      "! cv_value 는 CP 패턴 문자열 (* 임의 문자열, + 한 글자, # 이스케이프)
      matches_pattern TYPE string VALUE `CP`,
    END OF co_operator.

  "! 필터 값 하나를 데이터 소스 형식으로 변환한다.
  "! @parameter iv_element  | 요소 이름 (대문자)
  "! @parameter iv_operator | co_operator 값 (ne / ge / le 는 NOT 과 조합되어 EQ / LT / GT 로 온다)
  "! @parameter cv_value    | CP 가 아니면 요소 타입으로 이미 변환된 값, CP 면 패턴 문자열
  METHODS map_filter_value
    IMPORTING iv_element  TYPE string
              iv_operator TYPE string
    CHANGING  cv_value    TYPE data
    RAISING   cx_rap_query_provider.

ENDINTERFACE.
