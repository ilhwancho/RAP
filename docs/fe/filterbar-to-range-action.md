# FE V4 필터바 조건 → ABAP range → RAP 액션 파라미터

> 상태: **설계 정리 (미실측)**. BDEF 문법은 Z5U 키워드 문서(릴리스 920, ABAP Cloud)로 확인했고,
> UI5 동작(연산자 이름·`selectAll`·`getFilters`)은 기억 기반 ⚠️ — 실제 UI5 버전으로 실측 필요.

## 목적
List Report 에서 "필터에 걸린 **전체** 목록"(페이징으로 화면에 다 안 올라온 건 포함)에 대해 일괄 처리.
FE 는 페이징(`$skip/$top`)을 하므로 화면 컨텍스트로는 전체를 못 잡음 → 필터를 백엔드로 보내 다시 SELECT.

## 대안: 페이징 끄기?
- FE V4 에 "전체 로드" 옵션 없음 (GridTable 스크롤 로드, ResponsiveTable growing).
- 근사치: `tableSettings` 의 `"selectAll": true` + `"selectionLimit": N` → 전체 선택 시 N 건까지 로드 후 바운드 액션.
- 한계: N 초과분 잘림(전체 보장 X), 브라우저 부하, 바운드 액션은 컨텍스트별 요청(`$batch`)이라 대량 시 타임아웃·lock.
- 판단: 수백~2,000건 즉시 처리 → selectAll. 그 이상 / 전체 보장 필요 → 아래 방식.

## 백엔드 (RAP)
### 파라미터 형태
키워드 문서 `ABENBDL_ACTION_INPUT_PARAM`:
```
... parameter { ParameterEntity | $self }      " flat
... [deep [table]] parameter AbstractBDEF      " deep (abstract BDEF with hierarchy)
```
1. **deep table parameter**: root abstract entity + composition 으로 range 행(FieldName/Sign/Opt/Low/High).
   FE 표준 파라미터 다이얼로그는 deep 파라미터를 못 그림 → 커스텀 액션(JS)에서 호출.
2. **문자열 1개(JSON) + `XCO_CP_JSON` 파싱** (`/ui2/cl_json` 은 Cloud 불가). Job 으로 넘길 땐 이쪽이 편함 (권장).

### 처리 원칙
- 화면과 **같은 projection CDS(`ZC_...`)** 에서 SELECT → 계산필드·association 필터·DCL 동일 적용.
- 필드별 고정 range(`WHERE f1 IN @r1 AND f2 IN @r2`) 사용. 동적 WHERE 지양.
- 프론트가 보낸 `$count` 와 SELECT 건수 비교, 다르면 에러.
- 대량이면 액션은 검증 + Application Job 예약만 (`ABAP/ZCIH_APJ_DEMO/`), 결과는 Application Log (`docs/application-log.md`).

## 프론트 (FE V4 커스텀 액션)
### 조건 출처
- `FilterBar.getConditions()` 는 **부족**:
  - Go 안 누른 조건 ≠ 테이블 적용 조건
  - 없음: `$search`, `$editState`, 다중 뷰(탭) SelectionVariant, 테이블 개인화 필터, 커스텀 필터 필드(커스텀 함수가 Filter 생성), 파라미터 CDS 파라미터 등
- 권장: **테이블 row binding 의 실제 필터** ⚠️
  ```js
  const oBinding = oTable.getRowBinding();
  const aFilters = [...oBinding.getFilters("Application"), ...oBinding.getFilters("Control")];
  // $search 는 oBinding.getDownloadUrl() 등으로 확인
  ```
  날짜 연산자가 실제 날짜 BT 로 풀려 있을 가능성 높음(확인 필요). 연산자 집합도 작음
  (EQ, NE, BT, NB, LT, LE, GT, GE, Contains/StartsWith/EndsWith 및 Not*).

### MDC 조건(`getConditions`)을 직접 변환할 때 주의
| 분류 | 연산자 | 처리 |
|---|---|---|
| 기본 | EQ, NE, BT, NOTBT, LT, LE, GT, GE | I/E + 동일 option |
| 부정 비교 | NOTLT, NOTLE, NOTGT, NOTGE | E + LT/LE/GT/GE |
| 패턴 | Contains, StartsWith, EndsWith (+Not*) | I/E + CP, 값의 `* + #` 은 `#` 이스케이프 |
| 빈 값 | Empty / NotEmpty | I EQ '' / I NE '' (NULL 은 안 걸림) |
| 경계제외 | BTEX, NOTBTEX | range 로 직접 표현 불가 → 에러 |
| 날짜 | TODAY, LASTDAYS, THISWEEK, DATERANGE, SPECIFICMONTH … | 실제 날짜로 계산(타임존) |

값 변환: Edm.Date `2024-01-31`→`20240131`, DateTimeOffset→timestamp(UTC), Boolean→`'X'/''`,
값 도움말 EQ 의 `values[1]` 은 설명 텍스트일 수 있음(High 에 넣지 말 것), ALPHA 필드 내부형식 확인,
`tolower` 대소문자 무시 필터 vs DB LIKE 차이.

### 원칙
**모르는 연산자/구조는 무시하지 말고 에러.** 조건이 빠지면 처리 대상이 늘어난다.
에러 + `$count` 검증으로 "전부 커버는 못 해도 잘못된 대상 처리는 없게".

### 호출 스케치
```js
const oOp = oModel.bindContext("/SalesOrder/<namespace>.processByFilter(...)");
oOp.setParameter("FilterJson", JSON.stringify({ ranges: aRange, count: iCount })); // 이름은 $metadata 확인
await oOp.execute();
```

## TODO (실측)
- `tools/ui5-fe-delete-test/` 하네스 방식으로 `ZCIH_SO_BO` 앱에서 연산자별 `getConditions()` / binding 필터 형태 캡처.
- `selectAll` + `selectionLimit` 의 실제 로드 건수·액션 요청 형태.
