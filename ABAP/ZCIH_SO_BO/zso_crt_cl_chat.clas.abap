CLASS zso_crt_cl_chat DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
ENDCLASS.



CLASS ZSO_CRT_CL_CHAT IMPLEMENTATION.


  METHOD if_oo_adt_classrun~main.
    " 채팅에서 받은 입력값. 실행할 때마다 이 블록만 바꾼다.
    DATA(ls_header) = VALUE zso_crt_cl_create=>ty_header(
      sales_order_type     = 'TA'
      sales_organization   = '1010'
      distribution_channel = '10'
      division             = '00'
      sold_to_party        = '0010100003'
      customer_po          = 'ZSO_CRT_TEST'
      requested_date       = '' ).
    DATA(lt_items) = VALUE zso_crt_cl_create=>ty_items(
      ( product = 'TG12' quantity = 1 unit = 'ST' plant = '1010' ) ).

    DATA(ls_result) = zso_crt_cl_create=>create_order( is_header = ls_header it_items = lt_items ).

    IF ls_result-success = abap_true.
      out->write( |판매오더 { ls_result-sales_order } 생성됨| ).
    ELSE.
      out->write( |생성 실패| ).
      LOOP AT ls_result-messages INTO DATA(lv_msg).
        out->write( lv_msg ).
      ENDLOOP.
    ENDIF.
  ENDMETHOD.
ENDCLASS.
