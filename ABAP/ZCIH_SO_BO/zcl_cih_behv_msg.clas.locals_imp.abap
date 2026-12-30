"! RAP 메시지 객체 (CL_ABAP_BEHV 의 lcl_abap_behv_msg 와 같은 방식)
CLASS lcl_msg DEFINITION INHERITING FROM cx_no_check FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_abap_behv_message.

    METHODS constructor
      IMPORTING textid   TYPE scx_t100key
                severity TYPE if_abap_behv_message=>t_severity
                vars     TYPE zcl_cih_behv_msg=>ty_vars.
ENDCLASS.

CLASS lcl_msg IMPLEMENTATION.
  METHOD constructor.
    super->constructor( ).
    CLEAR me->textid.
    if_t100_message~t100key = textid.
    if_t100_dyn_msg~msgty = SWITCH #( severity
                              WHEN if_abap_behv_message=>severity-error       THEN 'E'
                              WHEN if_abap_behv_message=>severity-warning     THEN 'W'
                              WHEN if_abap_behv_message=>severity-information THEN 'I'
                              ELSE 'S' ).
    if_t100_dyn_msg~msgv1 = vars-v1.
    if_t100_dyn_msg~msgv2 = vars-v2.
    if_t100_dyn_msg~msgv3 = vars-v3.
    if_t100_dyn_msg~msgv4 = vars-v4.
    if_abap_behv_message~m_severity = severity.
  ENDMETHOD.
ENDCLASS.
