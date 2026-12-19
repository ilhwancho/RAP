"! GSCM BOM 체크 - 통합 테스트 데이터 조작 (설계서 TC10~TC14 전제조건)
"! 생성 Job 이 만든 SAP BOM 을 "누군가 SAP 에서 직접 고친" 상태로 만든다 (EML, I_BillOfMaterialTP_2)
"!  TC10 GS0010: Wire 수량 0.12 → 0.15           → QTY_DIFF / ITEM_MISMATCH
"!  TC11 GS0011: EMC 아이템 0040 추가            → SAP_ONLY / SAP_EXTRA_ITEM
"!  TC12 GS0012: Die 아이템 삭제                 → SAP_ITEM_MISSING / ITEM_MISMATCH
"!  TC13 GS0013: Substrate 1 → 0.5 + 0.5 한 줄 더 → SAP_ITEM_DUPLICATE (합계 일치)
"!  TC14 GS0014: GS0001 재수신 (GS0001 최신 해제) → 생성 Job 에서 X
"!  TC18 GS0016: 헤더 기준수량 1 → 10              → BASE_QTY_DIFF (v1.3 H2 P-1)
"!  TC19 GS0017: SAP BOM 삭제                    → SAP_BOM_DELETED (v1.3 H2 P-5)
"! 이미 조작된 상태면 건너뜀 (재실행 안전)
CLASS zcl_cih_gsbom_test DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
  PRIVATE SECTION.
    TYPES tt_items TYPE TABLE FOR READ RESULT i_billofmaterialtp_2\\billofmaterial\_billofmaterialitem.
    DATA out TYPE REF TO if_oo_adt_classrun_out.
    METHODS read_items IMPORTING iv_if_id        TYPE zat_cih_gsbomh-if_id
                       EXPORTING es_hdr          TYPE zi_cih_gsbomchk
                                 et_items        TYPE tt_items.
    METHODS commit IMPORTING iv_tc TYPE string.
    METHODS tc10.
    METHODS tc11.
    METHODS tc12.
    METHODS tc13.
    METHODS tc14.
    METHODS tc18.
    METHODS tc19.
ENDCLASS.


CLASS zcl_cih_gsbom_test IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    me->out = out.
    tc10( ).
    tc11( ).
    tc12( ).
    tc13( ).
    tc14( ).
    tc18( ).
    tc19( ).
  ENDMETHOD.


  METHOD read_items.
    CLEAR et_items.
    SELECT SINGLE * FROM zi_cih_gsbomchk WHERE interfaceid = @iv_if_id INTO @es_hdr.
    IF es_hdr-billofmaterial IS INITIAL.
      RETURN.
    ENDIF.
    READ ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterial BY \_billofmaterialitem ALL FIELDS
      WITH VALUE #( ( billofmaterial = es_hdr-billofmaterial billofmaterialcategory = 'M'
                      billofmaterialvariant = es_hdr-billofmaterialvariant billofmaterialversion = ''
                      engineeringchangedocument = '' material = es_hdr-product plant = es_hdr-plant ) )
      RESULT et_items.
  ENDMETHOD.


  METHOD commit.
    COMMIT ENTITIES RESPONSE OF i_billofmaterialtp_2 FAILED DATA(failed) REPORTED DATA(reported).
    IF failed IS INITIAL.
      out->write( |{ iv_tc }: 저장| ).
      RETURN.
    ENDIF.
    LOOP AT reported-billofmaterialitem INTO DATA(r) WHERE %msg IS BOUND.
      out->write( |{ iv_tc }: 실패 { r-%msg->if_message~get_text( ) }| ).
    ENDLOOP.
    LOOP AT reported-billofmaterial INTO DATA(rh) WHERE %msg IS BOUND.
      out->write( |{ iv_tc }: 실패 { rh-%msg->if_message~get_text( ) }| ).
    ENDLOOP.
    ROLLBACK ENTITIES.
  ENDMETHOD.


  METHOD tc10.
    read_items( EXPORTING iv_if_id = 'GS0010' IMPORTING es_hdr = DATA(h) et_items = DATA(items) ).
    READ TABLE items INTO DATA(w) WITH KEY billofmaterialcomponent = 'ZGSWIR01'.
    IF sy-subrc <> 0 OR w-billofmaterialitemquantity = '0.15'.
      out->write( |TC10: 건너뜀 (BOM { h-billofmaterial } 없음 또는 이미 0.15)| ).
      RETURN.
    ENDIF.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterialitem UPDATE FIELDS ( billofmaterialitemquantity )
      WITH VALUE #( ( %tky = w-%tky billofmaterialitemquantity = '0.15' ) )
      FAILED DATA(failed).
    commit( `TC10 GS0010 Wire 0.12→0.15` ).
  ENDMETHOD.


  METHOD tc11.
    read_items( EXPORTING iv_if_id = 'GS0011' IMPORTING es_hdr = DATA(h) et_items = DATA(items) ).
    IF h-billofmaterial IS INITIAL OR line_exists( items[ billofmaterialcomponent = 'ZGSEMC01' ] ).
      out->write( |TC11: 건너뜀 (BOM 없음 또는 EMC 이미 있음)| ).
      RETURN.
    ENDIF.
    DATA(vf) = items[ 1 ]-validitystartdate.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterial CREATE BY \_billofmaterialitem
      FIELDS ( billofmaterialitemnumber billofmaterialitemcategory billofmaterialcomponent billofmaterialitemquantity
               billofmaterialitemunit isproductionrelevant bomitemiscostingrelevant validitystartdate )
      WITH VALUE #( ( billofmaterial = h-billofmaterial billofmaterialcategory = 'M' billofmaterialvariant = h-billofmaterialvariant
                      billofmaterialversion = '' engineeringchangedocument = '' material = h-product plant = h-plant
                      %target = VALUE #( ( %cid = 'E1' billofmaterial = h-billofmaterial billofmaterialcategory = 'M'
                                           billofmaterialvariant = h-billofmaterialvariant billofmaterialversion = ''
                                           material = h-product plant = h-plant
                                           billofmaterialitemnumber = '0040' billofmaterialitemcategory = 'L'
                                           billofmaterialcomponent = 'ZGSEMC01' billofmaterialitemquantity = '0.05'
                                           billofmaterialitemunit = 'G' isproductionrelevant = abap_true
                                           bomitemiscostingrelevant = 'X' validitystartdate = vf ) ) ) )
      FAILED DATA(failed).
    commit( `TC11 GS0011 EMC 0040 추가` ).
  ENDMETHOD.


  METHOD tc12.
    read_items( EXPORTING iv_if_id = 'GS0012' IMPORTING es_hdr = DATA(h) et_items = DATA(items) ).
    READ TABLE items INTO DATA(d) WITH KEY billofmaterialcomponent = 'ZGSDIE01'.
    IF sy-subrc <> 0.
      out->write( |TC12: 건너뜀 (BOM 없음 또는 Die 이미 삭제)| ).
      RETURN.
    ENDIF.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterialitem DELETE FROM VALUE #( ( %tky = d-%tky ) )
      FAILED DATA(failed).
    commit( `TC12 GS0012 Die 삭제` ).
  ENDMETHOD.


  METHOD tc13.
    read_items( EXPORTING iv_if_id = 'GS0013' IMPORTING es_hdr = DATA(h) et_items = DATA(items) ).
    READ TABLE items INTO DATA(s) WITH KEY billofmaterialcomponent = 'ZGSSUB01'.
    IF sy-subrc <> 0 OR REDUCE i( INIT n = 0 FOR x IN items WHERE ( billofmaterialcomponent = 'ZGSSUB01' ) NEXT n = n + 1 ) > 1.
      out->write( |TC13: 건너뜀 (BOM 없음 또는 Substrate 이미 2줄)| ).
      RETURN.
    ENDIF.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterialitem UPDATE FIELDS ( billofmaterialitemquantity )
      WITH VALUE #( ( %tky = s-%tky billofmaterialitemquantity = '0.5' ) )
      ENTITY billofmaterial CREATE BY \_billofmaterialitem
      FIELDS ( billofmaterialitemnumber billofmaterialitemcategory billofmaterialcomponent billofmaterialitemquantity
               billofmaterialitemunit isproductionrelevant bomitemiscostingrelevant validitystartdate )
      WITH VALUE #( ( billofmaterial = h-billofmaterial billofmaterialcategory = 'M' billofmaterialvariant = h-billofmaterialvariant
                      billofmaterialversion = '' engineeringchangedocument = '' material = h-product plant = h-plant
                      %target = VALUE #( ( %cid = 'S2' billofmaterial = h-billofmaterial billofmaterialcategory = 'M'
                                           billofmaterialvariant = h-billofmaterialvariant billofmaterialversion = ''
                                           material = h-product plant = h-plant
                                           billofmaterialitemnumber = '0030' billofmaterialitemcategory = 'L'
                                           billofmaterialcomponent = 'ZGSSUB01' billofmaterialitemquantity = '0.5'
                                           billofmaterialitemunit = 'ST' isproductionrelevant = abap_true
                                           bomitemiscostingrelevant = 'X' validitystartdate = s-validitystartdate ) ) ) )
      FAILED DATA(failed).
    commit( `TC13 GS0013 Substrate 0.5 + 0.5` ).
  ENDMETHOD.


  METHOD tc14.
    SELECT SINGLE @abap_true FROM zat_cih_gsbomh WHERE if_id = 'GS0014' INTO @DATA(exists).
    IF exists = abap_true.
      out->write( |TC14: 건너뜀 (GS0014 이미 있음)| ).
      RETURN.
    ENDIF.
    SELECT SINGLE * FROM zat_cih_gsbomh WHERE if_id = 'GS0001' INTO @DATA(h).
    SELECT * FROM zat_cih_gsbomi WHERE if_id = 'GS0001' INTO TABLE @DATA(items).
    UPDATE zat_cih_gsbomh SET latest_flag = @abap_false WHERE if_id = 'GS0001'.
    h = VALUE #( BASE CORRESPONDING #( h EXCEPT proc_status sap_bom proc_msg proc_date proc_time proc_by )
                 if_id = 'GS0014' if_date = cl_abap_context_info=>get_system_date( ) latest_flag = abap_true ).
    INSERT zat_cih_gsbomh FROM @h.
    LOOP AT items ASSIGNING FIELD-SYMBOL(<i>).
      <i>-if_id = 'GS0014'.
    ENDLOOP.
    INSERT zat_cih_gsbomi FROM TABLE @items.
    COMMIT WORK.
    out->write( |TC14: GS0014 적재 (GS0001 최신 해제)| ).
  ENDMETHOD.

  METHOD tc18.
    SELECT SINGLE * FROM zi_cih_gsbomchk WHERE interfaceid = 'GS0016' INTO @DATA(h).
    IF h-billofmaterial IS INITIAL OR h-sapbasequantity = 10.
      out->write( |TC18: 건너뜀 (BOM 없음 또는 이미 10)| ).
      RETURN.
    ENDIF.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterial UPDATE FIELDS ( bomheaderquantityinbaseunit )
      WITH VALUE #( ( billofmaterial = h-billofmaterial billofmaterialcategory = 'M'
                      billofmaterialvariant = h-billofmaterialvariant billofmaterialversion = ''
                      engineeringchangedocument = '' material = h-product plant = h-plant
                      bomheaderquantityinbaseunit = 10 ) )
      FAILED DATA(failed).
    commit( `TC18 GS0016 기준수량 1→10` ).
  ENDMETHOD.


  METHOD tc19.
    SELECT SINGLE * FROM zi_cih_gsbomchk WHERE interfaceid = 'GS0017' INTO @DATA(h).
    IF h-billofmaterial IS INITIAL.
      out->write( |TC19: 건너뜀 (SAP BOM 없음 — 미생성이거나 이미 삭제)| ).
      RETURN.
    ENDIF.
    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterial DELETE FROM VALUE #( ( billofmaterial = h-billofmaterial billofmaterialcategory = 'M'
                      billofmaterialvariant = h-billofmaterialvariant billofmaterialversion = ''
                      engineeringchangedocument = '' material = h-product plant = h-plant ) )
      FAILED DATA(failed).
    commit( `TC19 GS0017 SAP BOM 삭제` ).
  ENDMETHOD.

ENDCLASS.
