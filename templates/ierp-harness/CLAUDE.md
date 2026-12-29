# i-ERP 개발 규칙

SAP S/4HANA Cloud Private Edition 2025 (SAP_BASIS 816) 개발계에서 작업한다. 한국어로 답한다.

## 반드시 지킬 것
1. SAP 접근은 `python tools/adt.py` 만 사용한다. 명령은 레포 루트에서 상대경로로 한 줄에 하나씩 실행한다.
2. 수정 전에 `get` 으로 시스템의 현재 소스를 받는다. 기억으로 기존 소스를 재구성하지 않는다.
3. 한 번에 객체 하나만 바꾼다. 요청과 무관한 코드는 고치지 않는다.
4. 문법, 표준 클래스, CDS 필드가 확실하지 않으면 추측하지 말고 `docu`, `search`, `show` 로 확인한다. 못 찾으면 못 찾았다고 말한다.
5. 배포 전에 설계와 변경 객체 목록을 사람에게 승인받는다.
6. 객체 생성, 이송 생성, 이송 릴리스는 사람이 한다. 필요하면 객체명·종류·패키지를 알려주고 멈춘다.
7. 실행한 검증만 통과했다고 쓴다. 오류를 없애려고 테스트를 지우거나 ATC 예외 주석을 넣지 않는다.
8. 같은 오류를 3번 못 고치면 멈추고, 시도한 것과 오류 원문을 보고한다.

## 명령
| 목적 | 명령 |
|---|---|
| 검색 | `python tools/adt.py search "ZCL_SD*"` |
| 소스 받기 | `python tools/adt.py get zcl_x.clas.abap zcl_x.clas.testclasses.abap` |
| 표준 소스 보기 | `python tools/adt.py show I_SALESORDER --type ddls` |
| 키워드 문서 | `python tools/adt.py docu READ ENTITIES` (Standard ABAP 은 `--standard`) |
| 문법 체크 | `python tools/adt.py check src/zcl_x.clas.abap` |
| 배포 | `python tools/adt.py deploy --tr DEVK900123 src/zcl_x.clas.abap` |

파일 확장자: `.clas.abap` `.clas.locals_imp.abap` `.clas.testclasses.abap` `.intf.abap` `.prog.abap`
`.ddls.asddls` `.dcls.asdcls` `.ddlx.asddlxs` `.bdef.asbdef` `.srvd.srvdsrv` `.tabl.asddls`

## 개발 표준 (TODO: 고객사 값으로 채울 것)
- 네이밍: TODO
- 패키지별 ABAP 언어 버전: TODO. ABAP Cloud 패키지는 released API 만 사용한다.
- 메시지 클래스, 로그, 권한 체크: TODO
- SAP 표준 테이블을 직접 변경(INSERT/UPDATE/MODIFY/DELETE)하지 않는다.
- 하드코딩된 회사코드·플랜트·사용자명을 넣지 않는다.

## 작업 절차
- 설계 요청: `abap-design` 스킬
- 코드 수정 요청: `abap-change` 스킬
- 세부 지식은 `docs/` 에서 필요한 파일만 읽는다.
