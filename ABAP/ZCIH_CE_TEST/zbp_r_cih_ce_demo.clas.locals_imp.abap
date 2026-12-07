CLASS lcl_buffer DEFINITION FINAL.
  PUBLIC SECTION.
    CLASS-DATA mt_create TYPE STANDARD TABLE OF zat_cih_ce WITH EMPTY KEY.
ENDCLASS.

CLASS lhc_demo DEFINITION INHERITING FROM cl_abap_behavior_handler.
  PRIVATE SECTION.
    METHODS get_global_authorizations FOR GLOBAL AUTHORIZATION
      IMPORTING REQUEST requested_authorizations FOR Demo RESULT result.
    METHODS create FOR MODIFY
      IMPORTING entities FOR CREATE Demo.
    METHODS read FOR READ
      IMPORTING keys FOR READ Demo RESULT result.
    METHODS lock FOR LOCK
      IMPORTING keys FOR LOCK Demo.
ENDCLASS.

CLASS lhc_demo IMPLEMENTATION.

  METHOD get_global_authorizations.
    result-%create = if_abap_behv=>auth-allowed.
  ENDMETHOD.

  METHOD create.
    DATA lv_exists TYPE abap_bool.
    LOOP AT entities INTO DATA(ls_e).
      CLEAR lv_exists.
      SELECT SINGLE @abap_true FROM zat_cih_ce WHERE id = @ls_e-Id INTO @lv_exists.
      IF lv_exists = abap_true OR line_exists( lcl_buffer=>mt_create[ id = ls_e-Id ] ).
        APPEND VALUE #( %cid = ls_e-%cid ) TO failed-demo.
        APPEND VALUE #( %cid = ls_e-%cid
                        %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                                      text     = |Id { ls_e-Id } already exists| ) )
               TO reported-demo.
        CONTINUE.
      ENDIF.
      APPEND VALUE #( id = ls_e-Id text = ls_e-Text ) TO lcl_buffer=>mt_create.
      APPEND VALUE #( %cid = ls_e-%cid Id = ls_e-Id ) TO mapped-demo.
    ENDLOOP.
  ENDMETHOD.

  METHOD read.
    LOOP AT keys INTO DATA(ls_k).
      READ TABLE lcl_buffer=>mt_create INTO DATA(ls_b) WITH KEY id = ls_k-Id.
      IF sy-subrc <> 0.
        SELECT SINGLE * FROM zat_cih_ce WHERE id = @ls_k-Id INTO @ls_b.
      ENDIF.
      IF sy-subrc = 0.
        APPEND VALUE #( Id = ls_b-id Text = ls_b-text Source = 'BDEF_READ' ) TO result.
      ELSE.
        APPEND VALUE #( %tky = ls_k-%tky ) TO failed-demo.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  METHOD lock.
  ENDMETHOD.

ENDCLASS.

CLASS lsc_demo DEFINITION INHERITING FROM cl_abap_behavior_saver.
  PROTECTED SECTION.
    METHODS finalize          REDEFINITION.
    METHODS check_before_save REDEFINITION.
    METHODS save              REDEFINITION.
    METHODS cleanup           REDEFINITION.
    METHODS cleanup_finalize  REDEFINITION.
ENDCLASS.

CLASS lsc_demo IMPLEMENTATION.

  METHOD finalize.
  ENDMETHOD.

  METHOD check_before_save.
  ENDMETHOD.

  METHOD save.
    INSERT zat_cih_ce FROM TABLE @lcl_buffer=>mt_create.
  ENDMETHOD.

  METHOD cleanup.
    CLEAR lcl_buffer=>mt_create.
  ENDMETHOD.

  METHOD cleanup_finalize.
  ENDMETHOD.

ENDCLASS.
