"! <p class="shorttext synchronized">Application Job 데모 - 잡 상태·로그 확인</p>
"! c_jobname / c_jobcount 에 ZCL_CIH_APJ_DEMO_SCHEDULE 출력값을 넣고 F9.
"! 비워두면 상태 조회는 건너뛰고 최근 로그만 출력.
CLASS zcl_cih_apj_demo_check DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.

    CONSTANTS:
      c_jobname  TYPE cl_apj_rt_api=>ty_jobname  VALUE 'FA163EE8EC6F1FE1BCDB28E58D47F094',
      c_jobcount TYPE cl_apj_rt_api=>ty_jobcount VALUE 'PpmhiCMW'.

  PROTECTED SECTION.
  PRIVATE SECTION.
ENDCLASS.



CLASS zcl_cih_apj_demo_check IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    " ── 잡 상태 ──
    IF c_jobname IS NOT INITIAL.
      TRY.
          cl_apj_rt_api=>get_job_status( EXPORTING iv_jobname         = c_jobname
                                                   iv_jobcount        = c_jobcount
                                         IMPORTING ev_job_status      = DATA(lv_status)
                                                   ev_job_status_text = DATA(lv_status_text) ).
          out->write( |잡 상태: { lv_status } { lv_status_text }| ).
        CATCH cx_apj_rt INTO DATA(lx_apj).
          out->write( |상태 조회 실패: { lx_apj->get_text( ) }| ).
      ENDTRY.
    ENDIF.

    " ── 최근 로그 (ZCIH_APJ_LOG / ZDEMO, 내가 만든 것 최근 1건) ──
    TRY.
        DATA(lo_filter) = cl_bali_log_filter=>create(
                            )->set_descriptor( object    = zcl_cih_apj_demo_exec=>c_log_object
                                               subobject = zcl_cih_apj_demo_exec=>c_log_subobject
                            )->set_create_info( user = CONV #( cl_abap_context_info=>get_user_technical_name( ) )
                            )->set_maximum_log_number( 1 ).

        DATA(lt_log) = cl_bali_log_db=>get_instance( )->load_logs_w_items_via_filter( lo_filter ).
        IF lt_log IS INITIAL.
          out->write( '로그 없음' ).
          RETURN.
        ENDIF.

        LOOP AT lt_log INTO DATA(lo_log).
          DATA(lo_header) = lo_log->get_header( ).
          out->write( |로그 { lo_header->log_timestamp TIMESTAMP = ISO } ext_id={ lo_header->external_id }| ).
          LOOP AT lo_log->get_all_items( ) INTO DATA(ls_item).
            out->write( |  [{ ls_item-item->severity }] { ls_item-item->get_message_text( ) }| ).
          ENDLOOP.
        ENDLOOP.
      CATCH cx_bali_runtime INTO DATA(lx_bali).
        out->write( |로그 조회 실패: { lx_bali->get_text( ) }| ).
    ENDTRY.
  ENDMETHOD.

ENDCLASS.
