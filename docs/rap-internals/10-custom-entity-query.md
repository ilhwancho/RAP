# 10. 커스텀 엔티티 쿼리 (IF_RAP_QUERY_PROVIDER) — 요청 옵션 계약과 범용 구현

커스텀 엔티티(`define custom entity`)의 쿼리 클래스가 OData 쿼리 옵션(`$filter`/`$search`/`$orderby`/`$top`/`$skip`/
`$count`/`$select`/`$apply`)을 **어떻게 받고, 무엇을 반드시 처리해야 하는지**를 정리한다.
범용 구현(RTTS + 동적 ABAP SQL)과 실측 결과는 `ABAP/ZCIH_CE_GENERIC/` (2026-12-15).

## 1. 요청 옵션 → `IF_RAP_QUERY_REQUEST` 매핑

| OData | 메서드 | 형태 |
|---|---|---|
| `$filter` | `get_filter( )` → `get_as_sql_string( )` / `get_as_ranges( )` / `get_as_tree( )` | SQL 문자열은 **요소 이름 대문자**, 별칭 없는 ABAP SQL 조건식. 예: `( ( PARENT_ID = 'SO001' ) OR ( PARENT_ID = 'SO002' ) )` (✅ `CL_RAP_QUERY_FILTER` 테스트 `sql_valueset_only`) |
| `$search` | `get_search_expression( )` | 원문 문자열. 어떻게 쓸지는 구현 몫 |
| `$orderby` | `get_sort_elements( )` | `element_name` + `descending`, 대소문자 보장 안 됨 |
| `$top` / `$skip` | `get_paging( )` → `get_page_size( )` / `get_offset( )` | 제한 없음 = `if_rap_query_paging=>page_size_unlimited`(-1) |
| `$count` / 인라인 count | `is_total_numb_of_rec_requested( )` → `set_total_number_of_records( )` | 페이징 무시한 건수 |
| `$select` | `get_requested_elements( )` | 이름은 대문자로 검증됨 (`_check_is_upper_component_name`), 데이터 미요청 시 비어 있음 |
| `$apply` groupby/aggregate | `get_aggregation( )` → `get_grouped_elements( )` / `get_aggregated_elements( )` | 집계 결과 요소는 requested 에서 제거됨 (`_get_and_adjust_requested`) |
| 파라미터 | `get_parameters( )` | |

`get_as_sql_string` 은 내부에서 `CL_SADL_COND_TO_SQL` 로 렌더링하며, 값 리터럴 이스케이프는 프레임워크가 한다(ATC 에서 safe 로 선언, `CL_RAP_QUERY_FILTER_SAFE_SQL`).

## 2. 런타임이 강제하는 계약 ✅

`CL_RAP_QUERY_REQUEST->ensure_relevant_methods_called` (select 호출 후 실행). 위반하면 `CX_RAP_QUERY_NOT_FULLY_IMPLMTD`
→ `CX_SADL_NOT_IMPLEMENTED` 로 감싸 OData 오류(HTTP 코드도 이 래퍼가 결정).

| 조건 | 결과 |
|---|---|
| 데이터 요청 + 정렬 요청 있음 + `get_sort_elements` 미호출 | 오류 |
| 필터 있음 + `get_filter` 미호출 (value set 만 있으면 예외) | 오류 |
| 필터를 받았지만 `get_as_*` 로 꺼내지 않았는데 결과가 있음 | 계약 위반 로그 (`SADL_UNM_QRY_FILTER_IGNORED`) |
| 데이터 요청 + 페이징 있음 + `get_paging` 미호출 | 오류 |
| **반환 행 수 > page size** | `CX_RAP_QUERY_PAGE_SIZE_OVERRUN` 오류 → `$top` 을 무시하고 전부 돌려줄 수 없다 |
| 검색어 있음 + `get_search_expression` 미호출 | 오류 |
| 집계 있음 + `get_aggregation` 미호출 | 오류 |

`get_requested_elements` 는 강제되지 않는다 (요청 안 된 필드를 채워도 무시됨).

## 3. 범용 구현 (RTTS + 동적 SQL) — 실측 ✅

`ZCL_CIH_CE_QUERY_HELPER` (`select_from_itab` / `select_from_db`):

- 행 타입: 내부 테이블이면 `describe_by_data( itab )`, DB 방식이면 `describe_by_name( get_entity_id( ) )` (커스텀 엔티티 이름 = DDIC 구조 타입으로 RTTS 가능).
  결과 테이블은 `cl_abap_tabledescr=>get( )` + `CREATE DATA ... TYPE HANDLE`.
- 요청에 들어온 요소 이름은 RTTS 컴포넌트 목록에 있는지 확인한 뒤에만 SQL 에 넣는다.
- 한 문장으로 처리:
  ```abap
  SELECT (select) FROM (from) WHERE (where) GROUP BY (group_by) ORDER BY (order_by)
    INTO CORRESPONDING FIELDS OF TABLE @<lt_result> UP TO @max_rows ROWS OFFSET @offset.
  ```
  - 빈 동적 WHERE / GROUP BY 는 "조건 없음"으로 동작.
  - `UP TO 0 ROWS` = 제한 없음 → `$top=0` 은 별도 처리(SELECT 생략, 빈 테이블 set_data).
  - OFFSET 은 ORDER BY 필요 → 정렬 요청이 없으면 기본 정렬(그룹 요소 또는 문자/숫자 컴포넌트 전체)을 보충.
- **내부 테이블 소스**: 제네릭(`TYPE ANY TABLE`) 파라미터는 정적 FROM 불가, 동적 FROM 문자열 `@IT_DATA AS SRC` 로 지정 (키워드 문서 `ABAPSELECT_ITAB`, 별칭 필수).
  행 타입에 string/참조/하위 구조 불가 (SSTRING 은 가능).
- 건수: 같은 WHERE 로 `SELECT COUNT(*)`, 그룹이면 GROUP BY 결과 행 수.

### `$search` 와 LIKE 패턴 길이 ✅ (classrun 실측)
리터럴(또는 호스트 변수) LIKE 패턴이 **필드 길이 + 2** 를 넘으면 런타임 오류
`The specified comparison pattern %X% is too long. The maximum length is N characters.` (DB·내부 테이블 소스 모두).
- 예: CHAR(1) 필드에 `'%A%'`(3) 는 OK, `'%AB%'`(4) 는 오류. CUKY(5) 에 `'%KRWX%'`(6) OK.
- 대응: 검색어(와일드카드 제외)보다 짧은 필드는 어차피 일치 불가이므로 제외, 이스케이프로 패턴만 길어지면 `UPPER( CAST( f AS CHAR( n ) ) )` 로 넓힌다.

### OData 측 검증 (헬퍼 도달 전에 거부됨, 표준 동작)
- 통화 금액 필터는 통화도 필터해야 함: `Filter contains unit/currency amount 'TotalAmount' without matching unit/currency`.
- `aggregate(X)` 는 요소에 `@Aggregation.default` 필요 (`not flagged as custom aggregate`), 금액 집계는 통화 요소도 groupby 해야 함
  (`Context element CURRENCYCODE for element TOTALAMOUNT not in result`).
- `$filter=... in (...)` 는 이 Gateway 에서 `Invalid token` (or 로 풀어서 사용).
- `$search` 값에 `'` 가 있으면 `Invalid token ... as search value`.

## 4. 필터 값 변환 (ALPHA, 코드 매핑 등) ✅ 실측 2026-12-15

### 4-1. DDIC 변환 루틴은 RAP 가 먼저 처리한다
커스텀 엔티티 요소를 변환 루틴이 있는 데이터 요소로 타이핑하면 (예: `vbeln_va`, `kunnr` → `==ALPHA`)
- `$filter=SalesOrderID eq '1'` → 쿼리 클래스에는 `'0000000001'` 로 들어온다 (`get_as_sql_string`·트리 모두).
- 응답도 ALPHA OUT 되어 `"1"` 로 나간다.
- 반대로 `abap.char(10)` 이면 변환 없음 → `'1'` 로는 안 찾아진다 (managed `ZUI_CIH_SALESORDER_O4` 도 같음).
- 변환 루틴은 RTTS `cl_abap_elemdescr->edit_mask` 로 확인 가능 (`==ALPHA`, `MATNR`=`==MATN1`, `MEINS`=`==CUNIT`).
  Cloud 에서 `CONVERSION_EXIT_*` FM 은 쓸 수 없지만 `|{ v ALPHA = IN WIDTH = n }|` 는 가능.
- 통화 금액(`TotalAmount gt 7000`, KRW 소수 0자리)도 내부값(70.00)으로 바뀌어 들어온다 (트리 값·SQL 문자열 모두).

### 4-2. 프레임워크가 모르는 변환 → 필터 트리 + 값 매퍼
`get_as_sql_string` 은 값이 리터럴로 박힌 문자열이라 값만 바꾸기 어렵다. `get_as_tree( )` 를 직접 순회하면 값 노드마다 개입할 수 있다.
- 노드 종류(`IF_RAP_QUERY_FILTER_TREE_TYPES=>node_types`): identifier, value, is_null, equals, matches_pattern, less_than, greater_than, logical_not/and/or.
  `ne`/`ge`/`le` 는 `not` + `equals`/`less_than`/`greater_than` 로 온다. 비교 자식 순서는 보장 안 됨 (값 op 요소 → 뒤집기).
- 값 노드 `get_value( )` 는 요소와 같은 내장 타입의 참조 (길이 등은 다를 수 있음, "convertible but not compatible") → RTTS 요소 타입으로 `CREATE DATA` 후 대입.
- **값 바인딩**: 동적 WHERE 에서 `@lr->*` 는 되지만 `@lt[ 1 ]->*` 같은 테이블 식은 파서 오류.
  RTTC 로 `V1..Vn` 컴포넌트 구조를 만들고 `@<LS_PARAMS>-Vn` 으로 참조하면 개수 제한 없이 타입 그대로 바인딩된다 (DB·내부 테이블 소스 모두 확인).
- **패턴(CP)**: `contains`/`startswith`/`endswith` 는 CP 패턴(`*`,`+`,`#`)으로 온다. `CL_SADL_SQL_STATEMENT->map_pattern` 규칙으로 LIKE 변환.
  - `get_as_sql_string`(필터 렌더링 모드)은 `ELEM LIKE '...'` **대소문자 구분**, managed 쿼리는 **대소문자 무시** (실측: `contains(Description,'eml')` managed 3건 / sql_string 0건).
    트리 방식에서 `UPPER( ELEM ) LIKE UPPER(패턴)` 로 만들어 managed 와 맞췄다.
- 구현: `ZIF_CIH_CE_VALUE_MAPPER~map_filter_value( iv_element, iv_operator, CHANGING cv_value )` 를 헬퍼에 넘기면 트리 방식으로 전환
  (`ABAP/ZCIH_CE_GENERIC`, 비교 스크립트 `compare_filter_test.py`: managed / sql_string / 트리+매퍼 17개 필터 비교).
