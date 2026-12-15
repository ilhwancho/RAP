# ZCIH_CE_GENERIC — 커스텀 엔티티 범용 쿼리 (OData 옵션을 표준처럼)

커스텀 엔티티 쿼리 클래스에서 `$filter`·`$search`·`$orderby`·`$top`/`$skip`·`$count`·`$select`·`$apply`(groupby/aggregate)를
**엔티티마다 코드를 쓰지 않고** RTTS + 동적 ABAP SQL 로 처리하는 헬퍼와 데모. 계약·주의점은 `docs/rap-internals/10-custom-entity-query.md`.

| 객체 | 설명 |
|---|---|
| `ZCL_CIH_CE_QUERY_HELPER` | 범용 처리기. `select_from_itab`(전체 데이터 내부 테이블) / `select_from_db`(같은 요소 이름의 DB 테이블·CDS) / `build_sql` |
| `ZIF_CIH_CE_VALUE_MAPPER` | 필터 값 변환 훅. 넘기면 `get_as_tree` 순회 방식으로 WHERE 생성, 값마다 `map_filter_value` 호출 |
| `ZCX_CIH_CE_QUERY` | `CX_RAP_QUERY_PROVIDER` 하위 예외 (동적 SQL 오류 등 래핑) |
| `ZCE_CIH_SalesOrderItab` | 데모 커스텀 엔티티 — 데이터를 내부 테이블로 만든 뒤 헬퍼 적용. 번호가 ALPHA 데이터 요소(`vbeln_va`/`kunnr`) → RAP 가 '1'→'0000000001' 자동 변환 |
| `ZCE_CIH_SalesOrderDb` | 데모 커스텀 엔티티 — `ZR_CIH_SalesOrder` 를 직접 동적 SELECT. 번호가 `abap.char(10)` → 쿼리 클래스의 매퍼가 0 채움 |
| `ZCL_CIH_CE_SOQUERY` | 두 엔티티의 쿼리 클래스 (`get_entity_id` 로 분기), `ZIF_CIH_CE_VALUE_MAPPER` 구현 예 |
| `ZUI_CIH_CE_SO` / `ZUI_CIH_CE_SO_O4` | 서비스 정의 / V4 UI 바인딩 (게시됨) |

사용법 (쿼리 클래스):
```abap
METHOD if_rap_query_provider~select.
  DATA lt_data TYPE STANDARD TABLE OF zce_my_entity WITH EMPTY KEY.
  " ... API 호출 등으로 전체 데이터 준비 ...
  zcl_cih_ce_query_helper=>select_from_itab( io_request = io_request io_response = io_response it_data = lt_data ).
ENDMETHOD.
```

실측: `python -I ABAP/ZCIH_CE_GENERIC/odata_test.py [SalesOrderItab|SalesOrderDb]` (2026-12-15, 두 방식 결과 동일).

값 변환이 필요하면: `select_from_db( ... io_mapper = me )` + `zif_cih_ce_value_mapper~map_filter_value` 구현 (위 쿼리 클래스 참고).
필터 비교: `python -I ABAP/ZCIH_CE_GENERIC/compare_filter_test.py` (managed / sql_string / 트리+매퍼).
