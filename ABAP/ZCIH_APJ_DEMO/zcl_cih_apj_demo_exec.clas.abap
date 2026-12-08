"! <p class="shorttext synchronized">Application Job 데모 - 실행 클래스 (IF_APJ_RT_RUN)</p>
"! Application Job Catalog Entry(ZCIH_APJ_DEMO_CAT) 가 가리키는 클래스.
"! <ul>
"! <li><strong>public 이고 쓰기 가능한 속성 = 잡 파라미터</strong> (CONSTANTS / READ-ONLY / private 은 제외)
"!     <ul><li>기본 타입(elementary) → 단일값 파라미터</li>
"!         <li>RANGE OF → 범위(select-option) 파라미터</li>
"!         <li>이름 최대 38자, 파라미터 라벨 = 속성의 ABAP Doc shorttext</li></ul></li>
"! <li>프레임워크가 인스턴스 생성 → 속성에 값 세팅 → IF_APJ_RT_RUN~EXECUTE 호출</li>
"! <li>필수/체크박스/값도움말 등 화면 속성은 Catalog Entry, 기본값은 Template 에서 지정</li>
"! </ul>
CLASS zcl_cih_apj_demo_exec DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_apj_rt_run.
    INTERFACES if_oo_adt_classrun.

    TYPES tt_country_range TYPE RANGE OF i_country-country.

    " ── 잡 파라미터 ──────────────────────────────────────────────
    "! <p class="shorttext synchronized">국가</p>
    DATA country  TYPE tt_country_range.
    "! <p class="shorttext synchronized">최대 처리 건수</p>
    DATA max_rows TYPE i VALUE 100.
    "! <p class="shorttext synchronized">테스트 실행</p>
    DATA test_run TYPE abap_boolean.

    " ── 파라미터 아님 (상수) ──────────────────────────────────────
    " Application Log Object / Subobject (ADT 에서 미리 생성)
    CONSTANTS:
      c_log_object    TYPE cl_bali_header_setter=>ty_object    VALUE 'ZCIH_APJ_LOG',
      c_log_subobject TYPE cl_bali_header_setter=>ty_subobject VALUE 'ZDEMO'.

  PROTECTED SECTION.
  PRIVATE SECTION.
    DATA mo_log TYPE REF TO if_bali_log.

    METHODS log_text
      IMPORTING iv_text     TYPE csequence
                iv_severity TYPE if_bali_constants=>ty_severity DEFAULT if_bali_constants=>c_severity_status.

ENDCLASS.



CLASS zcl_cih_apj_demo_exec IMPLEMENTATION.

  METHOD if_apj_rt_run~execute.
    " 파라미터는 이미 속성(country / max_rows / test_run)에 들어와 있다 → 바로 사용

    " ── 1. Application Log 생성 (잡 상세의 '로그' 에 표시됨) ──────
    TRY.
        mo_log = cl_bali_log=>create_with_header(
                   cl_bali_header_setter=>create( object      = c_log_object
                                                  subobject   = c_log_subobject
                                                  external_id = 'APJ DEMO' ) ).
      CATCH cx_bali_runtime INTO DATA(lx_bali).
        RAISE EXCEPTION NEW cx_apj_rt_content( previous = lx_bali ).
    ENDTRY.

    log_text( |시작 - 테스트 실행: { test_run }, 최대 건수: { max_rows }| ).

    " ── 2. 실제 처리 (데모: released CDS I_Country 조회) ──────────
    SELECT FROM i_country
      FIELDS country,
             countrythreeletterisocode,
             \_text[ ONE TO ONE WHERE language = @sy-langu ]-countryname AS countryname
      WHERE country IN @country
      ORDER BY country
      INTO TABLE @DATA(lt_country)
      UP TO @max_rows ROWS.

    IF lt_country IS INITIAL.
      log_text( iv_text = '대상 데이터 없음' iv_severity = if_bali_constants=>c_severity_warning ).
    ENDIF.

    LOOP AT lt_country INTO DATA(ls_country).
      " 실제 업무라면 여기서 EML(MODIFY ENTITIES ...) 등으로 처리
      " IF test_run = abap_false. ... COMMIT ENTITIES. ENDIF.
      log_text( |{ ls_country-country } ({ ls_country-countrythreeletterisocode }) { ls_country-countryname }| ).
    ENDLOOP.

    log_text( |종료 - { lines( lt_country ) } 건 처리| ).

    " ── 3. 로그 저장 + 현재 잡에 연결 ─────────────────────────────
    TRY.
        cl_bali_log_db=>get_instance( )->save_log( log                        = mo_log
                                                    assign_to_current_appl_job = abap_true ).
      CATCH cx_bali_runtime INTO lx_bali.
        RAISE EXCEPTION NEW cx_apj_rt_content( previous = lx_bali ).
    ENDTRY.
  ENDMETHOD.


  METHOD log_text.
    TRY.
        mo_log->add_item( cl_bali_free_text_setter=>create( severity = iv_severity
                                                            text     = CONV #( iv_text ) ) ).
      CATCH cx_bali_runtime ##NO_HANDLER.
    ENDTRY.
  ENDMETHOD.


  METHOD if_oo_adt_classrun~main.
    " ADT 에서 F9 - 잡 스케줄 없이 EXECUTE 로직만 테스트
    " 잡 프레임워크가 하는 일(속성 세팅 → execute)을 직접 흉내낸다
    DATA(lo_job) = NEW zcl_cih_apj_demo_exec( ).
    lo_job->country  = VALUE #( sign = 'I' option = 'EQ' ( low = 'KR' ) ( low = 'US' ) ).
    lo_job->max_rows = 10.
    lo_job->test_run = abap_true.
    TRY.
        lo_job->if_apj_rt_run~execute( ).
        out->write( '실행 완료 - Application Log(ZCIH_APJ_LOG/ZDEMO) 확인' ).
      CATCH cx_apj_rt_content INTO DATA(lx).
        out->write( lx->get_text( ) ).
    ENDTRY.
  ENDMETHOD.

ENDCLASS.
