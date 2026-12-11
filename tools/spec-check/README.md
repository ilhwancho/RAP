# spec-check: RAP 전환 설계서 생성·검사

| 파일 | 역할 |
|---|---|
| `schema.py` | 시트·컬럼(5행 키)·코드값·금지 표현·검증 규칙 카탈로그. **유일한 기준** |
| `build_template.py` | 엑셀 양식 생성 (`--blank` 빈 양식, 기본은 작성 예시 포함) |
| `check_spec.py` | 검사기. ERROR 0 이면 PASS(exit 0), 아니면 FAIL(exit 1) |

```bash
python tools/spec-check/build_template.py                         # templates/rap-migration-spec/RAP_전환_설계서_템플릿.xlsx
python tools/spec-check/build_template.py --blank out.xlsx
python tools/spec-check/build_template.py out.xlsx --example gscm     # 예시 2: GSCM BOM 체크
python tools/spec-check/check_spec.py 설계서.xlsx [--json out.json] [--report out.md]
```

- 검사기는 4행 헤더가 아니라 **5행 컬럼 키**로 읽으므로 컬럼 순서·헤더 문구를 바꿔도 된다. 키는 바꾸면 안 된다.
- 셀 위치(`4_경로!E8`)와 규칙 ID(`PATH03`)로 결과를 출력한다. 규칙 설명은 `schema.RULES`.
- 규칙을 추가할 때: `RULES` 에 ID 추가 → `check_spec.py` 에 구현 → 예시(`build_template.EXAMPLE`)가 PASS 인지 확인.
  틀린 예시를 넣어 검출되는지도 확인한다 (2026-12-11: 컬럼 중심 구조로 개편 후 15종 오류 주입 → 전부 검출).
- 구조: 테이블(행 정의) × 컬럼, 다른 소스는 경로(association)로 한 번만 정의. 상세는 `templates/rap-migration-spec/README.md`.
