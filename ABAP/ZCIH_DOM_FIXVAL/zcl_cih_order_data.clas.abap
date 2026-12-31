"! Test data for ZC_ORDER (run with F9 / classrun)
CLASS zcl_cih_order_data DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
ENDCLASS.

CLASS zcl_cih_order_data IMPLEMENTATION.
  METHOD if_oo_adt_classrun~main.
    DATA lt_order TYPE STANDARD TABLE OF zat_cih_order WITH EMPTY KEY.
    lt_order = VALUE #( ( order_id = 'O001' status = 'N' order_type = 'STD' )
                        ( order_id = 'O002' status = 'P' order_type = 'RET' )
                        ( order_id = 'O003' status = 'C' order_type = 'RUSH' ) ).
    MODIFY zat_cih_order FROM TABLE @lt_order.
    out->write( |{ sy-dbcnt } rows, langu { sy-langu }| ).
  ENDMETHOD.
ENDCLASS.
