"! <p class="shorttext synchronized">Application Job 데모 - 실행 클래스</p>
"! Application Job Catalog Entry(ZCIH_APJ_DEMO_CAT) 가 가리키는 클래스.
"! <ul>
"! <li>IF_APJ_DT_EXEC_OBJECT~GET_PARAMETERS : 잡 파라미터(선택 화면) 정의 - 디자인 타임</li>
"! <li>IF_APJ_RT_EXEC_OBJECT~EXECUTE        : 잡 본문 - 런타임(백그라운드)</li>
"! <li>IF_OO_ADT_CLASSRUN~MAIN               : ADT 에서 F9 로 EXECUTE 를 바로 테스트</li>
"! </ul>
CLASS zcl_cih_apj_demo_exec DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_apj_dt_exec_object.
    INTERFACES if_apj_rt_exec_object.
    INTERFACES if_oo_adt_classrun.

    " 파라미터 이름 (selname, 최대 8자)
    CONSTANTS:
      BEGIN OF c_param,
        country TYPE c LENGTH 8 VALUE 'S_CTRY',
        max_row TYPE c LENGTH 8 VALUE 'P_MAXROW',
        test    TYPE c LENGTH 8 VALUE 'P_TEST',
      END OF c_param.

    " Application Log Object / Subobject (ADT 에서 미리 생성)
    CONSTANTS:
      c_log_object    TYPE cl_bali_header_setter=>ty_object    VALUE 'ZCIH_APJ_LOG',
      c_log_subobject TYPE cl_bali_header_setter=>ty_subobject VALUE 'ZDEMO'.

  PROTECTED SECTION.
  PRIVATE SECTION.
    TYPES ty_country_range TYPE RANGE OF land1.

    DATA mo_log TYPE REF TO if_bali_log.

    METHODS log_text
      IMPORTING iv_text     TYPE csequence
                iv_severity TYPE if_bali_constants=>ty_severity DEFAULT if_bali_constants=>c_severity_status.

ENDCLASS.



CLASS zcl_cih_apj_demo_exec IMPLEMENTATION.

  METHOD if_apj_dt_exec_object~get_parameters.
    " ── 파라미터 정의 ──────────────────────────────────────────
    " kind     : P = 단일값(PARAMETERS), S = 범위(SELECT-OPTIONS)
    " datatype : C(문자), I(정수), N, D(날짜), T, P(팩)  - ABAP Cloud 에선 component_type(DDIC) 사용 불가
    " changeable_ind : 카탈로그에 추가될 때 기본 '변경 가능' 여부
    et_parameter_def = VALUE #(
      ( selname        = c_param-country
        kind           = 'S'
        datatype       = 'C'
        length         = 3
        param_text     = '국가'
        changeable_ind = abap_true )
      ( selname        = c_param-max_row
        kind           = 'P'
        datatype       = 'I'
        length         = 10
        param_text     = '최대 처리 건수'
        changeable_ind = abap_true
        mandatory_ind  = abap_true )
      ( selname        = c_param-test
        kind           = 'P'
        datatype       = 'C'
        length         = 1
        param_text     = '테스트 실행'
        checkbox_ind   = abap_true
        changeable_ind = abap_true ) ).

    " ── 템플릿 생성 시 기본값 ──────────────────────────────────
    et_parameter_val = VALUE #(
      ( selname = c_param-country kind = 'S'
        sign = 'I' option = 'EQ' low = 'KR' )
      ( selname = c_param-country kind = 'S'
        sign = 'I' option = 'EQ' low = 'US' )
      ( selname = c_param-max_row kind = 'P'
        sign = 'I' option = 'EQ' low = '100' )
      ( selname = c_param-test    kind = 'P'
        sign = 'I' option = 'EQ' low = abap_true ) ).
  ENDMETHOD.


  METHOD if_apj_rt_exec_object~execute.
    DATA lr_country TYPE ty_country_range.
    DATA lv_max_row TYPE i VALUE 100.
    DATA lv_test    TYPE abap_bool.

    " ── 1. 파라미터 읽기 (모든 값은 문자 low/high 로 들어온다) ────
    LOOP AT it_parameters INTO DATA(ls_param).
      CASE ls_param-selname.
        WHEN c_param-country.
          APPEND VALUE #( sign   = ls_param-sign
                          option = ls_param-option
                          low    = ls_param-low
                          high   = ls_param-high ) TO lr_country.
        WHEN c_param-max_row.
          lv_max_row = ls_param-low.
        WHEN c_param-test.
          lv_test = xsdbool( ls_param-low = abap_true ).
      ENDCASE.
    ENDLOOP.

    " ── 2. Application Log 생성 (잡 상세의 '로그' 탭에 표시됨) ─────
    TRY.
        mo_log = cl_bali_log=>create_with_header(
                   cl_bali_header_setter=>create( object      = c_log_object
                                                  subobject   = c_log_subobject
                                                  external_id = 'APJ DEMO' ) ).
      CATCH cx_bali_runtime INTO DATA(lx_bali).
        RAISE EXCEPTION NEW cx_apj_rt_content( previous = lx_bali ).
    ENDTRY.

    log_text( |시작 - 테스트 실행: { lv_test }, 최대 건수: { lv_max_row }| ).

    " ── 3. 실제 처리 (데모: released CDS I_Country 조회) ──────────
    SELECT FROM i_country
      FIELDS country,
             countrythreeletterisocode,
             \_text[ ONE TO ONE WHERE language = @sy-langu ]-countryname AS countryname
      WHERE country IN @lr_country
      ORDER BY country
      INTO TABLE @DATA(lt_country)
      UP TO @lv_max_row ROWS.

    IF lt_country IS INITIAL.
      log_text( iv_text = '대상 데이터 없음' iv_severity = if_bali_constants=>c_severity_warning ).
    ENDIF.

    LOOP AT lt_country INTO DATA(ls_country).
      " 실제 업무라면 여기서 EML(MODIFY ENTITIES ...) 등으로 처리
      " IF lv_test = abap_false. ... COMMIT ENTITIES. ENDIF.
      log_text( |{ ls_country-country } ({ ls_country-countrythreeletterisocode }) { ls_country-countryname }| ).
    ENDLOOP.

    log_text( |종료 - { lines( lt_country ) } 건 처리| ).

    " ── 4. 로그 저장 + 현재 잡에 연결 ─────────────────────────────
    "     assign_to_current_appl_job = abap_true → 'Application Jobs' 앱의 잡 로그로 보임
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
    " (get_parameters 의 기본값으로 실행. 잡 밖이므로 로그는 SLG 계열 앱에서만 보임)
    TRY.
        if_apj_dt_exec_object~get_parameters( IMPORTING et_parameter_val = DATA(lt_param) ).
        if_apj_rt_exec_object~execute( lt_param ).
        out->write( '실행 완료 - Application Log(ZCIH_APJ_LOG/ZDEMO) 확인' ).
      CATCH cx_root INTO DATA(lx).
        out->write( lx->get_text( ) ).
    ENDTRY.
  ENDMETHOD.

ENDCLASS.
