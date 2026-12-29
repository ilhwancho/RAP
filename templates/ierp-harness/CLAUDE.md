# i-ERP 개발 규칙

SAP S/4HANA Cloud Private Edition 2025 (SAP_BASIS 816) 개발계에서 작업한다. 한국어로 답한다.

## 반드시 지킬 것
1. SAP 접근은 `python tools/adt/adt.py` 만 사용한다. 명령은 레포 루트에서 상대경로로 한 번에 하나씩 실행한다.
2. 기존 객체는 수정 전에 `get` 으로 현재 소스를 받는다. 기억으로 재구성하지 않는다.
3. 요청과 무관한 코드는 고치지 않는다.
4. 문법, 표준 클래스, CDS 필드가 확실하지 않으면 추측하지 말고 `docu`, `search`, `show` 로 확인한다. 못 찾으면 못 찾았다고 말한다.
5. 설계와 변경 객체 목록을 사람이 승인하기 전에는 `create`, `deploy` 를 하지 않는다.
6. 이송 번호는 사람이 준 것만 쓴다. 이송 생성과 릴리스는 하지 않는다.
7. 실행한 검증만 통과했다고 쓴다. 오류를 없애려고 테스트를 지우거나 ATC 예외 주석을 넣지 않는다.
8. 같은 오류를 3번 못 고치면 멈추고, 시도한 것과 오류 원문을 보고한다.

## 요청별로 쓸 스킬
| 요청 | 스킬 |
|---|---|
| 요건 분석, 설계서 작성·검사 | `abap-design` |
| 조회 화면, CDS 뷰, Fiori List Report | `abap-cds` |
| 입력·변경·승인 화면, 비즈니스 로직 | `abap-rap` |
| 기존 ALV 리포트 수정·전환 | `abap-report` |
| 위 작업의 저장·배포·보고, 클래스 수정, 버그 수정 | `abap-change` |

## 명령
| 목적 | 명령 |
|---|---|
| 검색 | `python tools/adt/adt.py search "ZCL_CIH*"` |
| 소스 받기 | `python tools/adt/adt.py get zcl_x.clas.abap zcl_x.clas.testclasses.abap` |
| 표준 소스 보기 | `python tools/adt/adt.py show I_SALESORDER --type ddls` |
| 키워드 문서 | `python tools/adt/adt.py docu READ ENTITIES` (Standard ABAP 은 `--standard`) |
| 문법 체크 | `python tools/adt/adt.py check src/zcl_x.clas.abap` |
| 새 객체 생성 | `python tools/adt/adt.py create --tr DEVK900123 --package ZCIH_SD src/zcl_x.clas.abap` |
| 배포 | `python tools/adt/adt.py deploy --tr DEVK900123 src/zcl_x.clas.abap` |
| 설계서 검사 | `python tools/spec-check/check_spec.py docs/spec/설계서.xlsx` |
| 설계서로 코드 생성 | `python tools/spec-gen/build.py docs/spec/설계서.xlsx --prefix ZI_CIH_BM --test-class ZCL_CIH_BM_SPEC_UT` |

`src/` 파일 확장자: `.clas.abap` `.clas.locals_imp.abap` `.clas.testclasses.abap` `.intf.abap` `.prog.abap`
`.ddls.asddls` `.dcls.asdcls` `.ddlx.asddlxs` `.bdef.asbdef` `.srvd.srvdsrv` `.tabl.asddls`

## 필요할 때만 읽을 문서
- 네이밍, 금지사항, 메시지·로그·권한 표준: `docs/customer-standards.md` (새 객체를 만들기 전에 반드시 읽는다)
- CDS 제약과 함정: `docs/cds/notes.md`
- RAP 핸들러, draft, 테스트: `docs/rap/notes.md`
- 전환 설계서 작성법: `docs/spec/README.md`
- 설계 문서 예시: `docs/design/EX01_신용한도.md`, 그 결과 코드: `src/*credit*`
