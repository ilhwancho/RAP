# FE V4 커스텀 열(manifest `columns`) Excel Export 값이 비는 이유 (2026-11-26 실측)

## ⚠️ UI5 1.139~1.140 (1.136.x 패치 포함) 버그: `exportSettings.property` 가 `Property::필드` 로 바뀌어 빈 셀 (2026-11-30 재현)
- 증상: Export 열 설정 `property` 가 `["Property::DateCheckCriticality"]` 처럼 FE 내부 속성 이름 → 행 데이터에 그런 키가 없어 빈 셀. 요청 `$select`·백엔드 값은 정상.
- 원인: `Columns.js getCustomExportSettings` 가 manifest `exportSettings.property` 를 `_getPropertyNames(...)` 로 **propertyInfo 이름으로 변환**.
  annotation 열(DataField)과 relativePath 가 맞으면 그 열 이름(=경로)이라 우연히 동작, 아니면 `Property::<경로>`.
  1.141.0 부터 `property: exportSettings?.property` (그대로) 로 수정. 1.120 은 manifest `exportSettings` 자체를 무시(template/wrap 만).
- 소스 확인: 1.136.0/1.136.12/1.139.0/1.140.0 = 변환, 1.141.0/1.142.0/1.148.12/1.154.0 = 그대로.
- 하네스 `expop_esprop.json` (OP `_Item`): `properties: [CurrencyCode]` + `exportSettings.property: [CurrencyCode]` (CurrencyCode = 숨긴 DataField, 속성도 UI.Hidden)
  → 1.136.9: `["Property::CurrencyCode"]`, xlsx 빈 셀 / 1.141.0·1.148.9: `["CurrencyCode"]`, `KRW`.
  같은 설정의 `ProductID`(LineItem 에 없음)는 1.136.9 에서도 `["ProductID"]` 로 정상 — 어떤 필드가 `Property::` 가 되는지는 annotation 열 매칭에 따라 다름.
- 해결: manifest 에서 `exportSettings.property` 를 빼고 `properties` 만 둔다 (그러면 export property = properties 의 경로). 또는 UI5 1.141 이상.
- 앱 UI5 버전 확인: 브라우저 콘솔 `sap.ui.version`.

## 결론
- `@UI.hidden`(속성) 이나 `@UI.lineItem` 숨김(DataField `UI.Hidden`) 은 **Export 열 설정을 막지 않는다.** 커스텀 열 Export 의 `property` 는 manifest `properties` 그대로 나온다.
- 값이 비는 원인은 **데이터 요청 `$select`**. Export 는 테이블 row binding 의 다운로드 URL(`getDownloadUrl()`)로 데이터를 받는데,
  **Object Page 테이블은 셀 템플릿에 바인딩된 필드만 `$select` 에 넣는다** (autoExpandSelect). manifest `properties` 만으로는 안 들어간다.
  - 숨긴 DataField 열은 렌더링되지 않으므로 그 필드를 `$select` 로 끌어오지 못한다. → "lineItem 을 숨겼더니 Excel 이 빈다" 는 이 경로.
- 해결: 커스텀 열 프래그먼트 안에서 그 필드를 바인딩한다 (보이지 않아도 됨).
  ```xml
  <HBox><Text text="..."/><Text text="{ProductID}" visible="false"/></HBox>
  <!-- 또는 -->
  <Text text="..."><customData><core:CustomData key="x" value="{CurrencyCode}"/></customData></Text>
  ```
  둘 다 `$select` 에 들어가고 값이 옴 (1.148 실측).

## 실제 xlsx 확인 (포매터 사용, 1.148.9, `run_export_dl.js`)
Export 버튼으로 받은 파일을 열어 확인. Export 는 **포매터를 쓰지 않고 원본 값**을 쓴다 (화면 `<TG11>` → 엑셀 `TG11`).

| 커스텀 열 | 화면 | xlsx |
|---|---|---|
| `properties: [ProductID]`, `{path:'ProductID', formatter}` | `<TG11>` | `TG11` |
| `properties: [CurrencyCode]` (DataField UI.Hidden) + 포매터 | `<KRW>` | `KRW` |
| `properties: [Quantity, QuantityUnit]` + parts 포매터 | `2.000 EA` | `2\nEA` (여러 속성은 줄바꿈 wrap) |
| `properties: [_SalesOrder/CustomerID]` (내비 경로) + 포매터 | `<ZCIHNOLIM>` | `ZCIHNOLIM` |
| 위 + `exportSettings: { property: "ProductId" }` (대소문자 틀림) | `<TG11>` | **빈 셀** |
| 위 + `exportSettings: { type: "Number" }` (문자열 필드) | `<TG11>` | **잘못된 숫자 셀** (`<v>TG11</v>`, 파일 복구 경고/빈 값) |

타입 정보가 붙은 필드를 숨긴 DataField 로 두고 커스텀 열(포매터 바인딩)로 표시한 경우 (`expop_typed.json`, 1.148.9) — 모두 값 나옴:
- `NetAmount`(ISOCurrency) `6000`, `UnitPrice`(LineItem 에 없음) `3000` — 통화 필드 `CurrencyCode` 가 `$select` 에 없어 숫자 서식 통화가 `EUR` 로 표시됨 (⚠️ 기본값 추정)
- `Quantity`(Unit) `2`, `LocalCreatedAt`(DateTimeOffset, 속성도 UI.Hidden) 문자열 `2026-11-09T13:55:15.980585Z`, `ProductID`(Common.Text → 내비 경로) `TG11`

→ `$select` 에 필드가 있는데도 엑셀이 비면: `exportSettings.property` 가 `properties` 를 덮어쓰므로 이름(대소문자·경로)이 정확한지,
`exportSettings.type` 이 실제 타입과 맞는지 확인. 화면은 포매터 덕에 정상으로 보여 차이를 알아채기 어렵다.

## 실측 (서비스 `ZUI_CIH_SALESORDER_O4`, 하네스 `tools/ui5-fe-delete-test/`)
로컬 주석으로 LineItem 을 `ItemNo` + `CurrencyCode`(DataField `UI.Hidden`) 로 바꾸고 커스텀 열 추가.

| 위치 | 커스텀 열 `properties` | 프래그먼트 바인딩 | `$select` 포함 | UI5 |
|---|---|---|---|---|
| OP `_Item` | `ItemUUID` (속성 `@UI.hidden`, 키) | 있음/없음 | O (키라서 항상) | 1.148.9, 1.154 |
| OP `_Item` | `CurrencyCode` (DataField UI.Hidden) | 있음 | O | 1.148.9, 1.154 |
| OP `_Item` | `CurrencyCode` (DataField UI.Hidden) | **없음** | **X** | 1.148.9 |
| OP `_Item` | `ProductID` (LineItem 에 없음) | **없음** | **X** | 1.148.9, 1.154 |
| OP `_Item` | `Quantity` | 있음 | O | 1.148.9 |
| OP `_Item` | `ProductID` + PresentationVariant `RequestAtLeast: [ProductID]` (LineItem 시각화) | 없음 | X | 1.148.9, 1.154 |
| OP `_Item` | 위 숨김 `Text` / `CustomData` 바인딩 | 있음(숨김) | O | 1.148.9 |
| LR | `SalesOrderUUID`·`CurrencyCode`(숨김)·`CustomerID`·`Description` | 일부 없음 | 모두 O | 1.120.51, 1.148.9, 1.154 |

- Export 열 설정(`_createExportColumnConfiguration`)은 모든 경우 `property=[<properties 값>]` 으로 정상.
- LR 은 바인딩 없는 `CustomerID` 도 `$select` 에 들어감. ⚠️ 이유 미확인 (LR 의 다른 경로 — 헤더 정보·필터 등 — 로 추정). OP 와 동작이 다르므로 LR 결과로 OP 를 판단하지 말 것.

## 소스 근거 (UI5 1.154)
- `sap/fe/core/converters/controls/Common/table/Columns.js`
  - `getColumnsFromManifest` → 커스텀 열 `_getPropertyNames(properties)` → 같은 relativePath 의 annotation 열 이름(숨김이어도) 또는 `_createRelatedColumns` 로 property 열 생성.
  - `getCustomExportSettings` → `property`/`template`. annotation 열·property 열의 `exportSettings` 생성(`createColumnExportSettings`)에 Hidden 조건 없음.
- `sap/ui/mdc/table/PropertyHelper.getColumnExportSettings` → `property: getSimpleProperties().map(p => p.path)`.
- `sap/ui/mdc/Table._onExport` → `dataSource: this.getRowBinding()` (데이터는 row binding 의 요청 파라미터, 즉 `$select` 를 따름).

## Excel 열 제목(label) 결정 (1.148.9, `expop_hdr.json`, `expop_keyclash.json`)
| manifest 커스텀 열 | 화면 헤더 | Excel 제목 |
|---|---|---|
| `header` 없음, `properties: [Quantity]` | (빈 헤더) | `Quantity` ← **properties 첫 속성의 라벨**(없으면 속성명) |
| `header: "{i18n>DateCheckLabel}"` | i18n 텍스트 | i18n 텍스트 |
| `header: "{i18n>NoSuchKey}"` (키 없음) | `NoSuchKey` | `NoSuchKey` |
| `header: "Date Check"` | `Date Check` | `Date Check` |
| 열 키가 숨긴 DataField 속성명과 같음 (`"CurrencyCode"`) | header | header, 값도 정상 (충돌 영향 없음) |

- Excel 제목이 화면 헤더와 다르면 그 Excel 열은 그 커스텀 열에서 온 게 아닐 가능성(다른 열/override)이나 header 미지정 + 속성 라벨 fallback.
- Export 데이터 요청은 `sap.ui.export` Web Worker 가 보냄 → 브라우저 Network 탭에서 응답 본문이 안 보일 수 있음. URL 을 복사해 같은 세션 새 탭에서 열면 응답 확인 가능.
