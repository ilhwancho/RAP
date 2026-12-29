# 고객사 개발 표준

> **예시 값이다.** 실제 고객사 표준으로 바꾼 뒤 이 줄을 지운다. `CIH` 는 프로젝트 접두어 자리다.

## 네이밍
| 종류 | 규칙 | 예 |
|---|---|---|
| 패키지 | `ZCIH_<모듈>` | `ZCIH_SD` |
| 테이블 / 드래프트 테이블 | `ZAT_CIH_*` / `ZDT_CIH_*` | `ZAT_CIH_SOH` |
| 루트 CDS / 재사용 CDS / 화면용 CDS | `ZR_CIH_*` / `ZI_CIH_*` / `ZC_CIH_*` | `ZR_CIH_SalesOrder` |
| 행위 풀 | `ZBP_R_CIH_*` | `ZBP_R_CIH_SALESORDER` |
| 서비스 정의 / 바인딩 | `ZUI_CIH_*` / `ZUI_CIH_*_O4` | `ZUI_CIH_SALESORDER` |
| 클래스 / 인터페이스 / 예외 | `ZCL_CIH_*` / `ZIF_CIH_*` / `ZCX_CIH_*` | `ZCL_CIH_CREDIT_CHECK` |
| 테스트 클래스 / 테스트용 가짜 | `LTC_*` / `LTD_*` | `LTC_CREDIT_CHECK` |
| 변수 | 지역 `lv_ ls_ lt_ lo_`, 인스턴스 `mv_ mt_ mo_`, 정적 `gv_ gt_ go_` | `lv_limit` |
| 파라미터 | `iv_ is_ it_ io_`, 반환 `rv_ rt_ ro_` | `iv_customer` |

## 언어 버전
| 패키지 | 언어 버전 | 의미 |
|---|---|---|
| `ZCIH_*` | ABAP for Cloud Development | 릴리스된 API·CDS 만 사용 |
| `ZCIHC_*` | Standard ABAP | 기존 리포트, 표준 확장만 |

Cloud 패키지에서 막히면 Standard 로 옮기지 말고 사람에게 알린다.

## 금지
- SAP 표준 테이블 직접 변경 (INSERT, UPDATE, MODIFY, DELETE)
- 회사코드, 플랜트, 사용자명 하드코딩
- 사용자 입력을 그대로 넣은 동적 SQL
- `SELECT *`, LOOP 안의 SELECT, 빈 `CATCH`
- 업무 로직 안의 `COMMIT WORK` (배치의 최상위 처리에서만 허용)

## 메시지, 로그, 권한
- 사용자 메시지는 메시지 클래스 `ZCIH_<모듈>` 에 등록한다. 새 번호와 문구는 설계서에 적고 등록은 사람에게 요청한다.
- 배치는 Application Log(`CL_BALI_LOG`)에 시작, 건별 오류, 처리 건수를 남긴다.
- 조회 CDS 는 `@AccessControl.authorizationCheck: #CHECK` 와 DCL 을 기본으로 한다. 플랜트·영업조직 데이터에 권한이 없으면 설계서의 "미해결"에 적는다.

## 품질 기준
- 분기나 계산이 있는 로직에는 ABAP Unit 이 있어야 한다: 정상, 경계값, 오류
- ATC 신규 P1, P2 지적 0건
- 실제 테이블 대신 `CL_OSQL_TEST_ENVIRONMENT`, `CL_CDS_TEST_ENVIRONMENT` 를 사용한다
