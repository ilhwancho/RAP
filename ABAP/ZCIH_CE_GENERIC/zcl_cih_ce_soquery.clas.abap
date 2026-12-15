"! <p class="shorttext synchronized">Query provider for ZCE_CIH_SalesOrderItab / ZCE_CIH_SalesOrderDb</p>
"! 범용 헬퍼(ZCL_CIH_CE_QUERY_HELPER) 사용 예.
"! <ul><li>ZCE_CIH_SALESORDERITAB: 데이터를 먼저 내부 테이블로 만든 뒤(외부 API·계산 결과라고 가정) 옵션 적용.
"!          번호 요소가 ALPHA 데이터 요소(vbeln_va, kunnr)라서 '1' → '0000000001' 변환은 RAP 가 먼저 해 준다.</li>
"! <li>ZCE_CIH_SALESORDERDB: ZR_CIH_SalesOrder 를 직접 동적 SELECT. 번호 요소가 변환 루틴 없는 abap.char(10) 이므로
"!          이 클래스가 값 매퍼(ZIF_CIH_CE_VALUE_MAPPER)로 숫자 입력을 0 채움한다.</li></ul>
CLASS zcl_cih_ce_soquery DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_rap_query_provider.
    INTERFACES zif_cih_ce_value_mapper.
ENDCLASS.


CLASS zcl_cih_ce_soquery IMPLEMENTATION.

  METHOD if_rap_query_provider~select.
    CASE to_upper( io_request->get_entity_id( ) ).

      WHEN 'ZCE_CIH_SALESORDERDB'.
        zcl_cih_ce_query_helper=>select_from_db( io_request  = io_request
                                                 io_response = io_response
                                                 iv_source   = 'ZR_CIH_SALESORDER'
                                                 io_mapper   = me ).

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


  METHOD zif_cih_ce_value_mapper~map_filter_value.
    " 앞자리 0 으로 저장된 번호를 '1' 처럼 입력해도 찾도록 (변환 루틴이 없는 char 요소)
    CHECK iv_operator <> zif_cih_ce_value_mapper=>co_operator-matches_pattern.
    CASE iv_element.
      WHEN 'SALESORDERID' OR 'CUSTOMERID'.
        DATA(lv_text) = condense( CONV string( cv_value ) ).
        IF lv_text IS NOT INITIAL AND lv_text CO '0123456789'.
          " 대상 길이는 RTTS 로 (요소 길이만큼 0 채움)
          DATA(lv_width) = CAST cl_abap_elemdescr( cl_abap_typedescr=>describe_by_data( cv_value ) )->output_length.
          cv_value = |{ lv_text ALPHA = IN WIDTH = lv_width }|.
        ENDIF.
    ENDCASE.
  ENDMETHOD.

ENDCLASS.
