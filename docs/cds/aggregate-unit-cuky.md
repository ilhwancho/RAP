# CDS view entity: UNIT/CUKY 필드에 MAX/MIN

Z5U(릴리스 920) check run 으로 확인 (2026-12-14).

## 현상
```abap
max( quantity_unit ) as MaxUnit      // quantity_unit : abap.unit(3)
```
→ `E Function MAX: Type UNIT not supported by parameter 1 ( INT1 INT2 INT4 INT8 FLTP DEC CURR NUMC QUAN CHAR D )`
(MIN 도 동일). 키워드 문서(ABENCDS_AGGREGATE_FUNCTIONS_V2)는 "LCHR/LRAW/STRING/RAWSTRING/GEOM_EWKB 외 모두 가능"이라고
되어 있지만 실제 파서는 위 목록 타입만 허용한다 → 문서보다 실측 우선.

## 우회 (모두 문법 체크 통과)
```abap
max( substring( quantity_unit, 1, 3 ) )                              as MaxUnit   // 결과 CHAR
max( concat( quantity_unit, '' ) )                                   as MaxUnit   // 결과 CHAR
cast( max( substring( quantity_unit, 1, 3 ) ) as abap.unit(3) )      as MaxUnit   // UNIT 로 복원
```
- `max( cast( quantity_unit as abap.char(3) ) )` 는 `CAST: Source type UNIT is not supported` 에러
  (UNIT→CHAR cast 는 데이터 엘리먼트/CDS simple type 대상만 허용, 매트릭스 `d`).
- UNIT 이 수량 참조 필드라면 `@Semantics.quantity.unitOfMeasure` 대상이 UNIT 타입이어야 하므로 마지막 형태(cast 로 복원)를 쓴다.
- 단위별 합계가 목적이면 MAX 대신 단위 필드를 `group by` 에 넣는 게 정석.
