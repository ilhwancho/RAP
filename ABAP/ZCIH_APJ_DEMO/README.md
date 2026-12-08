# ZCIH_APJ_DEMO — Application Job 샘플 (ABAP Cloud)

Z5U 패키지 `ZCIH_APJ_DEMO`(ZLOCAL 하위)에 생성·활성화하고 실제로 잡을 실행해 검증함 (2026-12-08).

## 필요한 3가지 + 부속
```
Application Job            (런타임: 스케줄된 실행 1건 — Fiori 'Application Jobs' 앱 또는 CL_APJ_RT_API)
   └─ Application Job Template      ZCIH_APJ_DEMO_TMPL   (SAJT, 파라미터 기본값)
        └─ Application Job Catalog Entry  ZCIH_APJ_DEMO_CAT  (SAJC, 실행 클래스 + 화면 구성)
             └─ 실행 클래스              ZCL_CIH_APJ_DEMO_EXEC
                  └─ Application Log Object ZCIH_APJ_LOG / ZDEMO (APLO, 잡 로그)
```

| 파일 | 객체 | 역할 |
|---|---|---|
| `zcl_cih_apj_demo_exec.clas.abap` | 실행 클래스 | `IF_APJ_DT_EXEC_OBJECT~GET_PARAMETERS`(파라미터 정의) + `IF_APJ_RT_EXEC_OBJECT~EXECUTE`(잡 본문) |
| `zcih_apj_demo_cat.sajc.json` | **Job Catalog Entry** | 실행 클래스 지정, 섹션/그룹, 파라미터별 필수·체크박스·값도움말(CDS) |
| `zcih_apj_demo_tmpl.sajt.json` | **Job Template** | 카탈로그 지정 + 파라미터 기본값 (사용자가 잡 만들 때 고르는 단위) |
| `zcl_cih_apj_demo_schedule.clas.abap` | **Application Job** 생성 | `CL_APJ_RT_API=>SCHEDULE_JOB` 로 템플릿 기반 잡 즉시 실행 |
| `zcih_apj_log.aplo.json` | Application Log Object | 잡 로그 대상 (object `ZCIH_APJ_LOG`, subobject `ZDEMO`) |
| `zcl_cih_apj_demo_check.clas.abap` | (확인용) | 잡 상태 + 최근 로그 출력 |

## 만드는 순서 (ADT)
1. Application Log Object `ZCIH_APJ_LOG` (New → Other → Application Log Object), subobject `ZDEMO`
2. 실행 클래스 `ZCL_CIH_APJ_DEMO_EXEC` 활성화 (F9 로 EXECUTE 단독 테스트 가능)
3. Application Job Catalog Entry `ZCIH_APJ_DEMO_CAT` — 생성 다이얼로그에서 클래스 입력 (생성 후 className 은 읽기 전용) → 폼 에디터에서 *Synchronize* 로 파라미터 목록 가져와 그룹/필수 등 지정
4. Application Job Template `ZCIH_APJ_DEMO_TMPL` — 카탈로그 지정, 기본값 입력
5. Application Job — Fiori *Application Jobs* 앱 → Create → 템플릿 선택, 또는 `ZCL_CIH_APJ_DEMO_SCHEDULE` F9

## 실행 결과 (검증)
`ZCL_CIH_APJ_DEMO_SCHEDULE` → `스케줄 완료: FA163EE8EC6F1FE1BCDB28E58D47F094 / PpmhiCMW`, `ZCL_CIH_APJ_DEMO_CHECK` →
```
잡 상태: F Finished
로그 2026-12-08T07:30:48 ext_id=APJ DEMO
  [S] 시작 - 테스트 실행: , 최대 건수: 10
  [S] DE (DEU) Germany
  [S] JP (JPN) Japan
  [S] KR (KOR) South Korea
  [S] 종료 - 3 건 처리
```
스케줄 시 넘긴 파라미터(KR/JP/DE, 10건, 테스트 off)가 템플릿 기본값(KR/US, 50건, 테스트 on)을 덮어쓴 것 확인.

## 주의
- 파라미터 이름·타입은 **실행 클래스 `GET_PARAMETERS`** 가 정의하고, 카탈로그 JSON 의 `parameters` 는 화면 속성만 덧붙인다. 클래스 파라미터를 바꾸면 카탈로그에서 Synchronize(또는 재생성), 템플릿도 맞춰 수정.
- selname 최대 8자. ABAP Cloud 에서 `component_type`(DDIC) 미사용 → `datatype`/`length`. `kind` 는 `'P'`/`'S'` 문자 (enum 상수 대입 불가).
- `EXECUTE` 로 들어오는 값은 전부 문자(low/high) — 직접 변환.
- 로그를 잡에 붙이려면 `save_log( assign_to_current_appl_job = abap_true )`.
- 템플릿 활성화 직후 `SCHEDULE_JOB` 이 `CX_APJ_RT`("An exception was raised") 로 한 번 실패했고, 재실행 시 성공. `CX_APJ_RT` 는 `get_text( )` 가 빈약하므로 previous 체인/T100 키를 찍도록 해둠.
- 카탈로그·템플릿은 코드로도 만들 수 있다: `CL_APJ_DT_CREATE_CONTENT=>get_instance( )->create_job_cat_entry( )` / `create_job_template_entry( )`.
- 일반 사용자가 Application Jobs 앱에서 템플릿을 보려면 IAM(비즈니스 카탈로그) 설정이 필요할 수 있다.
