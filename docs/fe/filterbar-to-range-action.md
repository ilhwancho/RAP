# FE V4 필터바 조건 → ABAP range → RAP 액션 파라미터

> 상태: **구현·실측 완료 (2026-12-16, Z5U, UI5 1.148.9)**. 예시 BO `ZCIH_SO_BO` 에 static action `processByFilter` 로 구현,
> 하네스 `tools/ui5-fe-filter-action/` 로 브라우저 E2E·단위 테스트, OData `$filter` 결과와 대조.

> 행 테이블(FIELD/SIGN/OPT/LOW/HIGH)을 액션 바디에 그대로 보내고 `ZCL_CIH_RANGE_TO_WHERE` 로 조회하는 버전: `docs/fe/filter-to-selection-rows.md` (`selectByFilter`).

## 목적
List Report 에서 "필터에 걸린 **전체** 목록"(페이징으로 화면에 다 안 올라온 행 포함)을 일괄 처리.
FE 는 페이징(`$skip/$top`)을 하므로 화면 컨텍스트로는 전체를 못 잡음 → 필터를 백엔드로 보내 다시 SELECT.

### 대안: 페이징 끄기? (미실측)
- FE V4 에 "전체 로드" 옵션 없음. 근사치 `tableSettings` 의 `"selectAll": true` + `"selectionLimit": N`.
- 한계: N 초과분 잘림, 브라우저 부하, 바운드 액션은 행마다 요청(`$batch`)이라 대량 시 타임아웃·lock.
- 수백~2,000건 즉시 처리면 selectAll, 그 이상이거나 "전체"가 보장돼야 하면 아래 방식.

## 구성
| 위치 | 객체 | 역할 |
|---|---|---|
| `ABAP/ZCIH_SO_BO/zd_cih_sofilterparam.ddls.asddls` | 추상 엔티티 `ZD_CIH_SOFilterParam` | 파라미터: `FilterJson : abap.string(0)`, `ExpectedCount : abap.int4` |
| `ABAP/ZCIH_SO_BO/zd_cih_sofilterresult.ddls.asddls` | 추상 엔티티 `ZD_CIH_SOFilterResult` | 결과: `MatchedCount`, `SalesOrderIDs`(확인용 최대 20건) |
| `zr_/zc_cih_salesorder.bdef.asbdef` | BDEF | `static action processByFilter parameter ZD_CIH_SOFilterParam result [1] ZD_CIH_SOFilterResult;` / `use action` |
| `zcl_cih_so_filter.clas.abap` | `ZCL_CIH_SO_FILTER` | JSON → 필드별 `RANGE OF`, 금액 내부값 변환, `ZC_` 뷰 SELECT (classrun 으로 수동 확인 가능) |
| `zbp_r_cih_salesorder.clas.locals_imp.abap` | `processByFilter` | parse → SELECT → **건수 비교** → 처리 자리(예시는 대상 확인만) |
| `tools/ui5-fe-filter-action/app/ext/FilterAction.js` | FE 커스텀 액션 | 테이블 binding 필터 → range JSON, 활성 `$count`, 액션 호출 |

파라미터는 **JSON 문자열 1개**(flat). deep table parameter 도 가능하지만(`... [deep [table]] parameter AbstractBDEF`, 키워드 문서
`ABENBDL_ACTION_INPUT_PARAM`) FE 표준 다이얼로그가 못 그리고, Job 으로 넘기거나 저장할 때도 문자열이 편하다.
JSON 파싱은 `XCO_CP_JSON=>data->from_string( )->write_to( REF #( ls ) )` — 소문자 키(`field`)도 대문자 컴포넌트에 그대로 매핑됨.

JSON 형식: `{"ranges":[{"field":"CustomerID","sign":"I","option":"EQ","low":"X","high":""}]}`
(`field` = OData 속성명, 값은 ABAP 내부 형식: 날짜 `YYYYMMDD`, CP 패턴은 `#` 이스케이프)

## 프론트: 조건 출처는 FilterBar 가 아니라 테이블 binding
`FilterBar.getFilterConditions()` 는 Go 안 누른 조건이 섞이고, TODAY 같은 날짜 연산자가 그대로이며, 탭/테이블 필터가 없다.
**테이블 row binding 의 `getFilters("Application")`** 이 실제로 요청에 나간 조건이다.
- ExtensionAPI 에서 테이블은 `byId("fe::table::SalesOrder::LineItem::Table")` (안정 API).
  `...::LineItem` 은 내부 MDC 테이블이라 "You attempted to access an internal control" 에러.

### 실측한 binding 필터 형태 (UI5 1.148)
```
AND[ AND[ 필드A 조건, 필드B 조건, ... ], OR[ IsActiveEntity eq false, SiblingEntity/IsActiveEntity eq null ] ]
필드 조건 = 포함 조건 여러 개 → OR 그룹 / 포함 1개 → 개별 Filter / 제외·부정 조건 → 각각 AND 로 붙는 개별 Filter
```
| FilterBar 연산자 | binding Filter | 비고 |
|---|---|---|
| EQ 여러 개 | `OR[EQ, EQ]` | |
| NE | `NE` (AND) | |
| NOTLE / NOTLT / NOTGE / NOTGT | `GT` / `GE` / `LT` / `LE` (AND) | **양성 연산자로 바뀌어 AND** — 그대로 I 행으로 넣으면 OR 이 돼 틀림 |
| NOTBT | `NB` (AND) | URL 은 `(lt or gt)` |
| Contains / StartsWith / NotContains | `Contains` / `StartsWith` / `NotContains` | caseSensitive 미지정(=구분) |
| Empty / NotEmpty | `EQ ''` / `NE ''` | |
| TODAY / LASTDAYS n | `BT 실제날짜` (`2026-12-16`) | **이미 풀려 있음** |
| 검색창 | 필터 아님, `$search` 파라미터 | `getDownloadUrl()` 로 확인 |
| 편집 상태 "전체" | 위 draft OR 그룹 | |

### 변환 규칙 (`FilterAction.js` `toRanges`)
1. AND 를 모두 펼쳐 conjunct 목록(개별 Filter / OR 그룹)으로 만든 뒤 필드별로 모은다.
2. draft 경로(`IsActiveEntity`, `SiblingEntity/…` 등) conjunct 는 **기본 "전체" 그룹일 때만** 제거, 다르면 에러 (백엔드는 활성 인스턴스만 처리).
3. 필드별 포함 그룹 = OR 그룹 1개, 없으면 첫 양성 개별 조건 → `I` 행.
4. 나머지 AND 조건은 "반드시 만족" → **여집합의 `E` 행**:
   부정(`NE`→`E EQ`, `NB`→`E BT`, `NotContains`→`E CP *x*`), 비교(`GT 5`→`E LE 5`, `EQ`→`E NE`, `BT`→`E NB`), 패턴(`Contains`→`E NP`).
5. 값: `Edm.Date` `-` 제거, 숫자·문자열 그대로, Boolean `X`/'', CP 패턴은 `# * +` 앞에 `#`.
6. **에러로 막는 것**: `$search`, 편집 상태 ≠ 전체, 대소문자 무시(`caseSensitive:false`), 여러 필드 OR, 필드별 OR 그룹 2개 이상,
   OR 그룹 안 부정 조건, 내비게이션 경로, `Any/All`, 커스텀 함수 필터, `null` 값, DateTimeOffset 등 미지원 타입.

### 건수 검증
프론트가 **같은 Filter 객체(draft 조건 제외) + `IsActiveEntity eq true`** 로 `$count` 를 따로 받아 `ExpectedCount` 로 보낸다.
백엔드 SELECT 건수와 다르면 처리하지 않는다. 테이블 헤더 `$count` 는 새 draft 까지 세므로 쓰지 않는다.

## 백엔드
- 화면과 같은 projection `ZC_CIH_SalesOrder` 를 SELECT (계산필드·DCL 동일). 필드별 고정 `RANGE OF` + `IN` (빈 range = 전체).
- 모르는 필드·SIGN·OPTION, 필드 길이 초과, 날짜 형식(`\d{8}`, `pcre`), 숫자 변환(`EXACT`) 오류 → 에러.
- **금액(`curr`) 은 통화 소수점만큼 내부값이 다르다**: KRW(소수 0) 화면 6000 = DB `60.00`.
  `I_Currency-Decimals` 로 `외부값 / 10^(2-소수)` 변환, 통화 조건이 `I EQ` 1개가 아니면 에러, 자릿수 넘치면(`EXACT`) 에러.
  변환 전에는 OData 3건 / 백엔드 0건 → 건수 검증이 잡았다.
  - RAP OData 도 통화 없는 금액 필터는 거부: `/IWBEP/CM_V4S_RUN/031 Filter contains unit/currency amount ... without matching unit/currency`.
- 대량이면 액션은 검증 + Application Job 예약만 (`ABAP/ZCIH_APJ_DEMO/`), 결과는 Application Log (`docs/application-log.md`).

### 주의
- `new_message_with_text` 메시지는 **50자에서 잘린다** (실측). 에러 문구는 짧게.
- `EXACT #( )` 안에는 `CONV` 를 못 쓴다 (활성화 오류) → 중간 변수.
- POSIX `regex =` 대신 `pcre =`.

## 실측 결과 (데이터 6건)
| 케이스 | 보낸 range | 결과 |
|---|---|---|
| 조건 없음 | `[]` | 6건 |
| CustomerID EQ 2개 + SalesOrderID NOTLE 4 | `I EQ`×2, `I GT 0000000004` | 2건 (5,6) |
| LASTDAYS 60 + Description Contains demo + Status NE A | `I BT 20261017-20261215`, `I CP *demo*`, `E EQ A` | 2건 |
| StartsWith credit + NotContains `*+#` + Contains 0 + NOTBT 2~4 | `I CP credit*`, `E CP *#*#+##*`, `I CP *0*`, `E BT` | 2건 |
| 검색어 credit | — | 에러 "검색어($search) 조건은 지원하지 않습니다" |
| 금액 BT + E GE + 통화 / CustomerID `E NP`·`E GT` / 날짜 `E EQ`·`E CP` (OData 직접 호출) | | OData `$count` 와 모두 일치 |
| 금액만(통화 없음) / KRW 5000.5 | | 에러 |

단위 테스트(`unit.js`): 금액 BT+`E GE`, 포함 OR + 양성 AND 2개(`E NP`, `E GT`) 변환 확인, 위 에러 목록 9가지 모두 에러.
ABAP Unit(`ZBP_R_CIH_SALESORDER`) 4건 통과.
