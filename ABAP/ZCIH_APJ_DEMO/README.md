# ZCIH_APJ_DEMO — Application Job 샘플 (ABAP Cloud)

패키지 `ZCIH_APJ_DEMO` (ZLOCAL 하위) 기준 예시. 시스템 Z5U 에서 check run 으로 문법 오류 0건 확인함 (저장/활성화는 하지 않음).

## 구성
| 객체 | 이름 | 역할 |
|---|---|---|
| Application Log Object | `ZCIH_APJ_LOG` / subobject `ZDEMO` | 잡 로그 저장 대상 (ADT 에서 생성) |
| 실행 클래스 | `ZCL_CIH_APJ_DEMO_EXEC` | `IF_APJ_DT_EXEC_OBJECT`(파라미터 정의) + `IF_APJ_RT_EXEC_OBJECT`(실행) |
| Job Catalog Entry | `ZCIH_APJ_DEMO_CAT` | 실행 클래스 + 파라미터 정의 등록 |
| Job Template | `ZCIH_APJ_DEMO_TMPL` | 카탈로그 + 파라미터 기본값. 사용자가 스케줄할 때 고르는 단위 |
| 생성 클래스(선택) | `ZCL_CIH_APJ_DEMO_SETUP` | 카탈로그/템플릿을 코드로 생성·삭제 (`CL_APJ_DT_CREATE_CONTENT`) |
| 스케줄 클래스(선택) | `ZCL_CIH_APJ_DEMO_SCHEDULE` | 코드로 잡 스케줄 (`CL_APJ_RT_API=>SCHEDULE_JOB`) |

관계: `Template → Catalog Entry → 실행 클래스`. 잡 실행 시 프레임워크가 템플릿/스케줄 파라미터를 `IT_PARAMETERS`(selname/sign/option/low/high, 모두 문자) 로 `EXECUTE` 에 넘긴다.

## 순서
1. **Application Log Object** — ADT: New → Other → *Application Log Object* `ZCIH_APJ_LOG`, subobject `ZDEMO` 추가 → 활성화.
2. **실행 클래스** `ZCL_CIH_APJ_DEMO_EXEC` 생성·활성화. F9 로 `EXECUTE` 로직만 먼저 테스트 가능.
3. **Catalog Entry / Template** — 둘 중 하나
   - ADT 위저드: New → Other → *Application Job Catalog Entry* (클래스 `ZCL_CIH_APJ_DEMO_EXEC` 지정) → *Application Job Template* (카탈로그 지정, 파라미터 기본값 입력)
   - 코드: `ZCL_CIH_APJ_DEMO_SETUP` F9 (`c_mode = 'C'`)
4. **스케줄** — Fiori 앱 *Application Jobs* (F1240) → Create → 템플릿 `ZCIH_APJ_DEMO_TMPL` 선택. 또는 `ZCL_CIH_APJ_DEMO_SCHEDULE` F9.
5. 결과 — *Application Jobs* 앱의 잡 상세 → 로그 (`save_log( assign_to_current_appl_job = abap_true )` 덕분에 잡에 연결됨).

## 주의
- `GET_PARAMETERS` 의 파라미터 정의(et_parameter_def)를 바꾸면 **템플릿·카탈로그를 삭제 후 재생성**해야 반영된다 (`CL_APJ_DT_CREATE_CONTENT` 클래스 문서).
- selname 은 최대 8자. ABAP Cloud 에서는 `component_type`(DDIC 타입 참조) 미사용 → `datatype`/`length` 로 지정.
- `kind` 필드는 `C LENGTH 1` 이므로 `'P'`/`'S'` 문자 리터럴 사용 (`IF_APJ_DT_EXEC_OBJECT=>PARAMETER` 는 enum 이라 대입 불가).
- 사용자가 *Application Jobs* 앱에서 템플릿을 보려면 비즈니스 카탈로그/IAM 권한이 필요할 수 있다 (개발자 본인 테스트는 보통 가능).
- 시스템에는 속성 기반 신규 인터페이스 `IF_APJ_RT_RUN`(클래스 public 속성 = 잡 파라미터)도 있다. 이 샘플은 널리 쓰이는 `IF_APJ_DT_EXEC_OBJECT` + `IF_APJ_RT_EXEC_OBJECT` 방식.
