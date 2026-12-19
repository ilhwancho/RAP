# spec-gen: 전환 설계서 → CDS · UI · 테스트 생성과 검증

입력은 `tools/spec-check/check_spec.py --json` 결과 (검사 PASS 인 것만). 모든 도구가 먼저 `tobe_map.load()` 로
설계서를 To-Be 기준으로 바꾼다 (As-Is 테이블 → 2_소스객체 의 To-Be 객체, 2-1 필드매핑의 To-Be 필드, 경로 연결 평탄화).

| 순서 | 파일 | 하는 일 |
|---|---|---|
| 0 | `tobe_map.py` | As-Is → To-Be 매핑 (`NONE`·`SEMANTIC`·`TYPE_CAST` = 필드 바꿔 사용, `IMPLIED` = 그 행 조건 생략, 그 밖 = 생성 중단). 경로에서 출발하는 경로 → 숨김 LOOKUP 컬럼 |
| 1 | `gen_cds.py` | 레벨 뷰(ZI_…T01L0…) + 집계 뷰(P..R/A) + 최종 뷰(ZC_ → ZI_ 이름). 식 컬럼은 입력을 항상 한 레벨 아래 뷰에서 읽음 → 뷰 하나만 double 로 테스트 가능 |
| 2 | `gen_ui.py` | 소비 뷰 ZC_ + DDLX (lineItem·fieldGroup·facet·selectionField·valueHelp·criticality) |
| 3 | `gen_aunit.py` | ABAP Unit (CDS test double). CASE 분기·비교규칙마다 기본 + 우선순위 쌍 + 경계, CALC 는 기본·0 나누기·반올림 경계·KRW |
| 4 | `deploy_gen.py` | Z5U 배포 + 일괄 활성화 (최대 3회), 사라진 레벨 뷰 삭제 (`--obsolete-prefix`) |
| 5 | `roundtrip.py` | 시스템 ZC_/DDLX ↔ 설계서 (RT01~14, RT14 = 타입 종류) |
| 6 | `grain_check.py` | 실데이터에서 최종 뷰 grain 중복 (N:1 선언이 틀렸는지) |
| 7 | `mutation.py` | 뷰에 그럴듯한 실수를 넣고 생성 테스트가 잡는지 (`mutants.json`) |

```bash
python3 tools/spec-check/check_spec.py spec.xlsx --json spec.json          # PASS 아니면 여기서 멈춤
python3 tools/spec-gen/gen_cds.py spec.json --prefix ZI_CIH_XX --out out [--prev-manifest out/manifest.json] [--units 별칭.수량=단위]
python3 tools/spec-gen/gen_ui.py spec.json --manifest out/manifest.json --out out/ui
python3 tools/spec-gen/gen_aunit.py spec.json --manifest out/manifest.json --class ZCL_CIH_XX_SPEC_UT --out out/aunit --report out/aunit/design.md
python3 tools/spec-gen/deploy_gen.py out --package ZCIH_XX
python3 tools/adt/adt_deploy.py aunit ZCL_CIH_XX_SPEC_UT                   # 테스트 클래스 배포는 docs/adt-object-deploy.md
python3 tools/spec-gen/roundtrip.py spec.json --manifest out/manifest.json
python3 tools/spec-gen/grain_check.py spec.json --manifest out/manifest.json
```

**재생성 규칙:** 배포된 뒤에는 반드시 `--prev-manifest` (집계 뷰 번호·`--units` 를 이어 씀). 안 주면 경로 번호가 바뀌어 활성화가 깨진다.

## 생성 예시 (Z5U 에 배포됨)

| 설계서 | 패키지 | 문서 |
|---|---|---|
| GSCM BOM 체크 (신규, 릴리스 CDS 기준) | `ABAP/ZCIH_GSCM_BOM/generated` | `docs/projects/gscm-bom/06_ADR_생성방식.md` |
| 판매오더 리스트 전환 (As-Is 테이블) | `ABAP/ZCIH_SPEC_SO` | `docs/projects/gscm-bom/08_H5_신규설계서.md` |
| BOM 부품 기준정보 점검 전환 (As-Is 테이블) | `ABAP/ZCIH_SPEC_BM` | 〃 |

## 미지원 (만나면 생성 중단 — 조용히 틀리지 않음)

`CONVERSION`·`CONSTANT` 도출, to-many 경로에서 출발하는 경로, `ROUND_HALF_UP` 외 반올림, 괄호식으로 나누기,
2-1 변환 `ALPHA`·`UNIT`·`CURRENCY_SHIFT`·`OTHER` (계산 컬럼으로 설계서에 명시해야 함).
수량·금액·단위 LOOKUP 의 미일치(INITIAL)는 NULL 그대로 (coalesce 하면 참조 타입이 깨짐).

## 알아둘 것 (Z5U 에서 확인)

- 금액 계산은 내부 형식(DB 값)으로: `get_numeric_value` 는 통화 소수 자릿수로 바꾼 값을 줘서 결과를 CURR 로 넣으면 KRW 에서 100배.
- CDS test environment 는 테스트 클래스당 1개 → 로직 뷰마다 로컬 테스트 클래스.
- 소비 뷰 키는 맨 앞에 연속으로.
