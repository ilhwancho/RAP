"! <p>GSCM 인바운드 BO (ZR_CIH_GSBOMIN) EML 테스트 — ADR C1</p>
"! GSCM 이 Web API(OData V4, ZAPI_CIH_GSBOMIN_O4)로 부를 때와 같은 BO 를 EML 로 호출해서 확인한다.
"! HTTP 경로는 통신 시나리오·통신 약정(관리자)이 있어야 해서 여기서는 BO 로직만 검증 (06 ADR C1).
"! 매 실행 전에 IN* 수신 데이터를 지우므로 반복 실행 가능.
CLASS zcl_cih_gsbom_in_test DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
  PRIVATE SECTION.
    DATA out TYPE REF TO if_oo_adt_classrun_out.
    DATA n_fail TYPE i.
    TYPES tt_items TYPE TABLE FOR CREATE zr_cih_gsbomin\_item.
    METHODS send
      IMPORTING iv_id      TYPE zat_cih_gsbomh-if_id
                iv_type    TYPE zat_cih_gsbomh-bom_type
                iv_product TYPE zat_cih_gsbomh-plan_product_id
                it_items   TYPE string_table
      EXPORTING ev_ok      TYPE abap_boolean
                ev_msg     TYPE string.
    METHODS check IMPORTING iv_name TYPE string iv_ok TYPE abap_boolean iv_info TYPE string OPTIONAL.
ENDCLASS.



CLASS zcl_cih_gsbom_in_test IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    me->out = out.
    DELETE FROM zat_cih_gsbomi WHERE if_id LIKE 'IN%'.
    DELETE FROM zat_cih_gsbomh WHERE if_id LIKE 'IN%'.
    COMMIT WORK.
    DATA(today) = cl_abap_context_info=>get_system_date( ).

    " IT1 정상 수신
    send( EXPORTING iv_id = 'IN0018' iv_type = 'PKG' iv_product = 'IN-TEST-PKG'
                    it_items = VALUE #( ( `D5D16G-DIE|1|ST` ) ( `SUB-FBGA78|1|ST` ) )
          IMPORTING ev_ok = DATA(ok) ev_msg = DATA(msg) ).
    SELECT SINGLE * FROM zat_cih_gsbomh WHERE if_id = 'IN0018' INTO @DATA(h18).
    SELECT COUNT(*) FROM zat_cih_gsbomi WHERE if_id = 'IN0018' INTO @DATA(n18).
    check( iv_name = `IT1 정상 수신 → 저장, 최신 X, 수신일 오늘, 처리상태 공백, 아이템 2`
           iv_ok = xsdbool( ok = abap_true AND h18-latest_flag = abap_true AND h18-if_date = today
                            AND h18-proc_status IS INITIAL AND n18 = 2 ) iv_info = msg ).

    " IT2 BOM 유형 오류
    send( EXPORTING iv_id = 'IN0019' iv_type = 'XXX' iv_product = 'IN-TEST-PKG' it_items = VALUE #( ( `D5D16G-DIE|1|ST` ) )
          IMPORTING ev_ok = ok ev_msg = msg ).
    SELECT COUNT(*) FROM zat_cih_gsbomh WHERE if_id = 'IN0019' INTO @DATA(n19).
    check( iv_name = `IT2 BOM 유형 XXX → 거부 (메시지 005), 저장 안 됨`
           iv_ok = xsdbool( ok = abap_false AND n19 = 0 AND msg CS 'invalid header' ) iv_info = msg ).

    " IT3 아이템 없음
    send( EXPORTING iv_id = 'IN0020' iv_type = 'PKG' iv_product = 'IN-TEST-PKG2' it_items = VALUE #( )
          IMPORTING ev_ok = ok ev_msg = msg ).
    SELECT COUNT(*) FROM zat_cih_gsbomh WHERE if_id = 'IN0020' INTO @DATA(n20).
    check( iv_name = `IT3 아이템 0건 → 거부 (메시지 006)`
           iv_ok = xsdbool( ok = abap_false AND n20 = 0 AND msg CS 'no items' ) iv_info = msg ).

    " IT4 수량 0 (UAT F2 의 1차 방어선)
    send( EXPORTING iv_id = 'IN0022' iv_type = 'PKG' iv_product = 'IN-TEST-PKG3' it_items = VALUE #( ( `D5D16G-DIE|0|ST` ) )
          IMPORTING ev_ok = ok ev_msg = msg ).
    SELECT COUNT(*) FROM zat_cih_gsbomh WHERE if_id = 'IN0022' INTO @DATA(n22).
    check( iv_name = `IT4 부품 수량 0 → 거부 (메시지 006)` iv_ok = xsdbool( ok = abap_false AND n22 = 0 ) iv_info = msg ).

    " IT5 같은 제품·공장·유형 재전송 → 이전 최신 해제 (UAT F1·F4 의 1차 방어선, A4)
    send( EXPORTING iv_id = 'IN0021' iv_type = 'PKG' iv_product = 'IN-TEST-PKG'
                    it_items = VALUE #( ( `D5D16G-DIE|2|ST` ) ( `SUB-FBGA78|1|ST` ) )
          IMPORTING ev_ok = ok ev_msg = msg ).
    SELECT if_id, latest_flag FROM zat_cih_gsbomh WHERE plan_product_id = 'IN-TEST-PKG' ORDER BY if_id INTO TABLE @DATA(lt5).
    check( iv_name = `IT5 재전송 → 새 건 최신 X, 이전 건(IN0018) 최신 해제`
           iv_ok = xsdbool( ok = abap_true AND lines( lt5 ) = 2
                            AND lt5[ if_id = 'IN0018' ]-latest_flag = abap_false AND lt5[ if_id = 'IN0021' ]-latest_flag = abap_true ) ).

    " IT6 체크 뷰: 같은 키 최신본 1건 (CM19 가 안 걸림)
    SELECT SINGLE samekeylatestcount, checkstatus FROM zi_cih_gsbomchk WHERE interfaceid = 'IN0021' INTO @DATA(c6).
    check( iv_name = `IT6 API 경유 재전송은 체크 뷰에서 최신본 1건 (DUPLICATE_LATEST 아님)`
           iv_ok = xsdbool( c6-samekeylatestcount = 1 AND c6-checkstatus <> 'DUPLICATE_LATEST' ) iv_info = |{ c6-checkstatus }| ).

    out->write( |== { COND #( WHEN n_fail = 0 THEN `ALL PASS` ELSE |FAIL { n_fail }| ) }| ).
    " 정리 (생성 Job 이 IN* 를 오류로 처리하지 않게)
    DELETE FROM zat_cih_gsbomi WHERE if_id LIKE 'IN%'.
    DELETE FROM zat_cih_gsbomh WHERE if_id LIKE 'IN%'.
    COMMIT WORK.
  ENDMETHOD.


  METHOD send.
    DATA lt_items TYPE tt_items.
    DATA ls_cba LIKE LINE OF lt_items.
    LOOP AT it_items INTO DATA(it).
      SPLIT it AT '|' INTO DATA(c) DATA(q) DATA(u).
      APPEND VALUE #( %cid = |I{ sy-tabix }| itemsequence = sy-tabix componentplanproductid = c
                      gscmquantity = q gscmunit = u ) TO ls_cba-%target.
    ENDLOOP.
    IF ls_cba-%target IS NOT INITIAL.
      ls_cba-%cid_ref = 'H'.
      APPEND ls_cba TO lt_items.
    ENDIF.
    MODIFY ENTITIES OF zr_cih_gsbomin
      ENTITY header
        CREATE FIELDS ( interfaceid bomtype planproductid factoryid validfrom basequantity baseunit )
        WITH VALUE #( ( %cid = 'H' interfaceid = iv_id bomtype = iv_type planproductid = iv_product factoryid = 'FAB-ICN'
                        validfrom = '20261201' basequantity = 1 baseunit = 'ST' ) )
        CREATE BY \_item FIELDS ( itemsequence componentplanproductid gscmquantity gscmunit )
        WITH lt_items
      FAILED DATA(f) REPORTED DATA(r).
    IF f IS NOT INITIAL.
      ROLLBACK ENTITIES.
      ev_ok = abap_false.
      ev_msg = `modify failed`.
      RETURN.
    ENDIF.
    COMMIT ENTITIES RESPONSE OF zr_cih_gsbomin FAILED DATA(cf) REPORTED DATA(cr).
    IF cf IS INITIAL.
      ev_ok = abap_true.
      RETURN.
    ENDIF.
    ROLLBACK ENTITIES.
    ev_ok = abap_false.
    LOOP AT cr-header INTO DATA(m) WHERE %msg IS BOUND.
      ev_msg = m-%msg->if_message~get_text( ).
      EXIT.
    ENDLOOP.
  ENDMETHOD.


  METHOD check.
    IF iv_ok = abap_false.
      n_fail += 1.
    ENDIF.
    out->write( |{ COND #( WHEN iv_ok = abap_true THEN `PASS` ELSE `FAIL` ) } { iv_name }{ COND #( WHEN iv_info IS NOT INITIAL THEN | [{ iv_info }]| ) }| ).
  ENDMETHOD.

ENDCLASS.
