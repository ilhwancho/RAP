# GSCM BOM — 6. 아키텍처 결정 기록 (ADR-01: SAP BOM 생성 방식)

> 역할: **H3 아키텍트 (가정, Claude 가 수행)**. 결정 근거 중 시스템 사실은 Z5U 에서 직접 확인한 것만 쓴다.
> 상태: **승인 (조건부)** — 2026-12-18

## 1. 질문

GSCM 이 설계한 반도체 BOM 을 SAP 자재 BOM 으로 만드는 방법을
(A) SAP 안 Z 생성 Job, (B) 표준 BOM API 직접 호출, (C) Integration Suite 매핑 후 표준 API 중 무엇으로 할 것인가.

## 2. Z5U 에서 확인한 사실

| 확인 | 결과 | 방법 |
|---|---|---|
| 표준 BOM API 존재 | `API_BILL_OF_MATERIAL_SRV_0002` (서비스 정의 SOD2, 패키지 `CS_ODATA_API`) 있음 | ADT 저장소 검색 |
| 통신 시나리오 | `SAP_COM_0105` "Product Lifecycle Management - Master Data Integration" (패키지 `CLOUD_PLM_COM`) 있음 | ADT 저장소 검색 |
| 통신 약정 활성 여부 | **확인 못 함** (Communication Arrangement 앱 권한 필요) | — |
| BOM BO (EML) | `I_BillOfMaterialTP_2` C1 릴리스, create by `_BillOfMaterialItem` 로 헤더·아이템 한 LUW 생성 — 실측 성공 (BOM 00000215~226) | 개발·통합 테스트 |
| 읽기 뷰 | `I_BillOfMaterialItemDEX_3`, `I_BillOfMaterialHeaderDEX_2`, `I_MaterialBOMLink`, `I_Product` 모두 C1 | ADT API 상태 |
| 헤더 다건 | 범주·BOM 번호가 같은 헤더 다건은 전부 **대체 BOM 차이** (ECM 미사용) | 데이터 미리보기 (헤더 218건) |

세 방식 모두 released API 만 쓰므로 **Clean Core 기준으로는 차이가 없다.** 차이는 매핑을 어디서 하고, 실패를 누가 통제하느냐다.

## 3. 비교

| 기준 | A. SAP Z Job (현재) | B. GSCM → 표준 API | C. Integration Suite → 표준 API |
|---|---|---|---|
| 자재·플랜트·용도 매핑 위치 | SAP (구자재번호 + 공통코드) — PP 기준정보 담당이 관리 | GSCM — SAP 자재번호를 GSCM 이 알아야 함 | CPI Value Mapping — 기준정보가 SAP 와 CPI 로 이중화 |
| "모호" 판정 (Q4, ISS04) | CDS 로 0/1/2+ 판정, 체크 앱과 같은 로직 | GSCM 이 구현해야 함 | iFlow 스크립트 |
| 부분 BOM 금지 (Q11) | 생성 전 검사 BR02 — 한 부품이라도 매핑 실패면 생성 안 함 | API deep insert 는 원자적이지만 **매핑 실패 판단은 호출자** | iFlow 에서 |
| 실패 이력·재처리 (Q15) | 수신 테이블 처리상태 + Application Log, E 는 다음 실행에 자동 재처리 | GSCM 쪽 | CPI 메시지 모니터 (SAP 업무 사용자에게 안 보임) |
| 생성 결과 체크 (체크 앱) | 수신 데이터가 SAP 에 있으므로 바로 비교 | **GSCM 원본이 SAP 에 없음 → 체크 앱 불가** (별도 적재 필요) | 같음 |
| Z 개발량 | 생성 클래스 1 + CDS (설계서에서 생성) | 0 | 0 (iFlow 개발) |
| 업그레이드 위험 | released EML 만 — 낮음 | 낮음 | 낮음 |
| 운영 주체 | SAP PP 운영팀 | GSCM 팀 | 인터페이스팀 |

## 4. 결정

**A 를 채택한다.** 근거:

1. 요구사항의 핵심이 "매핑 결과를 SAP 에서 보고, 모호하면 만들지 않고, 실패를 현업이 재처리" (Q3·Q4·Q11·Q15) 이다. B·C 는 이 판단을 SAP 밖으로 보낸다.
2. 체크 앱(이번 개발의 두 번째 목적)은 GSCM 원본이 SAP 에 있어야 동작한다. B·C 를 택해도 수신 테이블은 필요하다 → A 의 추가 비용은 생성 클래스 하나.
3. 생성 로직과 체크 로직이 **같은 CDS** 를 읽는다 (Job 은 `ZI_CIH_GSBOMCHK` 의 도출값으로 생성). 생성 규칙과 검증 규칙이 어긋날 수 없다.

## 5. 조건 (Go-Live 전 필수)

| # | 조건 | 담당 | 상태 |
|---|---|---|---|
| C1 | **GSCM → 수신 테이블 인바운드 인터페이스** 를 정의·구축. 권장: 수신 테이블 위 RAP Web API(OData V4) + 통신 시나리오. 지금은 셋업 클래스로 적재한 가정 데이터 | 인터페이스팀 | **미구축 — Go-Live 차단 항목** |
| C2 | 생성 Job 을 Application Job 으로 매시간 스케줄 (카탈로그·템플릿은 있음) | 운영 | 미등록 (classrun 으로 검증) |
| C3 | 체크 앱 권한: DCL (플랜트 기준) + IAM 앱·비즈니스 카탈로그 | 보안 | 미구현 |
| C4 | ECM(변경번호) 도입 시 `_SapHdr` 의 UNIQUE_BY_RULE 근거가 깨짐 → 재설계 (ISS12) | PP | 기록 |
| C5 | 월 2,000건 기준 성능 — 07 UAT 문서의 측정으로 판단 | 아키텍트 | 07 참조 |

## 6. 다시 검토할 때

- GSCM 이 SAP 자재번호를 마스터로 갖게 되면(매핑 불필요) B 가 더 단순하다.
- 회사 표준이 "모든 인터페이스는 Integration Suite" 이면 C 로 수신만 옮기고, 생성·체크는 A 그대로 둔다 (수신 테이블 적재만 CPI 가 함).
