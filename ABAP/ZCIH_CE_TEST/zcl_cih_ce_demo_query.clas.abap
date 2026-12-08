CLASS zcl_cih_ce_demo_query DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_rap_query_provider.
ENDCLASS.

CLASS zcl_cih_ce_demo_query IMPLEMENTATION.

  METHOD if_rap_query_provider~select.
    DATA lt_ranges TYPE if_rap_query_filter=>tt_name_range_pairs.
    DATA lr_id     TYPE RANGE OF zat_cih_ce-id.
    DATA lt_result TYPE STANDARD TABLE OF zr_cih_ce_demo WITH EMPTY KEY.

    TRY.
        lt_ranges = io_request->get_filter( )->get_as_ranges( ).
      CATCH cx_rap_query_filter_no_range.
        CLEAR lt_ranges.
    ENDTRY.
    LOOP AT lt_ranges INTO DATA(ls_range) WHERE name = 'ID'.
      lr_id = CORRESPONDING #( ls_range-range ).
    ENDLOOP.

    SELECT id, text FROM zat_cih_ce WHERE id IN @lr_id ORDER BY id INTO TABLE @DATA(lt_db).
    lt_result = VALUE #( FOR d IN lt_db ( Id = d-id Text = d-text Source = 'QUERY' ) ).
    " 실측용: Id 가 'X' 로 시작하면 query 가 못 찾은 것처럼 동작 (POST 응답 재조회 실패 재현)
    DELETE lt_result WHERE Id CP 'X*'.

    IF io_request->is_total_numb_of_rec_requested( ).
      io_response->set_total_number_of_records( lines( lt_result ) ).
    ENDIF.

    IF io_request->is_data_requested( ).
      DATA(lv_offset) = io_request->get_paging( )->get_offset( ).
      DATA(lv_size)   = io_request->get_paging( )->get_page_size( ).
      IF lv_offset > 0.
        DELETE lt_result TO lv_offset.
      ENDIF.
      IF lv_size <> if_rap_query_paging=>page_size_unlimited AND lines( lt_result ) > lv_size.
        DATA(lv_from) = lv_size + 1.
        DELETE lt_result FROM lv_from.
      ENDIF.
      io_response->set_data( lt_result ).
    ENDIF.
  ENDMETHOD.

ENDCLASS.
