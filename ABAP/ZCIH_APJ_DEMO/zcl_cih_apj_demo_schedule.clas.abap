"! <p class="shorttext synchronized">Application Job 데모 - 코드로 잡 스케줄</p>
"! 보통은 Fiori 앱 'Application Jobs'(F1240) 에서 템플릿을 골라 스케줄하지만,
"! released API CL_APJ_RT_API 로 코드에서도 스케줄할 수 있다.
"! (예: RAP 액션에서 무거운 처리를 백그라운드 잡으로 넘길 때)
CLASS zcl_cih_apj_demo_schedule DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.

    CONSTANTS c_template_name TYPE cl_apj_rt_api=>ty_template_name VALUE 'ZCIH_APJ_DEMO_TMPL'.

  PROTECTED SECTION.
  PRIVATE SECTION.
ENDCLASS.



CLASS zcl_cih_apj_demo_schedule IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    " ── 파라미터 값 (템플릿 기본값을 덮어씀) ───────────────────────
    DATA(lt_param) = VALUE cl_apj_rt_api=>tt_job_parameter_value(
      ( name    = 'COUNTRY'
        t_value = VALUE #( ( sign = 'I' option = 'EQ' low = 'KR' )
                           ( sign = 'I' option = 'EQ' low = 'JP' )
                           ( sign = 'I' option = 'EQ' low = 'DE' ) ) )
      ( name    = 'MAX_ROWS'
        t_value = VALUE #( ( sign = 'I' option = 'EQ' low = '10' ) ) )
      ( name    = 'TEST_RUN'
        t_value = VALUE #( ( sign = 'I' option = 'EQ' low = '' ) ) ) ).

    " ── 시작 조건: 즉시 시작 ──────────────────────────────────────
    "    특정 시각: VALUE #( timestamp = ... )  (UTC TIMESTAMP)
    "    주기 실행: is_scheduling_info = VALUE #( periodic_granularity = 'D' periodic_value = 1 ... )
    DATA(ls_start) = VALUE cl_apj_rt_api=>ty_start_info( start_immediately = abap_true ).

    TRY.
        cl_apj_rt_api=>schedule_job(
          EXPORTING
            iv_job_template_name   = c_template_name
            iv_job_text            = |CIH APJ 데모 { cl_abap_context_info=>get_system_date( ) }|
            is_start_info          = ls_start
            it_job_parameter_value = lt_param
          IMPORTING
            ev_jobname             = DATA(lv_jobname)
            ev_jobcount            = DATA(lv_jobcount) ).

        out->write( |스케줄 완료: { lv_jobname } / { lv_jobcount }| ).

        " 스케줄 결과는 COMMIT 후 확정된다 (classrun 은 종료 시 커밋되지만 명시 권장)
        COMMIT WORK.

        cl_apj_rt_api=>get_job_status( EXPORTING iv_jobname         = lv_jobname
                                                 iv_jobcount        = lv_jobcount
                                       IMPORTING ev_job_status      = DATA(lv_status)
                                                 ev_job_status_text = DATA(lv_status_text) ).
        out->write( |상태: { lv_status } { lv_status_text }| ).

      CATCH cx_apj_rt INTO DATA(lx).
        " cx_apj_rt 의 get_text( ) 는 'An exception was raised' 뿐인 경우가 많다 → previous 체인/T100 키까지 출력
        DATA lx_cur TYPE REF TO cx_root.
        lx_cur = lx.
        WHILE lx_cur IS BOUND.
          out->write( |스케줄 실패: { cl_abap_typedescr=>describe_by_object_ref( lx_cur )->get_relative_name( ) } - { lx_cur->get_text( ) }| ).
          IF lx_cur IS INSTANCE OF if_t100_message.
            DATA(ls_key) = CAST if_t100_message( lx_cur )->t100key.
            out->write( |  T100: { ls_key-msgid } { ls_key-msgno } { ls_key-attr1 } { ls_key-attr2 }| ).
          ENDIF.
          lx_cur = lx_cur->previous.
        ENDWHILE.
    ENDTRY.
  ENDMETHOD.

ENDCLASS.
