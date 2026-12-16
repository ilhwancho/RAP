# FE V4 테이블 필터 → FIELD/SIGN/OPT/LOW/HIGH 행 → RAP static action

> 상태: **구현·실측 완료 (2026-12-16, Z5U, UI5 1.148.12)**. 필터 해석 규칙·실측 근거는 `docs/fe/filterbar-to-range-action.md`
> (같은 목적의 JSON 문자열 버전 `processByFilter`). 이 문서는 **행 테이블을 액션 바디에 그대로** 보내는 버전.

## 흐름
1. FE 커스텀 액션 `tools/ui5-fe-filter-action/app/ext/SelectionAction.js` (`onSelectByFilter`, this = ExtensionAPI)
   - 테이블 row binding 의 `getFilters("Application")` + `("Control")` → 행 변환 (`toSelectionRows`, 규칙은 위 문서와 동일)
   - 같은 조건 + `IsActiveEntity eq true` 로 `$count` → `ExpectedCount`
   - `editFlow.invokeAction("<네임스페이스>.selectByFilter", { contexts: 테이블 row binding 의 header context, parameterValues: [ExpectedCount, _Selection], skipParameterDialog: true })`
     → 메시지 표시는 FE 표준 처리에 맡긴다 (아래 "메시지 처리")
   - draft 엔티티면 `$count` 에 `IsActiveEntity eq true` 추가, 아니면 그대로 (아래 "draft 없는 엔티티")
2. 백엔드 `selectByFilter` (행위 풀 `ZBP_R_CIH_SALESORDER`)
   - `key-%param-_Selection` 을 그대로 `ZCL_CIH_RANGE_TO_WHERE=>convert( it_selection = ... iv_entity = 'ZC_CIH_SALESORDER' )`
   - `SELECT ... FROM zc_cih_salesorder WHERE (lv_where)`, 건수 ≠ `ExpectedCount` 면 실패
   - 금액(`TotalAmount`)은 convert 전에 통화 소수점으로 내부값 변환 (`CurrencyCode I EQ` 1건 필요, 소수 넘치면 에러)
   - 결과 `ZD_CIH_SOFilterResult` (MatchedCount, 앞 20건 SalesOrderIDs) + **success 메시지** `필터 대상 N건 처리했습니다` (`reported`).
     실제 처리는 "▼ 실제 처리 자리" 주석 위치

요청 바디 (실측):
```json
{"ExpectedCount":2,"_Selection":[
  {"Field":"CustomerID","Sign":"I","Opt":"EQ","Low":"0010100001","High":""},
  {"Field":"CustomerID","Sign":"I","Opt":"EQ","Low":"ZCIHNOLIM","High":""},
  {"Field":"SalesOrderID","Sign":"I","Opt":"GT","Low":"0000000002","High":""}]}
```

## 메시지 처리: 백엔드 `reported` 를 FE 가 표시 ✅ (2026-12-16)
처음엔 `bindContext().execute()` 후 프론트가 `MessageBox` 로 결과·오류를 직접 띄웠다 → 백엔드 메시지를 무시하고 문구를 프론트에서 만드는 구조.
바꾼 뒤: 사용자에게 보여 줄 결과·오류는 **백엔드 `reported`** 로 만들고, 호출은 FE 공개 API `editFlow.invokeAction` (UI5 1.90+) 으로.
- static action: `contexts` 에 테이블 row binding 의 **header context** (FE 내부도 static action 에 같은 것을 쓴다, `EditFlow.invokeAction` 소스).
  `parameterValues` 에 컬렉션(`_Selection`) 값도 그대로 들어가고 `skipParameterDialog: true` 면 다이얼로그 없이 바로 호출된다 (실측).
- 프론트가 직접 띄우는 것은 **백엔드로 보내기 전에 막은 경우**만 (검색어, 변환 불가 조건, `$count` 요청 실패 등). invokeAction 의 reject 는 FE 가 이미 표시했으므로 다시 띄우지 않는다.

| 경우 | 응답 | 화면 (UI5 1.148.12 실측) |
|---|---|---|
| 성공 | 200, 헤더 `sap-messages: [{"message":"필터 대상 6건 처리했습니다","numericSeverity":1}]` | FE **토스트** "필터 대상 6건 처리했습니다" |
| 백엔드 오류 (KRW 5000.5) | 400 `금액이 KRW 소수 자릿수를 넘습니다` | FE 오류 **MessageBox** 에 백엔드 문구 그대로 (프론트 접두어 없음, 1개만) |
| 프론트 사전 검사 (검색어) | 요청 안 나감 | 프론트 MessageBox "실행 불가: 검색어($search) ..." |

## 초기 화면·Go 안 누른 상태 ✅ (2026-12-16, UI5 1.148.12)
처음 구현에서 실측한 문제 (`run_initial.js`):
| 상황 | 고치기 전 | 고친 뒤 |
|---|---|---|
| `initialLoad: Disabled` 에서 Go 전 클릭 | 테이블 binding 객체는 **있는데** 요청 전이라 `getDownloadUrl()` 이 `Result pending` 예외 → "실행 불가: Result pending" | "테이블이 아직 조회되지 않았습니다. 먼저 이동(Go)으로 조회하세요" |
| `initialLoad: Enabled` 초기 화면 (조건 없음) | `_Selection: []` 로 **전체 6건 처리** | 확인 창 "필터 조건이 없습니다. 전체 6건을 대상으로 실행할까요?" (취소 → 요청 안 나감, OK → 실행) |
| 필터바만 바꾸고 Go 안 누름 | 테이블은 이전 조건 그대로 → 필터바엔 `CustomerID=ZCIHNOLIM` 인데 **전체 6건 처리** | "필터 조건이 바뀌었습니다. 이동(Go)을 눌러 테이블에 적용한 뒤 실행하세요" |
| Go 누른 뒤 | — | `CustomerID I EQ ZCIHNOLIM` → 1건 |

- 필터바 현재 조건은 `ExtensionAPI.getFilters()` (공개 API, `{filters, search}`), 테이블 적용 조건은 row binding `getFilters("Application")`.
  둘 다 같은 `toSelectionRows` 로 행을 만들어 비교 (검색어도 비교). TODAY·LASTDAYS 도 양쪽이 같은 날짜로 풀려 일치 (회귀 E2E 5케이스 통과).
- 테이블 개인화 필터(`Control`)는 필터바에 없으므로 비교에서 뺀다 (전송 행에는 포함).

## draft 없는 엔티티 ✅ (2026-12-16)
- draft 없는 엔티티는 `IsActiveEntity` 가 없다 (키도 UUID 하나). 그런데 `$count` 에 `IsActiveEntity eq true` 를 붙이면
  **400** `Invalid token 'IsA...'` (실측) → `SelectionAction.js` 는 메타데이터 `ENTITY/IsActiveEntity` 가 있을 때만 붙인다 (`isDraftEntity`).
- 액션 네임스페이스도 서비스마다 다르므로 상수 대신 `/$EntityContainer` 이름에서 `.Container` 를 떼어 쓴다 (`serviceNamespace`).
- 테이블 binding 필터에는 draft OR 그룹이 아예 없다 (`$filter` 에 필드 조건만). 그 외 변환 규칙은 동일.
- 실측: 같은 BO 위에 `use draft` 없는 projection(`ZC_CIH_SalesOrderND`, BDEF `projection; strict ( 2 );` + `use action selectByFilter`)·
  서비스 `ZUI_CIH_SO_ND_O4` 를 임시로 만들어 E2E 4케이스(조건 없음 6 / EQ×2+NOTLE 2 / LASTDAYS+Contains+NE 2 / 금액 BT+KRW 3) 성공,
  같은 케이스를 draft 서비스로 다시 돌려도 동일. 임시 객체는 삭제, 소스는 `tools/ui5-fe-filter-action/nd-fixture/` (`deploy_nd.py ddls|bdef|srv|meta`).
  - draft BO 에 `use draft` 없는 projection 을 붙이는 것은 활성화 가능했다 (경고만).
- 백엔드는 draft 와 무관하게 projection 을 SELECT 하므로 그대로 동작 (draft BO 면 활성 데이터만, draft 없는 BO 면 전체).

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
