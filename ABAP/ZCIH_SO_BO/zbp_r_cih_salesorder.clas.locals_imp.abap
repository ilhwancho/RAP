CLASS ltc_accept_order DEFINITION DEFERRED FOR TESTING.

CLASS lhc_salesorder DEFINITION INHERITING FROM cl_abap_behavior_handler FRIENDS ltc_accept_order.
  PRIVATE SECTION.
    CONSTANTS:
      BEGIN OF c_status,
        open     TYPE c LENGTH 1 VALUE 'O',
        accepted TYPE c LENGTH 1 VALUE 'A',
        rejected TYPE c LENGTH 1 VALUE 'X',
      END OF c_status,
      c_default_currency TYPE c LENGTH 5 VALUE 'KRW'.

    METHODS get_global_authorizations FOR GLOBAL AUTHORIZATION
      IMPORTING REQUEST requested_authorizations FOR SalesOrder RESULT result.

    METHODS get_instance_features FOR INSTANCE FEATURES
      IMPORTING keys REQUEST requested_features FOR SalesOrder RESULT result.

    METHODS acceptOrder FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~acceptOrder RESULT result.

    METHODS rejectOrder FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~rejectOrder RESULT result.

    METHODS recalcTotalAmount FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~recalcTotalAmount.

    METHODS testFlatParam FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~testFlatParam.

    METHODS testDeepParam FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~testDeepParam.

    METHODS processByFilter FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~processByFilter RESULT result.

    METHODS selectByFilter FOR MODIFY
      IMPORTING keys FOR ACTION SalesOrder~selectByFilter RESULT result.

    METHODS setSalesOrderID FOR DETERMINE ON SAVE
      IMPORTING keys FOR SalesOrder~setSalesOrderID.

    METHODS setInitialValues FOR DETERMINE ON MODIFY
      IMPORTING keys FOR SalesOrder~setInitialValues.

    METHODS validateCustomer FOR VALIDATE ON SAVE
      IMPORTING keys FOR SalesOrder~validateCustomer.

    METHODS validateDates FOR VALIDATE ON SAVE
      IMPORTING keys FOR SalesOrder~validateDates.
ENDCLASS.

CLASS lhc_salesorder IMPLEMENTATION.

  METHOD get_global_authorizations.
    result = VALUE #( %create             = if_abap_behv=>auth-allowed
                      %update             = if_abap_behv=>auth-allowed
                      %delete             = if_abap_behv=>auth-allowed
                      %action-acceptOrder = if_abap_behv=>auth-allowed
                      %action-rejectOrder = if_abap_behv=>auth-allowed
                      %action-Edit        = if_abap_behv=>auth-allowed
                      %action-testFlatParam = if_abap_behv=>auth-allowed
                      %action-testDeepParam = if_abap_behv=>auth-allowed
                      %action-processByFilter = if_abap_behv=>auth-allowed
                      %action-selectByFilter = if_abap_behv=>auth-allowed ).
  ENDMETHOD.

  METHOD get_instance_features.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( OverallStatus ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders)
      FAILED failed.

    result = VALUE #( FOR order IN orders
                      ( %tky                = order-%tky
                        %action-acceptOrder = COND #( WHEN order-OverallStatus = c_status-accepted
                                                      THEN if_abap_behv=>fc-o-disabled
                                                      ELSE if_abap_behv=>fc-o-enabled )
                        %action-rejectOrder = COND #( WHEN order-OverallStatus = c_status-rejected
                                                      THEN if_abap_behv=>fc-o-disabled
                                                      ELSE if_abap_behv=>fc-o-enabled )
                        " 승인된 오더에는 아이템 추가 불가 (create-by-association 동적 제어)
                        %assoc-_Item        = COND #( WHEN order-OverallStatus = c_status-accepted
                                                      THEN if_abap_behv=>fc-o-disabled
                                                      ELSE if_abap_behv=>fc-o-enabled ) ) ).
  ENDMETHOD.

  METHOD acceptOrder.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( CustomerID TotalAmount CurrencyCode ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders_in).

    " 신용한도 체크는 별도 클래스에 위임 (zcl_cih_credit_check)
    DATA(lo_credit) = zcl_cih_credit_check=>create( ).
    DATA lt_update TYPE TABLE FOR UPDATE zr_cih_salesorder\\SalesOrder.

    LOOP AT orders_in INTO DATA(order_in).
      TRY.
          lo_credit->check( iv_customer = order_in-CustomerID
                            iv_amount   = order_in-TotalAmount
                            iv_currency = order_in-CurrencyCode ).
          APPEND VALUE #( %tky = order_in-%tky OverallStatus = c_status-accepted ) TO lt_update.
        CATCH zcx_cih_credit INTO DATA(lx_credit).            " 한도 초과 / 미등록 고객
          APPEND VALUE #( %tky = order_in-%tky ) TO failed-salesorder.
          APPEND VALUE #( %tky = order_in-%tky
                          %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                                        text     = lx_credit->get_text( ) ) )
                 TO reported-salesorder.
      ENDTRY.
    ENDLOOP.

    CHECK lt_update IS NOT INITIAL.

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        UPDATE FIELDS ( OverallStatus ) WITH lt_update.

    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        ALL FIELDS WITH CORRESPONDING #( lt_update )
      RESULT DATA(orders).

    result = VALUE #( FOR order IN orders ( %tky = order-%tky %param = order ) ).

    " 시험용: 인스턴스에 묶인 transition 메시지 (OData 메시지 경로 확인, docs/rap-internals/07)
    LOOP AT orders INTO DATA(order_ok).
      APPEND VALUE #( %tky = order_ok-%tky
                      %msg = new_message_with_text(
                               severity = if_abap_behv_message=>severity-success
                               text     = |Order { order_ok-SalesOrderID } accepted| ) ) TO reported-salesorder.
    ENDLOOP.
  ENDMETHOD.

  METHOD rejectOrder.
    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        UPDATE FIELDS ( OverallStatus )
        WITH VALUE #( FOR key IN keys ( %tky = key-%tky OverallStatus = c_status-rejected ) ).

    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        ALL FIELDS WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    result = VALUE #( FOR order IN orders ( %tky = order-%tky %param = order ) ).
  ENDMETHOD.

  METHOD recalcTotalAmount.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( TotalAmount ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders)
      ENTITY SalesOrder BY \_Item
        FIELDS ( ParentUUID NetAmount ) WITH CORRESPONDING #( keys )
      RESULT DATA(items).

    LOOP AT orders ASSIGNING FIELD-SYMBOL(<order>).
      <order>-TotalAmount = 0.
      LOOP AT items INTO DATA(item) WHERE %is_draft  = <order>-%is_draft
                                      AND ParentUUID = <order>-SalesOrderUUID.
        <order>-TotalAmount += item-NetAmount.
      ENDLOOP.
    ENDLOOP.

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        UPDATE FIELDS ( TotalAmount )
        WITH CORRESPONDING #( orders ).
  ENDMETHOD.

  METHOD testFlatParam.
    " 시험용: 받은 파라미터를 메시지로 돌려준다
    LOOP AT keys INTO DATA(key).
      APPEND VALUE #( %cid = key-%cid
                      %msg = new_message_with_text(
                               severity = if_abap_behv_message=>severity-information
                               text     = |flat: Quantity={ key-%param-Quantity } Remark={ key-%param-Remark }| ) )
             TO reported-salesorder.
    ENDLOOP.
  ENDMETHOD.

  METHOD testDeepParam.
    LOOP AT keys INTO DATA(key).
      APPEND VALUE #( %cid = key-%cid
                      %msg = new_message_with_text(
                               severity = if_abap_behv_message=>severity-information
                               text     = |deep: Quantity={ key-%param-Quantity } Remark={ key-%param-Remark } | &&
                                          |Items={ lines( key-%param-_Item ) } | &&
                                          |Products={ REDUCE string( INIT s = `` FOR i IN key-%param-_Item NEXT s = s && i-ProductID && `;` ) }| ) )
             TO reported-salesorder.
    ENDLOOP.
  ENDMETHOD.

  METHOD processByFilter.
    " FE 커스텀 액션이 테이블 바인딩 필터를 range JSON 으로 보낸다 (페이징 밖 전체 대상).
    " 1) JSON → range (모르는 필드·연산자·값은 에러)  2) 화면과 같은 ZC_ 뷰에서 활성 인스턴스 조회
    " 3) 화면 OData $count 와 건수 비교  4) 처리
    LOOP AT keys INTO DATA(key).
      zcl_cih_so_filter=>parse( EXPORTING iv_json   = key-%param-FilterJson
                                IMPORTING es_ranges = DATA(ls_ranges)
                                          ev_error  = DATA(lv_error) ).
      DATA(lt_target) = VALUE zcl_cih_so_filter=>tt_key( ).
      IF lv_error IS INITIAL.
        lt_target = zcl_cih_so_filter=>select_keys( ls_ranges ).
        IF lines( lt_target ) <> key-%param-ExpectedCount.
          " 화면과 다른 대상을 처리하지 않도록 중단 (메시지는 50자에서 잘리므로 짧게)
          lv_error = |건수 불일치(화면 { key-%param-ExpectedCount }/백엔드 { lines( lt_target ) }) - 처리 안 함|.
        ENDIF.
      ENDIF.

      IF lv_error IS NOT INITIAL.
        APPEND VALUE #( %cid = key-%cid %fail-cause = if_abap_behv=>cause-unspecific ) TO failed-salesorder.
        APPEND VALUE #( %cid = key-%cid
                        %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                                      text     = lv_error ) ) TO reported-salesorder.
        CONTINUE.
      ENDIF.

      " ▼ 실제 일괄 처리 자리 (예시는 대상 확인만 한다).
      "   lt_target 의 키로 MODIFY ENTITIES IN LOCAL MODE ... 하거나,
      "   대량이면 ls_ranges(또는 FilterJson)를 넘겨 Application Job 을 예약한다 (ABAP/ZCIH_APJ_DEMO).
      DATA(lv_ids) = ``.
      LOOP AT lt_target INTO DATA(ls_target) TO 20.
        lv_ids = COND #( WHEN lv_ids IS INITIAL THEN |{ ls_target-salesorderid }| ELSE |{ lv_ids }, { ls_target-salesorderid }| ).
      ENDLOOP.

      APPEND VALUE #( %cid   = key-%cid
                      %param = VALUE #( MatchedCount = lines( lt_target ) SalesOrderIDs = lv_ids ) ) TO result.
      APPEND VALUE #( %cid = key-%cid
                      %msg = new_message_with_text( severity = if_abap_behv_message=>severity-success
                                                    text     = |필터 대상 { lines( lt_target ) }건 확인| ) ) TO reported-salesorder.
    ENDLOOP.
  ENDMETHOD.

  METHOD selectByFilter.
    " FE 커스텀 액션(SelectionAction.js)이 테이블 필터를 FIELD/SIGN/OPT/LOW/HIGH 행으로 보낸다.
    " 행 테이블(%param)을 그대로 ZCL_CIH_RANGE_TO_WHERE 로 WHERE 문자열로 바꿔 화면과 같은 ZC_ 뷰를 조회.
    LOOP AT keys INTO DATA(key).
      DATA(lt_sel) = key-%param-_Selection.
      DATA(lv_error) = ``.
      DATA lt_ids TYPE STANDARD TABLE OF zc_cih_salesorder-salesorderid WITH EMPTY KEY.
      CLEAR lt_ids.

      " 금액(curr)은 통화 소수점에 따라 DB 내부값이 다르다 (KRW 6000 → 60.00).
      " 통화 조건이 I EQ 1건일 때만 변환하고, 아니면 에러 (docs/fe/filterbar-to-range-action.md)
      DATA lv_has_amount TYPE abap_bool.
      DATA lv_currency TYPE zc_cih_salesorder-currencycode.
      DATA lv_cur_rows TYPE i.
      CLEAR: lv_has_amount, lv_currency, lv_cur_rows.
      LOOP AT lt_sel INTO DATA(ls_sel).
        CASE to_upper( ls_sel-Field ).
          WHEN 'TOTALAMOUNT'.
            lv_has_amount = abap_true.
          WHEN 'CURRENCYCODE'.
            lv_cur_rows += 1.
            IF ls_sel-Sign = 'I' AND ls_sel-Opt = 'EQ'.
              lv_currency = ls_sel-Low.
            ENDIF.
        ENDCASE.
      ENDLOOP.
      IF lv_has_amount = abap_true.
        IF lv_cur_rows <> 1 OR lv_currency IS INITIAL.
          lv_error = |금액 조건에는 통화 EQ 1건이 필요합니다|.
        ELSE.
          SELECT SINGLE Decimals FROM I_Currency WHERE Currency = @lv_currency INTO @DATA(lv_decimals).
          IF sy-subrc <> 0.
            lv_error = |알 수 없는 통화 { lv_currency }|.
          ELSE.
            DATA(lv_factor) = ipow( base = CONV decfloat34( 10 ) exp = 2 - lv_decimals ).
            LOOP AT lt_sel ASSIGNING FIELD-SYMBOL(<ls_amt>) WHERE Field CS 'AMOUNT'.
              CHECK to_upper( <ls_amt>-Field ) = 'TOTALAMOUNT'.
              TRY.
                  DATA(lv_low)  = CONV decfloat34( condense( <ls_amt>-Low ) ) / lv_factor.
                  DATA(lv_high) = COND decfloat34( WHEN <ls_amt>-High IS NOT INITIAL
                                                   THEN CONV decfloat34( condense( <ls_amt>-High ) ) / lv_factor ).
                CATCH cx_sy_conversion_error.
                  lv_error = |금액 값이 숫자가 아닙니다|.
                  EXIT.
              ENDTRY.
              " 내부값은 소수 2자리: 넘치면 반올림되어 조건이 바뀌므로 에러
              IF frac( lv_low * 100 ) <> 0 OR frac( lv_high * 100 ) <> 0.
                lv_error = |금액이 { lv_currency } 소수 자릿수를 넘습니다|.
                EXIT.
              ENDIF.
              <ls_amt>-Low  = |{ lv_low }|.
              <ls_amt>-High = COND #( WHEN <ls_amt>-High IS NOT INITIAL THEN |{ lv_high }| ).
            ENDLOOP.
          ENDIF.
        ENDIF.
      ENDIF.

      IF lv_error IS INITIAL.
        TRY.
            DATA(lv_where) = zcl_cih_range_to_where=>convert( it_selection = lt_sel
                                                              iv_entity    = 'ZC_CIH_SALESORDER' ).
            SELECT salesorderid FROM zc_cih_salesorder
              WHERE (lv_where)
              ORDER BY salesorderid
              INTO TABLE @lt_ids.
            " 화면($count)과 다른 대상을 처리하지 않도록 중단 (메시지는 50자에서 잘리므로 짧게)
            IF lines( lt_ids ) <> key-%param-ExpectedCount.
              lv_error = |건수 불일치(화면 { key-%param-ExpectedCount }/백엔드 { lines( lt_ids ) })|.
            ENDIF.
          CATCH cx_sy_create_data_error.
            lv_error = |지원하지 않는 필드/형식의 조건입니다|.
          CATCH cx_sy_conversion_error.
            lv_error = |조건 값을 필드 타입으로 바꿀 수 없습니다|.
          CATCH cx_sy_dynamic_osql_error INTO DATA(lx_sql).
            lv_error = |WHERE 오류: { lx_sql->get_text( ) }|.
        ENDTRY.
      ENDIF.

      IF lv_error IS NOT INITIAL.
        APPEND VALUE #( %cid = key-%cid %fail-cause = if_abap_behv=>cause-unspecific ) TO failed-salesorder.
        APPEND VALUE #( %cid = key-%cid
                        %msg = new_message_with_text( severity = if_abap_behv_message=>severity-error
                                                      text     = lv_error ) ) TO reported-salesorder.
        CONTINUE.
      ENDIF.

      " ▼ 실제 처리 자리 (예시는 대상 확인만: 건수 + 앞 20건 ID)
      DATA(lv_list) = ``.
      LOOP AT lt_ids INTO DATA(lv_id) TO 20.
        lv_list = COND #( WHEN lv_list IS INITIAL THEN |{ lv_id }| ELSE |{ lv_list }, { lv_id }| ).
      ENDLOOP.
      APPEND VALUE #( %cid   = key-%cid
                      %param = VALUE #( MatchedCount = lines( lt_ids ) SalesOrderIDs = lv_list ) ) TO result.
      " 사용자에게 보여줄 결과는 백엔드 메시지로 (FE 가 표준 방식으로 표시). 50자에서 잘리므로 짧게
      APPEND VALUE #( %cid = key-%cid
                      %msg = new_message_with_text( severity = if_abap_behv_message=>severity-success
                                                    text     = |필터 대상 { lines( lt_ids ) }건 처리했습니다| ) ) TO reported-salesorder.
    ENDLOOP.
  ENDMETHOD.

  METHOD setSalesOrderID.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( SalesOrderID ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    DELETE orders WHERE SalesOrderID IS NOT INITIAL.
    CHECK orders IS NOT INITIAL.

    SELECT SINGLE FROM zat_cih_soh
      FIELDS MAX( sales_order_id )
      INTO @DATA(max_id).

    DATA(next_id) = CONV i( max_id ).

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        UPDATE FIELDS ( SalesOrderID )
        WITH VALUE #( FOR order IN orders INDEX INTO idx
                      ( %tky         = order-%tky
                        SalesOrderID = |{ next_id + idx WIDTH = 10 ALIGN = RIGHT PAD = '0' }| ) ).
  ENDMETHOD.

  METHOD setInitialValues.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( OverallStatus OrderDate CurrencyCode ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    DATA(today) = cl_abap_context_info=>get_system_date( ).

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        UPDATE FIELDS ( OverallStatus OrderDate CurrencyCode )
        WITH VALUE #( FOR order IN orders
                      ( %tky          = order-%tky
                        OverallStatus = COND #( WHEN order-OverallStatus IS INITIAL
                                                THEN c_status-open ELSE order-OverallStatus )
                        OrderDate     = COND #( WHEN order-OrderDate IS INITIAL
                                                THEN today ELSE order-OrderDate )
                        CurrencyCode  = COND #( WHEN order-CurrencyCode IS INITIAL
                                                THEN c_default_currency ELSE order-CurrencyCode ) ) ).
  ENDMETHOD.

  METHOD validateCustomer.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( CustomerID ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    LOOP AT orders INTO DATA(order).
      APPEND VALUE #( %tky = order-%tky %state_area = 'VALIDATE_CUSTOMER' ) TO reported-salesorder.

      IF order-CustomerID IS INITIAL.
        APPEND VALUE #( %tky = order-%tky ) TO failed-salesorder.
        APPEND VALUE #( %tky                = order-%tky
                        %state_area         = 'VALIDATE_CUSTOMER'
                        %msg                = new_message_with_text(
                                                severity = if_abap_behv_message=>severity-error
                                                text     = '고객번호를 입력하세요.' )
                        %element-CustomerID = if_abap_behv=>mk-on ) TO reported-salesorder.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  METHOD validateDates.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        FIELDS ( OrderDate DeliveryDate ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    LOOP AT orders INTO DATA(order).
      APPEND VALUE #( %tky = order-%tky %state_area = 'VALIDATE_DATES' ) TO reported-salesorder.

      IF order-DeliveryDate IS NOT INITIAL AND order-DeliveryDate < order-OrderDate.
        APPEND VALUE #( %tky = order-%tky ) TO failed-salesorder.
        APPEND VALUE #( %tky                  = order-%tky
                        %state_area           = 'VALIDATE_DATES'
                        %msg                  = new_message_with_text(
                                                  severity = if_abap_behv_message=>severity-error
                                                  text     = '납품일은 주문일 이후여야 합니다.' )
                        %element-OrderDate    = if_abap_behv=>mk-on
                        %element-DeliveryDate = if_abap_behv=>mk-on ) TO reported-salesorder.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.


CLASS lhc_salesorderitem DEFINITION INHERITING FROM cl_abap_behavior_handler.
  PRIVATE SECTION.
    METHODS setItemDefaults FOR DETERMINE ON MODIFY
      IMPORTING keys FOR SalesOrderItem~setItemDefaults.

    METHODS calcNetAmount FOR DETERMINE ON MODIFY
      IMPORTING keys FOR SalesOrderItem~calcNetAmount.

    METHODS validateQuantity FOR VALIDATE ON SAVE
      IMPORTING keys FOR SalesOrderItem~validateQuantity.
ENDCLASS.

CLASS lhc_salesorderitem IMPLEMENTATION.

  METHOD setItemDefaults.
    " 부모 오더 (통화)
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem BY \_SalesOrder
        FIELDS ( CurrencyCode ) WITH CORRESPONDING #( keys )
      RESULT DATA(orders).

    " 같은 오더의 전체 아이템 (최대 품목번호 계산용)
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder BY \_Item
        FIELDS ( ItemNo ) WITH CORRESPONDING #( orders )
      RESULT DATA(all_items).

    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem
        FIELDS ( ParentUUID ItemNo ) WITH CORRESPONDING #( keys )
      RESULT DATA(items).

    DATA updates TYPE TABLE FOR UPDATE zr_cih_salesorder\\SalesOrderItem.

    LOOP AT orders INTO DATA(order).
      DATA(max_no) = 0.
      LOOP AT all_items INTO DATA(other) WHERE %is_draft  = order-%is_draft
                                           AND ParentUUID = order-SalesOrderUUID.
        IF CONV i( other-ItemNo ) > max_no.
          max_no = other-ItemNo.
        ENDIF.
      ENDLOOP.

      LOOP AT items INTO DATA(item) WHERE %is_draft  = order-%is_draft
                                      AND ParentUUID = order-SalesOrderUUID.
        DATA(item_no) = item-ItemNo.
        IF item_no IS INITIAL.
          max_no += 10.
          item_no = max_no.
        ENDIF.
        APPEND VALUE #( %tky         = item-%tky
                        ItemNo       = item_no
                        CurrencyCode = order-CurrencyCode ) TO updates.
      ENDLOOP.
    ENDLOOP.

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem
        UPDATE FIELDS ( ItemNo CurrencyCode ) WITH updates.
  ENDMETHOD.

  METHOD calcNetAmount.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem
        FIELDS ( ParentUUID Quantity UnitPrice ) WITH CORRESPONDING #( keys )
      RESULT DATA(items).

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem
        UPDATE FIELDS ( NetAmount )
        WITH VALUE #( FOR item IN items
                      ( %tky      = item-%tky
                        NetAmount = item-Quantity * item-UnitPrice ) ).

    " 헤더 총액 재계산
    DATA parents TYPE TABLE FOR ACTION IMPORT zr_cih_salesorder\\SalesOrder~recalcTotalAmount.
    LOOP AT items INTO DATA(i).
      APPEND VALUE #( %is_draft = i-%is_draft SalesOrderUUID = i-ParentUUID ) TO parents.
    ENDLOOP.
    SORT parents BY %is_draft SalesOrderUUID.
    DELETE ADJACENT DUPLICATES FROM parents COMPARING %is_draft SalesOrderUUID.

    MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrder
        EXECUTE recalcTotalAmount FROM parents.
  ENDMETHOD.

  METHOD validateQuantity.
    READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
      ENTITY SalesOrderItem
        FIELDS ( ParentUUID Quantity ) WITH CORRESPONDING #( keys )
      RESULT DATA(items).

    LOOP AT items INTO DATA(item).
      APPEND VALUE #( %tky = item-%tky %state_area = 'VALIDATE_QUANTITY' ) TO reported-salesorderitem.

      IF item-Quantity <= 0.
        APPEND VALUE #( %tky = item-%tky ) TO failed-salesorderitem.
        APPEND VALUE #( %tky              = item-%tky
                        %state_area       = 'VALIDATE_QUANTITY'
                        %msg              = new_message_with_text(
                                              severity = if_abap_behv_message=>severity-error
                                              text     = '수량은 0보다 커야 합니다.' )
                        %element-Quantity = if_abap_behv=>mk-on
                        %path             = VALUE #( salesorder-%is_draft      = item-%is_draft
                                                     salesorder-SalesOrderUUID = item-ParentUUID ) )
             TO reported-salesorderitem.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
