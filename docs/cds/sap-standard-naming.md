# SAP 표준 CDS 네이밍 규칙 (Z5U 실측)

- 조사일 2026-12-29, 시스템 Z5U. DDLS 전체 이름 121,863건을 ADT 저장소 검색으로 열거하고 `sourcetype` facet 으로 유형을 구분했다.
- SAP 객체 = 이름이 `Z`/`Y`/`/네임스페이스/` 로 시작하지 않는 것: view entity 43,250 · projection view 8,323 · custom entity 1,286.
- 의미는 소스 annotation 과 대조했다. custom entity 는 전수(1,286), view/projection 은 접두사별 최대 60건·접미사별 최대 30건 **무작위 표본**이다.
- 건수는 전수, "n/60" 형태는 표본 결과다. SAP 공식 문서가 아니라 실제 객체에서 역으로 뽑은 규칙이다.

## 기본 형태
`<접두사>_[국가/모듈_]<CamelCase 업무명><접미사>[_버전]`, 최대 30자 (30자를 넘지 않으려고 `Assgmt`, `Doc`, `Itm` 처럼 줄여 쓴다).
예: `I_MaintenanceItemTP_2` = 인터페이스 + 업무명 + TP(트랜잭션) + 버전 2

## 접두사

| 접두사 | view entity | projection | custom entity | 의미 | 근거(표본) |
|---|--:|--:|--:|---|---|
| `I_` | 18,907 | 1,430 | 35 | Interface. 재사용 뷰. projection 은 RAP BO 인터페이스 | view: BASIC 35·COMPOSITE 20 /60, projection: 60/60 이 `R_` 위에 정의 |
| `C_` | 7,134 | 3,876 | 974 | Consumption. 앱/UI/리포트용 | view: CONSUMPTION 60/60 |
| `R_` | 5,921 | 6 | 8 | RAP BO 본체 (SAP 내부용) | TRANSACTIONAL 49/60, SAP_INTERNAL_API 59/60 |
| `P_` | 5,893 | 13 | 5 | Private. 다른 뷰의 중간 계산용 | `@VDM.private: true` 58/60 |
| `A_` | 893 | 2,811 | 84 | 외부 공개 API (OData) | PUBLIC_REMOTE_API 59/60 |
| `E_` | 584 | 0 | 0 | Extension include. 필드 확장 지점 | viewType EXTENSION 60/60 |
| `F_` | 125 | 0 | 0 | 일부가 분석용 파생 함수 | DERIVATION_FUNCTION 22/60 — 일관되지 않음 |

- view entity 의 약 91% 가 `I_ C_ R_ P_ A_ E_` 중 하나다. 나머지는 모듈/컴포넌트명(`APS_`, `FINS_`, `BR_`, `SUIM_`, `DEMO_` …)을 앞에 쓰는 비 VDM 객체다.
- C1(Cloud 개발용) release 는 사실상 `I_` 다: view entity `I_` 2,864건, projection `I_` 1,130건. `R_ P_ A_ E_` 는 0건이다.
- 다른 유형의 접두사: `D_` abstract entity(액션 파라미터/결과), `X_` extend, `P_` table function.

## 접미사 (view entity + projection)

| 접미사 | view | projection | 의미 | 근거(표본) |
|---|--:|--:|---|---|
| `TP` | 5,164 | 3,442 | Transactional. RAP BO 노드. `R_…TP`(본체) → `I_…TP`(인터페이스) / `C_…TP`(앱) / `A_…TP`(API) | TRANSACTIONAL 23/30, 나머지는 CONSUMPTION projection |
| `Text` | 2,660 | 174 | 언어별 텍스트 | dataCategory TEXT 24/30 |
| `TextTP` | 288 | 187 | BO 의 텍스트 노드 | TEXT 24/30 |
| `VH` | 3,582 | 14 | 값 도움말 | VALUE_HELP 26/30 |
| `StdVH` | 238 | 0 | 표준(기본) 값 도움말. 거의 `I_` | VALUE_HELP 30/30 |
| `ValueHelp` | 183 | 0 | 값 도움말의 풀네임 표기 | VALUE_HELP 27/30 |
| `DP` | 1,623 | 0 | Data Provider (외부 데이터 제공). 거의 `C_` | EXTERNAL_DATA_PROVIDER 25/30 |
| `Draft` | 658 | 6 | 드래프트 테이블 뷰. `R_`/`E_` | BASIC 23·EXTENSION 6 /30 |
| `Basic` | 411 | 4 | 최하위 기본 뷰 | BASIC 28/30 |
| `DEX` | 274 | 2 | Data Extraction. 데이터 추출용 | 추출 annotation 23/30 |
| `Cube` | 266 | 0 | 분석 큐브 | CUBE 29/30 |
| `Query` / `Qry` | 36 / 14 | 99 / 56 | 분석 쿼리 | `provider contract analytical_query` 23/30, 23/30 |
| `HierNode` / `Hierarchy`·`Hier` | 64 / 90(`Hierarchy`) | 1 / 4 | 계층 노드 / 계층 디렉터리 | HierNode: HIERARCHY 12/30, Hier: DIMENSION 12/30 |
| `_2`, `_3` … | 1,247 | 1,220 | 후속 버전. 숫자는 맨 끝 (`TP_2`) | `_2` 의 60% 는 번호 없는 원본이 같이 존재 |
| `_F1234` / `_F1234A` | 85 | 104 | Fiori 앱 ID 로 보임(추정). `C_` | 이름 형태로만 판단 |

`VH` 는 `StdVH` 제외, `Text` 는 `TextTP` 제외. `Item`, `Status`, `Type` 등은 규칙이 아니라 업무명이다.
`_VE`, `_R`, `_M`, `_CDS` 는 데모/기술 컴포넌트 한정이라 일반 규칙이 아니다.

## Custom entity
- **custom entity 전용 접두사/접미사 규칙은 없다.** 구현 방식이 아니라 용도(VDM 계층)로 이름을 짓는다.
  UI 용이면 `C_` 974건(76%), 외부 API 면 `A_` 84건(7%), `I_` 35건. 나머지는 모듈명 접두사.
- "custom entity" 를 이름에 표시한 것은 소수다: 접두사 `CE_` 19건, 접미사 `_CE` 8건 (이 밖에 `SDOC_HLP_CE_…`, `FDT_REST_CE_…` 처럼 중간에 넣은 것도 있음).
- 일관된 접미사는 `VH` 하나다: 208건. value help 로 선언된 175건 중 168건(96%)이 `VH` 로 끝난다.
- `TP` 는 26건뿐이고, 그 외 빈번한 끝말 `Obj`(61), `Det`(43), `List`(35), `Log`, `Item` 은 개별 앱의 업무명이다.

## 우리 규칙에 적용
| 용도 | 이름 |
|---|---|
| BO 본체 / 앱 projection | `ZR_…TP` / `ZC_…TP` (이미 `TP` 없이 쓰는 기존 객체는 유지) |
| 재사용 뷰, 텍스트, 값 도움말 | `ZI_…`, `ZI_…Text`, `ZI_…StdVH` 또는 `ZI_…VH` |
| 외부 API projection | `ZA_…` |
| 분석 | `ZI_…Cube`, `ZC_…Query` |
| UI 용 custom entity / 값 도움말 | `ZC_…` / `ZC_…VH` (`ZCE_` 는 SAP 에서 소수파) |

## 재조사 방법
- `POST /sap/bc/adt/repository/informationsystem/virtualfolders/contents` 에 preselection `type=DDLS`, `sourcetype=VIEW_ENTITY|CUSTOM_ENTITY|…`, 빈 `facetorder` → 전체 목록. facet `api=USE_IN_CLOUD_DEVELOPMENT` 로 release 객체를 구분한다.
- `DDDDLSRC`·`TADIR` 등은 data preview 권한이 없어 SQL 집계는 불가하다.
