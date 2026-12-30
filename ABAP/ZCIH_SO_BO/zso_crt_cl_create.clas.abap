CLASS zso_crt_cl_create DEFINITION
  PUBLIC
  FINAL
  CREATE PRIVATE.

  PUBLIC SECTION.
    TYPES:
      BEGIN OF ty_header,
        sales_order_type     TYPE c LENGTH 4,
        sales_organization   TYPE c LENGTH 4,
        distribution_channel TYPE c LENGTH 2,
        division             TYPE c LENGTH 2,
        sold_to_party        TYPE c LENGTH 10,
        customer_po          TYPE c LENGTH 35,
        requested_date       TYPE d,
      END OF ty_header,
      BEGIN OF ty_item,
        product  TYPE c LENGTH 40,
        quantity TYPE p LENGTH 7 DECIMALS 3,
        unit     TYPE c LENGTH 3,
        plant    TYPE c LENGTH 4,
      END OF ty_item,
      ty_items TYPE STANDARD TABLE OF ty_item WITH EMPTY KEY,
      BEGIN OF ty_result,
        success     TYPE abap_bool,
        sales_order TYPE c LENGTH 10,
        messages    TYPE string_table,
      END OF ty_result.

    "! 입력 검증만 한다. 오류 메시지 목록을 돌려준다.
    CLASS-METHODS validate
      IMPORTING is_header          TYPE ty_header
                it_items           TYPE ty_items
      RETURNING VALUE(rt_messages) TYPE string_table.

    "! I_SalesOrderTP로 판매오더를 만들고 저장한다.
    CLASS-METHODS create_order
      IMPORTING is_header        TYPE ty_header
                it_items         TYPE ty_items
      RETURNING VALUE(rs_result) TYPE ty_result.
ENDCLASS.



CLASS ZSO_CRT_CL_CREATE IMPLEMENTATION.


  METHOD validate.
    IF is_header-sales_order_type IS INITIAL.
      APPEND |판매오더유형을 입력하세요.| TO rt_messages.
    ENDIF.
    IF is_header-sales_organization IS INITIAL.
      APPEND |판매조직을 입력하세요.| TO rt_messages.
    ENDIF.
    IF is_header-distribution_channel IS INITIAL.
      APPEND |유통경로를 입력하세요.| TO rt_messages.
    ENDIF.
    IF is_header-division IS INITIAL.
      APPEND |제품군을 입력하세요.| TO rt_messages.
    ENDIF.
    IF is_header-sold_to_party IS INITIAL.
      APPEND |판매처를 입력하세요.| TO rt_messages.
    ENDIF.
    IF it_items IS INITIAL.
      APPEND |품목을 1건 이상 입력하세요.| TO rt_messages.
    ENDIF.
    LOOP AT it_items INTO DATA(ls_item).
      DATA(lv_idx) = sy-tabix.
      IF ls_item-product IS INITIAL.
        APPEND |{ lv_idx }번 품목: 자재를 입력하세요.| TO rt_messages.
      ENDIF.
      IF ls_item-quantity <= 0.
        APPEND |{ lv_idx }번 품목: 수량은 0보다 커야 합니다.| TO rt_messages.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.


  METHOD create_order.
    rs_result-messages = validate( is_header = is_header it_items = it_items ).
    IF rs_result-messages IS NOT INITIAL.
      RETURN.
    ENDIF.

    DATA lt_item_create TYPE TABLE FOR CREATE i_salesordertp\_item.
    APPEND INITIAL LINE TO lt_item_create ASSIGNING FIELD-SYMBOL(<ls_create>).
    <ls_create>-%cid_ref = 'H1'.

    LOOP AT it_items INTO DATA(ls_item).
      APPEND VALUE #(
        %cid                  = |I{ sy-tabix }|
        product               = ls_item-product
        requestedquantity     = ls_item-quantity
        requestedquantityunit = ls_item-unit
        plant                 = ls_item-plant
        %control = VALUE #(
          product               = if_abap_behv=>mk-on
          requestedquantity     = if_abap_behv=>mk-on
          requestedquantityunit = COND #( WHEN ls_item-unit IS NOT INITIAL THEN if_abap_behv=>mk-on )
          plant                 = COND #( WHEN ls_item-plant IS NOT INITIAL THEN if_abap_behv=>mk-on ) )
      ) TO <ls_create>-%target.
    ENDLOOP.

    MODIFY ENTITIES OF i_salesordertp
      ENTITY salesorder
        CREATE FIELDS ( salesordertype salesorganization distributionchannel
                        organizationdivision soldtoparty purchaseorderbycustomer )
          WITH VALUE #( ( %cid                    = 'H1'
                          salesordertype          = is_header-sales_order_type
                          salesorganization       = is_header-sales_organization
                          distributionchannel     = is_header-distribution_channel
                          organizationdivision    = is_header-division
                          soldtoparty             = is_header-sold_to_party
                          purchaseorderbycustomer = is_header-customer_po ) )
        CREATE BY \_item
          FIELDS ( product requestedquantity requestedquantityunit plant )
          WITH lt_item_create
      MAPPED DATA(ls_mapped)
      FAILED DATA(ls_failed)
      REPORTED DATA(ls_reported).

    IF ls_failed IS INITIAL AND is_header-requested_date IS NOT INITIAL.
      MODIFY ENTITIES OF i_salesordertp
        ENTITY salesorder
          UPDATE FIELDS ( requesteddeliverydate )
            WITH VALUE #( ( %cid_ref              = 'H1'
                            requesteddeliverydate = is_header-requested_date ) )
        FAILED ls_failed
        REPORTED ls_reported.
    ENDIF.

    IF ls_failed IS NOT INITIAL.
      DATA(lt_rep_h) = ls_reported-salesorder.
      DATA(lt_rep_i) = ls_reported-salesorderitem.
      DATA(lt_rep_s) = ls_reported-salesorderscheduleline.
      DATA(lt_rep_p) = ls_reported-salesorderpartner.
      LOOP AT lt_rep_h INTO DATA(ls_rep_h).
        APPEND |헤더: { ls_rep_h-%msg->if_message~get_text( ) }| TO rs_result-messages.
      ENDLOOP.
      LOOP AT lt_rep_i INTO DATA(ls_rep_i).
        APPEND |품목: { ls_rep_i-%msg->if_message~get_text( ) }| TO rs_result-messages.
      ENDLOOP.
      LOOP AT lt_rep_s INTO DATA(ls_rep_s).
        APPEND |일정: { ls_rep_s-%msg->if_message~get_text( ) }| TO rs_result-messages.
      ENDLOOP.
      LOOP AT lt_rep_p INTO DATA(ls_rep_p).
        APPEND |파트너: { ls_rep_p-%msg->if_message~get_text( ) }| TO rs_result-messages.
      ENDLOOP.
      IF rs_result-messages IS INITIAL.
        APPEND |판매오더 생성에 실패했습니다.| TO rs_result-messages.
      ENDIF.
      ROLLBACK ENTITIES.
      RETURN.
    ENDIF.

    COMMIT ENTITIES
      RESPONSE OF i_salesordertp
      FAILED DATA(ls_commit_failed)
      REPORTED DATA(ls_commit_reported).
    IF ls_commit_failed IS NOT INITIAL.
      DATA(lt_rep_c) = ls_commit_reported-salesorder.
      LOOP AT lt_rep_c INTO DATA(ls_rep_c).
        APPEND ls_rep_c-%msg->if_message~get_text( ) TO rs_result-messages.
      ENDLOOP.
      IF rs_result-messages IS INITIAL.
        APPEND |저장 중 오류가 발생했습니다.| TO rs_result-messages.
      ENDIF.
      RETURN.
    ENDIF.

    READ TABLE ls_mapped-salesorder INDEX 1 INTO DATA(ls_map).
    IF sy-subrc = 0.
      CONVERT KEY OF i_salesordertp
        FROM ls_map-%pid
        TO DATA(ls_key).
      rs_result-sales_order = ls_key-salesorder.
    ENDIF.
    rs_result-success = xsdbool( rs_result-sales_order IS NOT INITIAL ).
  ENDMETHOD.
ENDCLASS.
