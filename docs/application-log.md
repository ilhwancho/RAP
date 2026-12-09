# Application Log — 쓰기·읽기 (ABAP Cloud) 와 DB 테이블

Z5U(ABAP Cloud, 언어 버전 5) 기준. 2026-12-08~09 Application Job 샘플(`ABAP/ZCIH_APJ_DEMO/`) 작업 중 확인.

## 1. 구성 요소
| 대상 | 설명 |
|---|---|
| Application Log Object (APLO) | ADT 에서 생성. object 명 + subobject 목록. 예: `ZCIH_APJ_LOG` / `ZDEMO` (`ABAP/ZCIH_APJ_DEMO/zcih_apj_log.aplo.json`) |
| API (released) | `CL_BALI_LOG`, `CL_BALI_HEADER_SETTER`, `CL_BALI_FREE_TEXT_SETTER`(·`CL_BALI_MESSAGE_SETTER`, `CL_BALI_EXCEPTION_SETTER`), `CL_BALI_LOG_DB`, `CL_BALI_LOG_FILTER` |
| 예외 | `CX_BALI_RUNTIME` |

## 2. 쓰기
```abap
TRY.
    DATA(lo_log) = cl_bali_log=>create_with_header(
                     cl_bali_header_setter=>create( object      = 'ZCIH_APJ_LOG'
                                                    subobject   = 'ZDEMO'
                                                    external_id = 'APJ DEMO' ) ).
    lo_log->add_item( cl_bali_free_text_setter=>create( severity = if_bali_constants=>c_severity_status
                                                        text     = '처리 시작' ) ).
    " severity: c_severity_status(S) / _information(I) / _warning(W) / _error(E)

    cl_bali_log_db=>get_instance( )->save_log( log                        = lo_log
                                                assign_to_current_appl_job = abap_true ).
  CATCH cx_bali_runtime INTO DATA(lx).
ENDTRY.
```
- `assign_to_current_appl_job = abap_true` → Application Job 안에서 저장하면 'Application Jobs' 앱의 잡 로그로 보인다 (잡 밖에서는 효과 없음).
- 로그 object 가 없으면 `cl_bali_header_setter=>create` / `save_log` 에서 `CX_BALI_RUNTIME`.
- `save_log` 는 현재 LUW 에 저장. 롤백과 무관하게 남기려면 `use_2nd_db_connection = abap_true`(또는 `save_log_2nd_db_connection`).

## 3. 읽기
### 3-1. 필터로 여러 건
```abap
DATA(lo_filter) = cl_bali_log_filter=>create(
                    )->set_descriptor( object    = 'ZCIH_APJ_LOG'
                                       subobject = 'ZDEMO'           " external_id 도 가능
                    )->set_create_info( user = CONV #( cl_abap_context_info=>get_user_technical_name( ) ) ).
                    " ->set_time_interval( start_time = ... end_time = ... )   (UTC timestamp)
                    " ->set_maximum_log_number( n )

DATA(lt_log) = cl_bali_log_db=>get_instance( )->load_logs_w_items_via_filter( lo_filter ).
" 헤더만 필요하면 load_logs_via_filter( ) (아이템은 나중에 get_all_items 시 로드)

LOOP AT lt_log INTO DATA(lo_log).
  DATA(lo_hdr) = lo_log->get_header( ).        " IF_BALI_HEADER_GETTER
  " lo_hdr->object / subobject / external_id / log_timestamp(UTCLONG) ...
  LOOP AT lo_log->get_all_items( ) INTO DATA(ls_item).   " sorted by log_item_number
    " ls_item-item->severity, ls_item-item->get_message_text( )
  ENDLOOP.
ENDLOOP.
```
### 3-2. 핸들로 한 건
`cl_bali_log_db=>get_instance( )->load_log( handle = ... )` / `load_log_with_items( handle = ... )`.
핸들은 쓸 때 `lo_log->get_handle( )` 로 받아 두거나, 필터로 찾은 로그에서 얻는다.

### 3-3. 주의 (실측)
- **`set_maximum_log_number( 1 )` 은 최신 1건을 보장하지 않는다.** 2026-12-08 실측에서 새 로그가 있는데 이전 로그가 반환됨.
  → 최대 건수 없이 읽고 `get_header( )->log_timestamp`(타입 `if_bali_header_getter=>ty_log_timestamp` = UTCLONG) 로 최신을 고른다.
  `timestampl` 과는 비교·대입 불가 (문법 오류).
- `set_create_info( user = ... )` 에 `cl_abap_context_info=>get_user_technical_name( )` 를 그대로 넘기면 타입 불일치 → `CONV #( )`.
- 예시: `ABAP/ZCIH_APJ_DEMO/zcl_cih_apj_demo_check.clas.abap`.

### 3-4. 화면
- Application Job 에 붙인 로그: Fiori 'Application Jobs' 앱 → 잡 상세 → 로그.

## 4. DB 테이블 (BALHDR / BALDAT)
Z5U 테이블 정의(`GET /sap/bc/adt/ddic/tables/{t}/source/main`) 기준.

```
BALHDR (로그 헤더, 1)                      BALDAT (로그 데이터, N)
 key MANDANT                    ────────   key MANDANT
 key LOGNUMBER  (로그 번호)                 key RELID
     LOG_HANDLE (키 아님)        ────────   key LOG_HANDLE
     OBJECT / SUBOBJECT / EXTNUMBER         key BLOCK      (블록 번호)
     ALDATE / ALTIME / ALUSER               key SRTF2      (블록 내 순번)
     ALDATE_DEL / DEL_BEFORE (보관기한)          CLUSTR / CLUSTD (압축 데이터)
     MSG_CNT_AL / _A / _E / _W / _I / _S (건수)
     TIM_STMP, CONTEXT_VALUE ...
```
- **조인 키: `MANDANT` + `LOG_HANDLE`** (1:N). BALHDR 의 키는 `LOGNUMBER` 이고 `LOG_HANDLE` 은 일반 필드 → `LOGNUMBER` 로는 BALDAT 와 조인 불가.
  ```sql
  SELECT ... FROM balhdr AS h INNER JOIN baldat AS d
    ON d~mandant = h~mandant AND d~log_handle = h~log_handle
  ```
- BALDAT 는 `EXPORT ... TO DATABASE` 형식(INDX 형) 클러스터 테이블 → 메시지 내용이 `CLUSTD` 에 압축. SELECT 로는 텍스트를 못 읽는다
  (Standard ABAP 에서는 `BAL_DB_LOAD` 등 BAL 함수 모듈로 읽음).
- 건수·심각도만 필요하면 BALHDR 의 `MSG_CNT_*` 로 충분.
- **ABAP Cloud 에서는 두 테이블 모두 사용 불가**: check run 결과 `The use of Table BALHDR is not permitted.` / `BALDAT ... not permitted.`
  → Cloud 에서는 3절 `CL_BALI_LOG_DB` 로 읽는다 (내부적으로 이 테이블들을 읽어 압축을 풀어 준다).
- 참고: 시스템에 표준 CDS `R_APPLICATIONLOGHEADER` 가 있으나 Cloud 사용 가능 여부는 미확인.
