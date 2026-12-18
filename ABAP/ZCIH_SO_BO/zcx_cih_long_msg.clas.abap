"! 시험용: RAP 메시지 길이 한도 실측 (docs/rap-internals/10-message-length.md)
"! - P1~P4 는 STRING 속성 → 기본 get_text 에서는 각 50자로 잘림 (sy-msgv)
"! - FULL_TEXT 를 주면 get_text( ) 를 재정의해 그대로 돌려준다 (오류 응답 경로 확인용)
CLASS zcx_cih_long_msg DEFINITION
  PUBLIC
  INHERITING FROM cx_no_check
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_abap_behv_message.

    CONSTANTS:
      BEGIN OF four_vars,
        msgid TYPE symsgid VALUE 'ZCIH_MSGLEN3',
        msgno TYPE symsgno VALUE '003',
        attr1 TYPE scx_attrname VALUE 'P1',
        attr2 TYPE scx_attrname VALUE 'P2',
        attr3 TYPE scx_attrname VALUE 'P3',
        attr4 TYPE scx_attrname VALUE 'P4',
      END OF four_vars.

    DATA p1 TYPE string READ-ONLY.
    DATA p2 TYPE string READ-ONLY.
    DATA p3 TYPE string READ-ONLY.
    DATA p4 TYPE string READ-ONLY.
    DATA full_text TYPE string READ-ONLY.

    METHODS constructor
      IMPORTING
        textid    LIKE if_t100_message=>t100key OPTIONAL
        previous  LIKE previous OPTIONAL
        severity  TYPE if_abap_behv_message=>t_severity DEFAULT if_abap_behv_message=>severity-error
        p1        TYPE string OPTIONAL
        p2        TYPE string OPTIONAL
        p3        TYPE string OPTIONAL
        p4        TYPE string OPTIONAL
        full_text TYPE string OPTIONAL.

    METHODS if_message~get_text REDEFINITION.

  PROTECTED SECTION.
  PRIVATE SECTION.
ENDCLASS.


CLASS zcx_cih_long_msg IMPLEMENTATION.

  METHOD constructor ##ADT_SUPPRESS_GENERATION.
    super->constructor( previous = previous ).
    me->p1 = p1.
    me->p2 = p2.
    me->p3 = p3.
    me->p4 = p4.
    me->full_text = full_text.
    if_abap_behv_message~m_severity = severity.
    CLEAR me->textid.
    IF textid IS INITIAL.
      if_t100_message~t100key = four_vars.
    ELSE.
      if_t100_message~t100key = textid.
    ENDIF.
  ENDMETHOD.

  METHOD if_message~get_text.
    IF full_text IS NOT INITIAL.
      result = full_text.
    ELSE.
      result = super->if_message~get_text( ).
    ENDIF.
  ENDMETHOD.

ENDCLASS.
