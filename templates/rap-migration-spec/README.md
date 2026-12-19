# Classic ABAP → RAP (Fiori Elements List Report) 전환 설계서 템플릿 — 컬럼 중심

전환이든 고도화든 결과물은 FE List Report + Object Page 이다. 그래서 설계서는 **"최종 컬럼 + 각 컬럼을 도출하는 로직"** 으로 구성하고,
로직은 컨설턴트가 자유 서술하지 않고 **컬럼의 도출 유형이 정한 필수 요소**를 채운다.
검사기 `tools/spec-check/check_spec.py` 가 PASS 해야 개발 입력으로 받는다.

| 파일 | 내용 |
|---|---|
| `RAP_전환_설계서_템플릿.xlsx` | 작성 예시 포함 (파란 글씨: `ZSD_ORDER_LIST` 판매오더 아이템 ALV + 일정라인 팝업 → 조회 전용 CDS, List Report + Object Page). 검사 PASS |
| `RAP_전환_설계서_예시_GSCM_BOM체크.xlsx` | 작성 예시 2 (신규 개발): GSCM 반도체 BOM(PKG / MODULE / WLP) → SAP BOM 생성 결과 체크. 도출값으로 SAP BOM 찾기(2층), 비교 규칙, 역방향(SAP 에만 있는 부품). 인터페이스·공통코드 구조는 가정 (12_이슈결정). 검사 PASS |
| `RAP_전환_설계서_예시_BOM기준정보점검.xlsx` | 작성 예시 3 (전환, H5): Classic `ZPP_BOM_COMP_CHK` (MAST·STPO·MARA·MAKT) → 릴리스 CDS. 2-1 변환 `SEMANTIC`, BOM 헤더별 부품 점검 집계. 초안 v0.1(실수 10건, FAIL 13)은 `--example bom01`. 검사 PASS, Z5U 생성·테스트 완료 |
| `RAP_전환_설계서_양식_빈.xlsx` | 빈 양식 |

파일은 `tools/spec-check/build_template.py` 로 생성한다 (예시 2: `--example gscm` / `example_gscm_bom.py`, 예시 3: `--example bom` / `example_bom_master.py`).
PASS 한 설계서로 CDS·UI·테스트를 만드는 생성기는 `tools/spec-gen/` (README). **엑셀을 직접 고치지 말고 `schema.py` 수정 → 재생성.**

## 구조

```
화면 = 테이블 × 컬럼
 ├ 3 테이블(행 정의)  : 어떤 행이 나오나 — 기준 소스 1행 = 테이블 1행, grain, 고정 조건(3-1), 하위 테이블은 상위 연결
 ├ 4 경로             : 다른 소스로 가는 길 = CDS association. 한 번만 정의 (4-1 조건), to-one 은 '여러 건 일치' 방지 필수
 ├ 5 컬럼             : 값이 어떻게 나오나 — 도출 유형 → 필수 요소 (5-1 분기)
 ├ 6 선택필드          : 필터 = 컬럼에 거는 조건. As-Is 선택화면 항목과 1:1
 ├ 7 Object Page      : 섹션 (필드 그룹·하위 테이블)
 └ 8 업무규칙 / 9 DB변경 / 10 메시지 / 11 테스트 / 12 이슈 / 13 변경이력
```

To-Be 와 1:1 로 대응된다: 행 정의 → `select from` + `where`, 경로 → `association`, 컬럼 → 요소 + `@UI` 주석,
선택필드 → `@UI.selectionField`/`@Consumption.filter`, OP 섹션 → `@UI.facet`.

### As-Is 테이블 → To-Be 매핑 (2_소스객체 · 2-1_필드매핑)

로직은 As-Is 테이블로 쓰고(VBAP, MAST …), 릴리스 안 된 소스마다 To-Be 객체와 필드를 짝짓는다. 생성기(`tools/spec-gen/tobe_map.py`)가 이 매핑으로 바꿔서 CDS 를 만든다.

| 변환 | 뜻 | 생성기 |
|---|---|---|
| `NONE`, `TYPE_CAST` | 값 그대로 | To-Be 필드 사용 |
| `SEMANTIC` | 같은 의미, 값은 다를 수 있음 (규칙·이슈 근거 필수). 예 NAME1 → CustomerName | To-Be 필드 사용 |
| `IMPLIED` | To-Be 소스가 이미 보장 (To-Be 필드 `-`). 예 VBTYP = 'C' → I_SalesOrder 내부 조건 | 그 필드의 행 조건 생략. 행 조건 밖에서 쓰면 FAIL (SRC04) |
| `ALPHA`, `UNIT`, `CURRENCY_SHIFT`, `OTHER` | 값 변환 필요 | 생성 중단 → 계산 컬럼으로 설계서에 명시 |

### 체크·대사(비교) 프로그램

- **도출값으로 다시 찾아가기**: 경로 '출발'에 테이블 ID(T01) → 조건 유형 COLUMN 으로 도출 컬럼 사용 (예: PRODUCT·PLANT·용도·대체로 `I_MaterialBOMLink`).
  To-Be 는 1층 CDS(도출) 위 2층 CDS. 이 경로도 키 검사(PATH03)를 받으므로 "어느 용도·어느 대체 BOM 과 비교하나"가 빠지면 FAIL.
- **결과 행 집계**: 경로 '대상'에 테이블 ID → 그 테이블 결과 행(키=Y 컬럼)으로 감 (예: 불일치 아이템 수).
- **반대 방향(대상에만 있는 행)**: 대상 소스(SAP BOM 아이템)를 기준으로 한 하위 테이블을 하나 더 정의 → `SAP_ONLY`.
- **비교 규칙**: 5-2 시트 한 행 = 비교 하나. 상태 색상은 CRITICALITY 로.
- 테이블 간 컬럼 의존도 순환 검사(COL06)를 받는다 (T01 → T02 → T01).

## 도출 유형별 필수 요소 (5_컬럼)

| 도출 유형 | 원천 | 필수 요소 |
|---|---|---|
| DIRECT | `기준별칭.필드` | - |
| LOOKUP | `_경로.필드` (to-one) | 미일치 처리 (INITIAL / LITERAL+값 / NOT_POSSIBLE: FULL_KEY 경로만) |
| TEXT | `_텍스트경로.필드` | 미일치 처리, 코드 컬럼, 경로에 `$SY.LANGU` 조건 |
| AGGREGATE | `_경로.필드` / `_경로.*` (to-many) | 함수, 0건 값, 통화/단위 처리 |
| CALC | - | 산식(같은 테이블 컬럼명만), NULL 처리, 0 나누기 값, 반올림 |
| CASE / CRITICALITY | - | 5-1 분기 (조건은 컬럼으로, 마지막 ELSE), CRITICALITY 는 0~3 + 색상 대상 |
| CONVERSION | - | 변환 종류, 변환할 컬럼, 목표, 환율 유형·기준일(통화), NULL, 반올림 |
| CONSTANT | 리터럴 | - |
| COMPARE_STATUS | - | 정상값 + 5-2_비교규칙 (순번대로 평가, 처음 실패한 규칙의 오류코드). 규칙마다 비교방식·우변·허용오차·오류코드·심각도 |

공통 필수: 라벨, 타입·길이, CURR/QUAN 참조 컬럼, 키, 표시(SHOW/SHOW_AND_OP/OP_ONLY/HIDDEN)와 위치·섹션, **As-Is 근거**, To-Be 요소명.
계산·분기·필터에 필요한 값은 **숨김(HIDDEN) 컬럼**으로 만든다. 산식에 필드를 직접 쓰면 FAIL.

## 검사기가 막는 대표 실수

| 실수 | 규칙 |
|---|---|
| 텍스트 테이블 언어 조건 누락 등 to-one 경로의 키 조건 누락 (행 중복) | PATH03, COL08 |
| 1:N 경로를 집계 없이 컬럼에 사용 (행 중복) | COL02 |
| 다른 테이블 필드를 경로 없이 DIRECT 로 | COL01 |
| LOOKUP 미일치 시 값, FOR ALL ENTRIES 빈 테이블 처리, 0 나누기, 반올림 누락 | G08 |
| 금액 참조가 통화 컬럼이 아님 | COL03 |
| 키 컬럼 ≠ grain | TBL02 |
| PARAMETERS 를 범위로, 선택적 PARAMETERS 의 빈 값 의미 근거 없음 | SF01, SF02 |
| CASE ELSE 누락, CRITICALITY 값 오류 | COL05 |
| 분기 수/0건 케이스만큼 테스트 없음 | TC01, TC02 |
| TBD·미정·추후·적절히, OPEN 이슈 | G05, ISS01 |
| 도출값 경로의 키 조건 누락 (예: BOM 용도), 공통코드 키 누락 | PATH03 |
| 비교 규칙: 허용오차 누락, 없는 컬럼, 상태 컬럼이 COMPARE_STATUS 아님, 규칙별 테스트 없음 | G08, G07, CMP01, CMP02, TC01 |
| 테이블 간 순환 의존 | COL06 |

전체 규칙은 엑셀 `0_작성가이드` 또는 `tools/spec-check/schema.py` 의 `RULES`.

## 사용

```bash
python tools/spec-check/check_spec.py 설계서.xlsx --report 검사결과.md   # FAIL 이면 셀 위치를 보고 수정
python tools/spec-check/check_spec.py 설계서.xlsx --json 설계서.json     # PASS 후 개발 입력
```

## 검사기가 못 잡는 것

- 필드가 실제로 테이블·CDS 에 있는지 (오프라인 검사)
- 2_소스객체 키 필드가 실제 키인지 (경로 유일성 검사가 이 값을 믿음)
- As-Is 로직이 설계서에 빠짐없이 옮겨졌는지 → As-Is 소스와 대조 필요
- 기대 결과 값이 업무적으로 맞는지
