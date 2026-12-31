"! 도메인 고정값 공용 값 도움말 (커스텀 엔티티 ZI_DOMAIN_FIX_VAL 의 쿼리 구현)
"! 필터의 DataElement 값으로 고정값을 읽고, $filter/$search/$orderby/$top/$skip/$count 는
"! ZCL_CIH_CE_QUERY_HELPER 가 내부 테이블에 적용한다.
CLASS zcl_domain_fix_val DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_rap_query_provider.

  PRIVATE SECTION.
    TYPES tt_result TYPE STANDARD TABLE OF zi_domain_fix_val WITH EMPTY KEY.

    "! 필터 트리에서 "DataElement = 값" 비교의 값을 모두 모은다.
    "! 실제 조건 판정은 헬퍼의 WHERE 가 다시 하므로 여기서는 읽을 후보만 정하면 된다.
    CLASS-METHODS collect_data_elements
      IMPORTING io_node  TYPE REF TO if_rap_query_filter_tree_node
      CHANGING  ct_names TYPE string_table.

    CLASS-METHODS read_fixed_values
      IMPORTING iv_data_element  TYPE string
      RETURNING VALUE(rt_result) TYPE tt_result.
ENDCLASS.


CLASS zcl_domain_fix_val IMPLEMENTATION.

  METHOD if_rap_query_provider~select.
    DATA lt_names  TYPE string_table.
    DATA lt_result TYPE tt_result.

    DATA(lo_tree) = io_request->get_filter( )->get_as_tree( ).
    IF lo_tree IS BOUND.
      collect_data_elements( EXPORTING io_node  = lo_tree->get_root_node( )
                             CHANGING  ct_names = lt_names ).
    ENDIF.
    SORT lt_names.
    DELETE ADJACENT DUPLICATES FROM lt_names.

    LOOP AT lt_names INTO DATA(lv_name).
      APPEND LINES OF read_fixed_values( lv_name ) TO lt_result.
    ENDLOOP.

    zcl_cih_ce_query_helper=>select_from_itab(
      io_request         = io_request
      io_response        = io_response
      it_data            = lt_result
      it_search_elements = VALUE #( ( `LOW` ) ( `DESCRIPTION` ) ) ).
  ENDMETHOD.


  METHOD collect_data_elements.
    IF io_node IS NOT BOUND.
      RETURN.
    ENDIF.

    CASE io_node->get_type( ).
      WHEN if_rap_query_filter_tree_types=>node_types-identifier
        OR if_rap_query_filter_tree_types=>node_types-value.
        RETURN.

      WHEN if_rap_query_filter_tree_types=>node_types-equals.
        DATA lv_identifier TYPE string.
        DATA lv_value      TYPE string.
        " 식별자/값의 순서는 보장되지 않는다
        LOOP AT io_node->get_children( ) INTO DATA(lo_operand).
          DATA(lv_type) = lo_operand->get_type( ).
          IF lv_type <> if_rap_query_filter_tree_types=>node_types-identifier
             AND lv_type <> if_rap_query_filter_tree_types=>node_types-value.
            CONTINUE.
          ENDIF.
          DATA(lr_value) = lo_operand->get_value( ).
          ASSIGN lr_value->* TO FIELD-SYMBOL(<lv_value>).
          IF lv_type = if_rap_query_filter_tree_types=>node_types-identifier.
            lv_identifier = to_upper( CONV string( <lv_value> ) ).
          ELSE.
            lv_value = <lv_value>.
          ENDIF.
        ENDLOOP.
        IF lv_identifier = 'DATAELEMENT' AND lv_value IS NOT INITIAL.
          APPEND lv_value TO ct_names.
        ENDIF.

      WHEN OTHERS.
        LOOP AT io_node->get_children( ) INTO DATA(lo_child).
          collect_data_elements( EXPORTING io_node  = lo_child
                                 CHANGING  ct_names = ct_names ).
        ENDLOOP.
    ENDCASE.
  ENDMETHOD.


  METHOD read_fixed_values.
    " 없는 이름은 클래식 예외라 CATCH cx_root 로 안 잡힌다 → EXCEPTIONS 필수 (없으면 덤프)
    cl_abap_typedescr=>describe_by_name( EXPORTING  p_name         = to_upper( iv_data_element )
                                         RECEIVING  p_descr_ref    = DATA(lo_type)
                                         EXCEPTIONS type_not_found = 1
                                                    OTHERS         = 2 ).
    IF sy-subrc <> 0 OR lo_type IS NOT INSTANCE OF cl_abap_elemdescr.
      RETURN.
    ENDIF.

    CAST cl_abap_elemdescr( lo_type )->get_ddic_fixed_values(
      EXPORTING  p_langu        = sy-langu
      RECEIVING  p_fixed_values = DATA(lt_fixed_values)
      EXCEPTIONS not_found      = 1
                 no_ddic_type   = 2
                 OTHERS         = 3 ).
    IF sy-subrc <> 0.
      RETURN.
    ENDIF.

    LOOP AT lt_fixed_values INTO DATA(ls_fixed_value).
      APPEND VALUE #( DataElement   = iv_data_element
                      ValuePosition = sy-tabix
                      Low           = ls_fixed_value-low
                      High          = ls_fixed_value-high
                      Description   = ls_fixed_value-ddtext ) TO rt_result.
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
