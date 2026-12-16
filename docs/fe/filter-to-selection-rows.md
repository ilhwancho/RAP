# FE V4 테이블 필터 → FIELD/SIGN/OPT/LOW/HIGH 행 → RAP static action

> 상태: **구현·실측 완료 (2026-12-16, Z5U, UI5 1.148.12)**. 필터 해석 규칙·실측 근거는 `docs/fe/filterbar-to-range-action.md`
> (같은 목적의 JSON 문자열 버전 `processByFilter`). 이 문서는 **행 테이블을 액션 바디에 그대로** 보내는 버전.

## 흐름
1. FE 커스텀 액션 `tools/ui5-fe-filter-action/app/ext/SelectionAction.js` (`onSelectByFilter`, this = ExtensionAPI)
   - 테이블 row binding 의 `getFilters("Application")` + `("Control")` → 행 변환 (`toSelectionRows`, 규칙은 위 문서와 동일)
   - 같은 조건 + `IsActiveEntity eq true` 로 `$count` → `ExpectedCount`
   - `bindContext("/SalesOrder/<NS>.selectByFilter(...)")` → `setParameter("ExpectedCount")`, `setParameter("_Selection", rows)` → `execute()`
2. 백엔드 `selectByFilter` (행위 풀 `ZBP_R_CIH_SALESORDER`)
   - `key-%param-_Selection` 을 그대로 `ZCL_CIH_RANGE_TO_WHERE=>convert( it_selection = ... iv_entity = 'ZC_CIH_SALESORDER' )`
   - `SELECT ... FROM zc_cih_salesorder WHERE (lv_where)`, 건수 ≠ `ExpectedCount` 면 실패
   - 금액(`TotalAmount`)은 convert 전에 통화 소수점으로 내부값 변환 (`CurrencyCode I EQ` 1건 필요, 소수 넘치면 에러)
   - 결과 `ZD_CIH_SOFilterResult` (MatchedCount, 앞 20건 SalesOrderIDs). 실제 처리는 "▼ 실제 처리 자리" 주석 위치

요청 바디 (실측):
```json
{"ExpectedCount":2,"_Selection":[
  {"Field":"CustomerID","Sign":"I","Opt":"EQ","Low":"0010100001","High":""},
  {"Field":"CustomerID","Sign":"I","Opt":"EQ","Low":"ZCIHNOLIM","High":""},
  {"Field":"SalesOrderID","Sign":"I","Opt":"GT","Low":"0000000002","High":""}]}
```

## 파라미터 정의: `deep table parameter` 는 OData 노출 불가 ✅
- 처음 `static action selectByFilter deep table parameter ZD_CIH_SOSelection` (행 abstract 엔티티 = 루트) 로 만들었더니 활성화는 되지만
  서비스 `$metadata` 가 **500**: `SADL_EXPOSURE/315 Action SELECTBYFILTER: Deep table parameters are not supported for OData exposure`.
  → **서비스 전체가 깨진다** (다른 엔티티·액션도 못 씀). projection BDEF 에서 `use action` 을 빼서 즉시 복구.
- 해결: **루트 1건 + composition 행** 의 `deep parameter`.
  ```
  define root abstract entity ZD_CIH_SOSelParam {           // abstract BDEF: with hierarchy, field ( suppress ) Dummy
    key Dummy : abap.raw(16);  ExpectedCount : abap.int4;
    _Selection : composition [0..*] of ZD_CIH_SOSelRow; }
  define abstract entity ZD_CIH_SOSelRow {                  // field ( suppress ) Dummy, ToRoot
    key Dummy : abap.raw(16); key ToRoot : abap.raw(16);
    Field : abap.char(30); Sign : abap.char(1); Opt : abap.char(2); Low : abap.char(255); High : abap.char(255);
    _Param : association to parent ZD_CIH_SOSelParam on _Param.Dummy = $projection.ToRoot; }
  static action selectByFilter deep parameter ZD_CIH_SOSelParam result [1] ZD_CIH_SOFilterResult;
  ```
  (패턴 출처: 데모 `DEMO_CDS_ABSTRACT_ROOT` / `DEMO_CDS_ABSTRACT_ITEMTABLE` 과 그 abstract BDEF)
- `$metadata`: 액션 파라미터 `ExpectedCount` (Edm.Int32), `_Selection` (`Collection(ZD_CIH_SOSelRow)`), `_it`.
  복합 타입 `ZD_CIH_SOSelRow` 는 Field/Sign/Opt/Low/High 만 (suppress 한 키는 안 나옴).

## 실측 ✅
OData 직접 호출 (`$filter` + `IsActiveEntity eq true` 의 `$count` 와 비교, 데이터 6건):
조건 없음 6, CustomerID EQ×2 + `E LE` 1, 날짜 BT + CP 3, 금액 GE 1000/7000·BT 6000~8999 + KRW 6/3/3 — 모두 일치.
에러: ExpectedCount 불일치(400 `건수 불일치(화면 999/백엔드 6)`), 통화 없는 금액, KRW `5000.5`, 없는 필드.

브라우저 E2E (`RUN=run_sel.js tools/ui5-fe-filter-action/go.sh '<cases>'`): 조건 없음 6건 / CustomerID EQ×2 + SalesOrderID NOTLE 2건 /
LASTDAYS 60 + Contains + NE 2건 / StartsWith + NotContains `*+#` + NOTBT 2건 / 금액 BT 5000~8000 + KRW 3건 — 모두 성공(=건수 일치),
검색어 → "검색어($search) 조건은 지원하지 않습니다".
