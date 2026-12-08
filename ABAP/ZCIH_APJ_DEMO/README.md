# ZCIH_APJ_DEMO — Application Job 샘플 (ABAP Cloud)

Z5U 패키지 `ZCIH_APJ_DEMO`(ZLOCAL 하위)에 생성·활성화하고 실제로 잡을 실행해 검증함 (2026-12-08).
실행 클래스는 **`IF_APJ_RT_RUN`**(현재 권장 방식, 클래스 속성 = 잡 파라미터) 사용.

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
| `zcl_cih_apj_demo_exec.clas.abap` | 실행 클래스 | `IF_APJ_RT_RUN` — public 속성 `COUNTRY`(RANGE)·`MAX_ROWS`·`TEST_RUN` 이 파라미터, `EXECUTE` 가 잡 본문 |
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

## IF_APJ_RT_RUN 파라미터 규칙 (시스템 소스 `CL_APJ_CLASS_PROPERTIES` / `CL_APJ_CLASS_ATTRIB_HANDLER` 확인)
- 클래스가 `IF_APJ_RT_RUN` 을 구현하면 **public 이고 쓰기 가능한 속성**이 파라미터가 된다. CONSTANTS·READ-ONLY·protected/private 은 제외.
  - 기본 타입(elementary) → 단일값 파라미터. DDIC 데이터 요소 타입도 가능하다.
  - `RANGE OF` (SIGN c1 / OPTION c2 / LOW·HIGH 같은 타입) → 범위(select-option) 파라미터.
  - 이름은 최대 **38자**. 구 방식 selname 은 8자였다.
  - 파라미터 라벨 = 속성의 ABAP Doc `"! <p class="shorttext synchronized">…</p>`.
- 런타임: 프레임워크가 인스턴스 생성 → 속성 CLEAR 후 값 세팅 → `IF_APJ_RT_RUN~EXECUTE( )`. 단일값은 `I EQ low` 한 줄만 허용.
- 필수/체크박스/값도움말/그룹은 Catalog Entry(JSON `parameters`), 기본값은 Template 에서 지정한다. 클래스에는 화면 속성이 없다.
- 구 방식 `IF_APJ_DT_EXEC_OBJECT` + `IF_APJ_RT_EXEC_OBJECT` 는 여전히 동작한다. `CL_APJ_DT_JOB_CAT_ENTRY` 에 `obsolet_interface` 안내 메시지가 주석 처리된 채로 있어 SAP 도 구식으로 보고 있음을 알 수 있다. 새 개발은 `IF_APJ_RT_RUN` 을 쓴다.

## 실행 결과 (검증)
`ZCL_CIH_APJ_DEMO_SCHEDULE` → `스케줄 완료: FA163EE8EC6F1FE1BCDB6A6247B81094 / OJmnulUb`, `ZCL_CIH_APJ_DEMO_CHECK` →
```
잡 상태: F Finished
로그 2026-12-08T07:45:48 ext_id=APJ DEMO
  [S] 시작 - 테스트 실행: , 최대 건수: 10
  [S] DE (DEU) Germany
  [S] JP (JPN) Japan
  [S] KR (KOR) South Korea
  [S] 종료 - 3 건 처리
```
스케줄 시 넘긴 값(COUNTRY=KR/JP/DE, MAX_ROWS=10, TEST_RUN off)이 템플릿 기본값(KR/US, 50, on) 대신 속성에 세팅된 것 확인.

## 주의
- 속성(파라미터)을 추가·변경하면 카탈로그 JSON `parameters` 와 템플릿 기본값도 같은 이름으로 맞춘다 (ADT 폼 에디터는 *Synchronize*).
- 로그 조회 시 `cl_bali_log_filter->set_maximum_log_number( 1 )` 은 최신 1건을 보장하지 않는다 → `ZCL_CIH_APJ_DEMO_CHECK` 는 timestamp 로 최신을 고른다.
- 로그를 잡에 붙이려면 `save_log( assign_to_current_appl_job = abap_true )`.
- 템플릿 활성화 직후 `SCHEDULE_JOB` 이 `CX_APJ_RT`("An exception was raised") 로 한 번 실패했고, 재실행 시 성공. `CX_APJ_RT` 는 `get_text( )` 가 빈약하므로 previous 체인/T100 키를 찍도록 해둠.
- 카탈로그·템플릿은 코드로도 만들 수 있다: `CL_APJ_DT_CREATE_CONTENT=>get_instance( )->create_job_cat_entry( )` / `create_job_template_entry( )`.
- 일반 사용자가 Application Jobs 앱에서 템플릿을 보려면 IAM(비즈니스 카탈로그) 설정이 필요할 수 있다.
