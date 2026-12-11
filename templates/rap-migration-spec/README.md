# Classic ABAP → RAP 전환 설계서 템플릿

컨설턴트가 말로 쓰는 로직("VBAK 와 VBAP 를 조인해서 거부 안 된 것만…")을 **행 단위의 구조화된 스펙**으로 강제하는 양식.
검사기 `tools/spec-check/check_spec.py` 가 PASS 해야 설계서를 개발 입력으로 받는다.

| 파일 | 내용 |
|---|---|
| `RAP_전환_설계서_템플릿.xlsx` | 작성 예시 포함 (파란 글씨: `ZSD_ORDER_LIST` 판매오더 아이템 ALV → 조회 전용 CDS + List Report). 검사 결과 PASS |
| `RAP_전환_설계서_양식_빈.xlsx` | 빈 양식 |

두 파일 모두 `tools/spec-check/build_template.py` 로 생성한다. 시트·컬럼·코드값은 `tools/spec-check/schema.py` 가 기준이므로 **엑셀을 직접 고치지 말고 schema.py 를 고친 뒤 재생성**한다.

## 핵심 아이디어

1. **참조는 기호로만**: 필드 `별칭.필드` (예: `H.VBELN`), 파라미터 `$P.S_ERDAT`, 시스템 `$SY.LANGU`, 규칙 `DR01`/`BR02`, 리터럴 `'X'`.
   테이블명.필드를 쓰거나 말로 쓰면 참조 검사에서 걸린다.
2. **출력 테이블 = 데이터 흐름 단계의 결과**: READ → JOIN → FILTER → AGGREGATE 를 한 행씩.
   `LOOP + READ TABLE`, `FOR ALL ENTRIES`, `SELECT SINGLE in LOOP` 도 모두 JOIN 한 단계이고, As-Is 방식은 별도 컬럼에 적는다.
   조인 조건(4-1), 필터 조건(4-2), 집계(4-3), CASE 분기(6-1)는 각각 조건 하나가 한 행이다.
3. **grain + 카디널리티**: 단계마다 "결과 1행이 무엇인지"를 적는다. 1:N 조인이면 오른쪽 키가 grain 에 추가돼야 하고, N:1 이면 grain 이 그대로여야 한다.
   그래서 텍스트 테이블의 언어 조건 누락 같은 행 중복 설계가 드러난다.
4. **조건부 필수**: 상황에 따라 반드시 써야 하는 항목. 예) LEFT OUTER 미일치 시 값, FOR ALL ENTRIES 빈 테이블 처리, 나눗셈의 0 처리, 소수 결과 반올림, CURR/QUAN 참조 필드, PARAMETERS 빈 값 처리, REMOVED 사유.
5. **미결은 숨기지 않기**: `TBD·미정·추후·적절히` 등을 쓰면 FAIL 이다. 정해지지 않은 내용은 `11_이슈결정` 에 OPEN 으로 올리고, OPEN 이 있으면 FAIL 이다.
6. **테스트 커버리지**: 파생규칙·업무규칙·DB변경·LEFT OUTER 조인·조건부 필터마다 테스트 케이스가 있어야 한다. CASE 는 분기 수만큼 필요하다.

## 시트

| 시트 | ID | 내용 |
|---|---|---|
| 0_작성가이드 | - | 작성 규칙, 검증 규칙 목록, 코드표 |
| 1_개요 | - | 프로그램 유형, 처리 유형, To-Be 구현 유형(조회 전용/managed/unmanaged…), 객체명, 데이터량 |
| 2_소스객체 | 별칭 | 테이블·뷰·FM·BAPI, Cloud 릴리스 여부, 대체 released API |
| 2-1_필드매핑 | - | 릴리스 안 된 소스 필드 → To-Be 필드 (쓰는 필드는 전부 필요) |
| 3_선택조건 | `$P.` | PARAMETERS/SELECT-OPTIONS 와 To-Be 필터·파라미터 |
| 4_데이터흐름 | DSxx | 단계별 입력, 조인 유형, 카디널리티, grain, As-Is/To-Be 구현 |
| 4-1_조인조건 | - | ON 조건 |
| 4-2_필터조건 | - | WHERE 조건 (그룹 OR / 그룹 내 AND), 적용 조건, 빈 파라미터 처리, WHERE/ON 위치 |
| 4-3_집계 | - | GROUP BY / SUM 등, 통화·단위 기준 |
| 5_출력, 5-1_출력필드 | Oxx | ALV 단위, 필드별 원천·타입·참조 통화/단위·키·To-Be 요소·lineItem 위치 |
| 6_파생규칙, 6-1_분기조건 | DRxx | 계산·변환·CASE, NULL/0 나누기/반올림 처리 |
| 7_업무규칙 | BRxx | 입력 체크·검증·권한·액션·핫스팟 → To-Be(validation, DCL, UI 주석…) |
| 8_DB변경, 8-1_쓰기필드 | WRxx | INSERT/UPDATE/BAPI, 커밋 위치·잠금·롤백 → save sequence |
| 9_메시지 | Mxx | 메시지, `&n` 개수와 변수 개수 일치 |
| 10_테스트케이스 | TCxx | 대상 ID, 전제 데이터, 입력, 기대 결과 |
| 11_이슈결정 | ISSxx | 질문·결정·위험 (OPEN 이면 FAIL) |
| 12_변경이력 | - | 버전 |

## 사용 흐름

```bash
# 1. 컨설턴트: 빈 양식 작성 → 검사 (FAIL 이면 메시지의 셀 위치를 고침)
python tools/spec-check/check_spec.py 설계서.xlsx --report 검사결과.md

# 2. PASS 후 개발 입력: 정규화된 JSON (Claude 가 이걸 읽고 CDS/BDEF/클래스 작성)
python tools/spec-check/check_spec.py 설계서.xlsx --json 설계서.json
```

검사 규칙 전체 목록은 엑셀 `0_작성가이드` 와 `tools/spec-check/schema.py` 의 `RULES` 에 있다.

## 검사기가 못 잡는 것 (리뷰어가 봐야 함)

- 테이블·CDS 에 실제로 그 필드가 있는지 (오프라인 검사. 2-1 매핑의 To-Be 필드명은 ADT 로 확인)
- 카디널리티 선언 자체가 맞는지 (예: 텍스트 테이블 언어 조건을 빼고 N:1 이라고 적은 경우)
- 기대 결과 값이 업무적으로 맞는지
