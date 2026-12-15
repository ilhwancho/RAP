"! 커스텀 엔티티 범용 쿼리 처리 중 오류 (동적 SQL 오류 등을 감싸서 RAP 로 전달)
CLASS zcx_cih_ce_query DEFINITION
  PUBLIC
  INHERITING FROM cx_rap_query_provider
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    DATA mv_text TYPE string READ-ONLY.

    METHODS constructor
      IMPORTING
        iv_text  TYPE string OPTIONAL
        previous LIKE previous OPTIONAL.

    METHODS if_message~get_text REDEFINITION.
ENDCLASS.


CLASS zcx_cih_ce_query IMPLEMENTATION.

  METHOD constructor ##ADT_SUPPRESS_GENERATION.
    super->constructor( previous = previous ).
    mv_text = iv_text.
  ENDMETHOD.

  METHOD if_message~get_text.
    IF mv_text IS NOT INITIAL.
      result = mv_text.
    ELSEIF previous IS BOUND.
      result = previous->get_text( ).
    ELSE.
      result = super->if_message~get_text( ).
    ENDIF.
  ENDMETHOD.

ENDCLASS.
