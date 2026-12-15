"! <p class="shorttext synchronized">Query provider for ZCE_CIH_SalesOrderItab / ZCE_CIH_SalesOrderDb</p>
"! 범용 헬퍼(ZCL_CIH_CE_QUERY_HELPER) 사용 예.
"! <ul><li>ZCE_CIH_SALESORDERITAB: 데이터를 먼저 내부 테이블로 만든 뒤(외부 API·계산 결과라고 가정) 옵션 적용</li>
"! <li>ZCE_CIH_SALESORDERDB: 같은 요소 이름을 가진 CDS(ZR_CIH_SalesOrder)를 직접 동적 SELECT</li></ul>
CLASS zcl_cih_ce_soquery DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_rap_query_provider.
ENDCLASS.


CLASS zcl_cih_ce_soquery IMPLEMENTATION.

  METHOD if_rap_query_provider~select.
    CASE to_upper( io_request->get_entity_id( ) ).

      WHEN 'ZCE_CIH_SALESORDERDB'.
        zcl_cih_ce_query_helper=>select_from_db( io_request  = io_request
                                                 io_response = io_response
                                                 iv_source   = 'ZR_CIH_SALESORDER' ).

      WHEN OTHERS.
        " 실제로는 외부 API 호출·복잡한 계산 등으로 전체 데이터를 만든다고 가정
        DATA lt_data TYPE STANDARD TABLE OF zce_cih_salesorderitab WITH EMPTY KEY.
        SELECT FROM zr_cih_salesorder
          FIELDS SalesOrderUUID, SalesOrderID, CustomerID, Description, OrderDate,
                 DeliveryDate, OverallStatus, TotalAmount, CurrencyCode, LastChangedAt
          INTO CORRESPONDING FIELDS OF TABLE @lt_data.

        zcl_cih_ce_query_helper=>select_from_itab( io_request  = io_request
                                                   io_response = io_response
                                                   it_data     = lt_data ).
    ENDCASE.
  ENDMETHOD.

ENDCLASS.
