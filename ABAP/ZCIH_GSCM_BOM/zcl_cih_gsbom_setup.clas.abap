"! <p>GSCM BOM 시나리오 테스트 데이터 셋업 (가상 반도체 BOM)</p>
"! 1) 테스트 자재 ZGS* 생성 (없을 때만, I_ProductTP_2 EML) — 플랜트 4310·4330
"! 2) 공통코드 MAT_MAP / FAC_PLANT / BOM_TYPE_USAGE 재적재
"! 3) GSCM 수신 데이터 GS0000~GS0013, GS0015~GS0017 (v1.3 TC17~TC19) 적재 (없을 때만 → 처리 상태 보존)
CLASS zcl_cih_gsbom_setup DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
    TYPES: BEGIN OF ty_prod,
             product TYPE c LENGTH 40,
             type    TYPE c LENGTH 4,
             unit    TYPE c LENGTH 3,
             oldid   TYPE c LENGTH 40,
             text    TYPE c LENGTH 40,
           END OF ty_prod,
           tt_prod TYPE STANDARD TABLE OF ty_prod WITH EMPTY KEY.
    CLASS-METHODS products RETURNING VALUE(rt) TYPE tt_prod.
  PRIVATE SECTION.
    METHODS create_products IMPORTING out TYPE REF TO if_oo_adt_classrun_out.
    METHODS load_common_codes IMPORTING out TYPE REF TO if_oo_adt_classrun_out.
    METHODS load_inbound IMPORTING out TYPE REF TO if_oo_adt_classrun_out.
ENDCLASS.



CLASS zcl_cih_gsbom_setup IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    create_products( out ).
    load_common_codes( out ).
    load_inbound( out ).
  ENDMETHOD.


  METHOD products.
    rt = VALUE #(
      " 완제품 (PKG / MODULE / WLP)
      ( product = 'ZGSPKG01' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA'    text = 'DDR5 16Gb FBGA package' )
      ( product = 'ZGSMOD01' type = 'FERT' unit = 'ST' oldid = 'D5M32G-RDIMM'   text = 'DDR5 32GB RDIMM module' )
      ( product = 'ZGSWLP01' type = 'FERT' unit = 'ST' oldid = ''               text = 'HBM3 WLP stack (common code)' )
      ( product = 'ZGSPKG08' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-08' text = 'PKG test 08 comp not found' )
      ( product = 'ZGSPKG09' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-09' text = 'PKG test 09 comp ambiguous' )
      ( product = 'ZGSPKG10' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-10' text = 'PKG test 10 qty diff' )
      ( product = 'ZGSPKG11' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-11' text = 'PKG test 11 SAP extra item' )
      ( product = 'ZGSPKG12' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-12' text = 'PKG test 12 SAP item missing' )
      ( product = 'ZGSPKG13' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-13' text = 'PKG test 13 SAP item duplicate' )
      ( product = 'ZGSPKG15' type = 'FERT' unit = 'ST' oldid = 'H3P16G-HBM-15'  text = 'HBM PKG die stack (TC17)' )
      ( product = 'ZGSPKG16' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-16' text = 'PKG test 16 base qty (TC18)' )
      ( product = 'ZGSPKG17' type = 'FERT' unit = 'ST' oldid = 'D5P16G-FBGA-17' text = 'PKG test 17 BOM deleted (TC19)' )
      ( product = 'ZGSAMB01' type = 'FERT' unit = 'ST' oldid = 'AMB-PKG-01'     text = 'Ambiguous header (old id)' )
      ( product = 'ZGSAMB02' type = 'FERT' unit = 'ST' oldid = ''               text = 'Ambiguous header (common code)' )
      " 반제품
      ( product = 'ZGSDIE01' type = 'HALB' unit = 'ST' oldid = 'D5D16G-DIE'     text = 'DDR5 16Gb die' )
      ( product = 'ZGSDIE02' type = 'HALB' unit = 'ST' oldid = 'HBM-DIE-16G'    text = 'HBM 16Gb core die' )
      ( product = 'ZGSWAF01' type = 'HALB' unit = 'ST' oldid = 'D5W16G-WAF'     text = 'DDR5 16Gb wafer' )
      " 원자재
      ( product = 'ZGSSUB01' type = 'ROH'  unit = 'ST' oldid = ''               text = 'FBGA substrate 78 ball' )
      ( product = 'ZGSWIR01' type = 'ROH'  unit = 'M'  oldid = 'WIRE-AU20'      text = 'Gold wire 20um' )
      ( product = 'ZGSEMC01' type = 'ROH'  unit = 'G'  oldid = ''               text = 'Epoxy molding compound' )
      ( product = 'ZGSPCB01' type = 'ROH'  unit = 'ST' oldid = ''               text = 'RDIMM PCB 10 layer' )
      ( product = 'ZGSBMP01' type = 'ROH'  unit = 'ST' oldid = 'BUMP-CU01'      text = 'Cu pillar bump' )
      ( product = 'ZGSCAM01' type = 'ROH'  unit = 'ST' oldid = 'AMB-COMP-01'    text = 'Ambiguous component A' )
      ( product = 'ZGSCAM02' type = 'ROH'  unit = 'ST' oldid = 'AMB-COMP-01'    text = 'Ambiguous component B' ) ).
  ENDMETHOD.


  METHOD create_products.
    DATA(lt) = products( ).
    SELECT product FROM i_product
      FOR ALL ENTRIES IN @lt WHERE product = @lt-product
      INTO TABLE @DATA(lt_exist).

    LOOP AT lt INTO DATA(p).
      IF line_exists( lt_exist[ product = p-product ] ).
        CONTINUE.
      ENDIF.
      MODIFY ENTITIES OF i_producttp_2
        ENTITY product
          CREATE FIELDS ( product producttype baseunit industrysector productoldid productgroup )
          WITH VALUE #( ( %cid = 'P' %data-product = p-product %data-producttype = p-type
                          %data-baseunit = p-unit %data-industrysector = 'M' %data-productoldid = p-oldid
                          %data-productgroup = COND #( WHEN p-type = 'ROH' THEN 'A001' ) ) )  " ROH 는 구매 데이터 자재그룹 필수
        FAILED DATA(failed0).
      " 같은 MODIFY 안에서는 하위(cba)가 새 상위를 못 찾음 ("The product does not exist") → 두 번째 MODIFY 로
      MODIFY ENTITIES OF i_producttp_2
        ENTITY product
          CREATE BY \_productdescription FIELDS ( language productdescription )
          WITH VALUE #( ( product = p-product
                          %target = VALUE #( ( %cid = 'D1' product = p-product language = 'E' productdescription = p-text )
                                             ( %cid = 'D3' product = p-product language = '3' productdescription = p-text ) ) ) )
          CREATE BY \_productplant FIELDS ( plant )
          WITH VALUE #( ( product = p-product
                          %target = VALUE #( ( %cid = 'L1' product = p-product plant = '4310' )
                                             ( %cid = 'L2' product = p-product plant = '4330' ) ) ) )
        FAILED DATA(failed) REPORTED DATA(reported).
      IF failed0 IS NOT INITIAL OR failed IS NOT INITIAL.
        ROLLBACK ENTITIES.
        out->write( |{ p-product }: modify failed| ).
        LOOP AT reported-product INTO DATA(r).
          out->write( |  { r-%msg->if_message~get_text( ) }| ).
        ENDLOOP.
        CONTINUE.
      ENDIF.
      COMMIT ENTITIES RESPONSE OF i_producttp_2 FAILED DATA(cf) REPORTED DATA(cr).
      IF cf IS INITIAL.
        out->write( |{ p-product }: created| ).
      ELSE.
        ROLLBACK ENTITIES.  " 실패한 엔터티가 버퍼에 남으면 다음 COMMIT WORK 에서 덤프 (CX_ABAP_BEHV_COMMIT_FAILED)
        out->write( |{ p-product }: commit failed| ).
        LOOP AT cr-product INTO DATA(c).
          out->write( |  { c-%msg->if_message~get_text( ) }| ).
        ENDLOOP.
        LOOP AT cr-productplant INTO DATA(c2).
          out->write( |  { c2-%msg->if_message~get_text( ) }| ).
        ENDLOOP.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.


  METHOD load_common_codes.
    DATA lt TYPE STANDARD TABLE OF zat_cih_commcode WITH EMPTY KEY.
    CONSTANTS: lc_from TYPE d VALUE '20260101', lc_to TYPE d VALUE '99991231'.
    lt = VALUE #(
      " 원자재·일부 완제품 매핑 (Q3)
      ( code_group = 'MAT_MAP' code1 = 'SUB-FBGA78'  valid_to = lc_to valid_from = lc_from value1 = 'ZGSSUB01' description = 'Substrate' )
      ( code_group = 'MAT_MAP' code1 = 'EMC-G700'    valid_to = lc_to valid_from = lc_from value1 = 'ZGSEMC01' description = 'EMC' )
      ( code_group = 'MAT_MAP' code1 = 'PCB-RDIMM10' valid_to = lc_to valid_from = lc_from value1 = 'ZGSPCB01' description = 'PCB' )
      ( code_group = 'MAT_MAP' code1 = 'HB3-WLP'     valid_to = lc_to valid_from = lc_from value1 = 'ZGSWLP01' description = 'WLP product' )
      ( code_group = 'MAT_MAP' code1 = 'AMB-PKG-01'  valid_to = lc_to valid_from = lc_from value1 = 'ZGSAMB02' description = 'conflict with old id' )
      " FACID + BOM 유형 → 플랜트 (Q5)
      ( code_group = 'FAC_PLANT' code1 = 'FAB-ICN' code2 = 'PKG' valid_to = lc_to valid_from = lc_from value1 = '4310' description = 'ICN package line' )
      ( code_group = 'FAC_PLANT' code1 = 'FAB-ICN' code2 = 'MOD' valid_to = lc_to valid_from = lc_from value1 = '4330' description = 'ICN module line' )
      ( code_group = 'FAC_PLANT' code1 = 'FAB-ICN' code2 = 'TST' valid_to = lc_to valid_from = lc_from value1 = '4310' description = 'ICN test type' )
      ( code_group = 'FAC_PLANT' code1 = 'FAB-CJU' code2 = 'WLP' valid_to = lc_to valid_from = lc_from value1 = '4310' description = 'CJU WLP line' )
      ( code_group = 'FAC_PLANT' code1 = 'FAB-ICN' code2 = 'WLP' valid_to = '20261130' valid_from = lc_from value1 = '4330' description = 'expired' )
      " BOM 유형 → 용도 / 대체 (Q6)
      ( code_group = 'BOM_TYPE_USAGE' code1 = 'PKG' valid_to = lc_to valid_from = lc_from value1 = '1' value2 = '01' description = 'Package' )
      ( code_group = 'BOM_TYPE_USAGE' code1 = 'MOD' valid_to = lc_to valid_from = lc_from value1 = '1' value2 = '01' description = 'Module' )
      ( code_group = 'BOM_TYPE_USAGE' code1 = 'WLP' valid_to = lc_to valid_from = lc_from value1 = '1' value2 = '01' description = 'Wafer level package' ) ).
    DELETE FROM zat_cih_commcode WHERE code_group IN ('MAT_MAP', 'FAC_PLANT', 'BOM_TYPE_USAGE').
    INSERT zat_cih_commcode FROM TABLE @lt.
    COMMIT WORK.
    out->write( |common codes: { lines( lt ) }| ).
  ENDMETHOD.


  METHOD load_inbound.
    DATA: lt_h TYPE STANDARD TABLE OF zat_cih_gsbomh WITH EMPTY KEY,
          lt_i TYPE STANDARD TABLE OF zat_cih_gsbomi WITH EMPTY KEY.
    DATA(today) = cl_abap_context_info=>get_system_date( ).
    CONSTANTS lc_vf TYPE d VALUE '20261201'.

    lt_h = VALUE #(
      " GS0000: GS0001 의 이전 버전 (최신 아님 → 체크·생성 대상 아님)
      ( if_id = 'GS0000' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = '' )
      " GS0001 PKG 정상 (Die·Wire 구자재번호, Substrate·EMC 공통코드)
      ( if_id = 'GS0001' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0002 MODULE 정상, 유효시작일 미래
      ( if_id = 'GS0002' bom_type = 'MOD' plan_product_id = 'D5M32G-RDIMM' facid = 'FAB-ICN' valid_from = today + 30 base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0003 WLP 정상 (제품은 공통코드)
      ( if_id = 'GS0003' bom_type = 'WLP' plan_product_id = 'HB3-WLP' facid = 'FAB-CJU' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0004 제품 매핑 없음
      ( if_id = 'GS0004' bom_type = 'PKG' plan_product_id = 'D5P24G-FBGA' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0005 제품 모호 (구자재번호 ZGSAMB01 / 공통코드 ZGSAMB02)
      ( if_id = 'GS0005' bom_type = 'PKG' plan_product_id = 'AMB-PKG-01' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0006 플랜트 매핑 없음
      ( if_id = 'GS0006' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA' facid = 'FAB-XXX' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0007 BOM 유형 TST → 용도 매핑 없음
      ( if_id = 'GS0007' bom_type = 'TST' plan_product_id = 'D5P16G-FBGA' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0008 부품 매핑 없음 → 부분 BOM 금지
      ( if_id = 'GS0008' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-08' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0009 부품 모호
      ( if_id = 'GS0009' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-09' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " GS0010~13: 생성 후 SAP 에서 변경 (ZCL_CIH_GSBOM_TEST)
      ( if_id = 'GS0010' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-10' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      ( if_id = 'GS0011' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-11' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      ( if_id = 'GS0012' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-12' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      ( if_id = 'GS0013' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-13' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      " v1.3: GS0015 HBM 다이 적층 (같은 다이 2줄, H1 R-1) / GS0016 기준수량 변경 (H2 P-1) / GS0017 BOM 삭제 (H2 P-5)
      ( if_id = 'GS0015' bom_type = 'PKG' plan_product_id = 'H3P16G-HBM-15' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      ( if_id = 'GS0016' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-16' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' )
      ( if_id = 'GS0017' bom_type = 'PKG' plan_product_id = 'D5P16G-FBGA-17' facid = 'FAB-ICN' valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' ) ).
    lt_i = VALUE #(
      ( if_id = 'GS0000' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0001' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0001' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0001' item_seq = '0003' comp_product_id = 'WIRE-AU20' comp_qty = '0.12' comp_unit = 'M' )
      ( if_id = 'GS0001' item_seq = '0004' comp_product_id = 'EMC-G700' comp_qty = '0.05' comp_unit = 'G' )
      ( if_id = 'GS0002' item_seq = '0001' comp_product_id = 'D5P16G-FBGA' comp_qty = '8' comp_unit = 'ST' )
      ( if_id = 'GS0002' item_seq = '0002' comp_product_id = 'PCB-RDIMM10' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0003' item_seq = '0001' comp_product_id = 'D5W16G-WAF' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0003' item_seq = '0002' comp_product_id = 'BUMP-CU01' comp_qty = '2000' comp_unit = 'ST' )
      ( if_id = 'GS0004' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0005' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0006' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0007' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0008' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0008' item_seq = '0002' comp_product_id = 'SUB-UNKNOWN' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0008' item_seq = '0003' comp_product_id = 'WIRE-AU20' comp_qty = '0.1' comp_unit = 'M' )
      ( if_id = 'GS0009' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0009' item_seq = '0002' comp_product_id = 'AMB-COMP-01' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0010' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0010' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0010' item_seq = '0003' comp_product_id = 'WIRE-AU20' comp_qty = '0.12' comp_unit = 'M' )
      ( if_id = 'GS0011' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0011' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0011' item_seq = '0003' comp_product_id = 'WIRE-AU20' comp_qty = '0.12' comp_unit = 'M' )
      ( if_id = 'GS0012' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0012' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0013' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0013' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0015' item_seq = '0001' comp_product_id = 'HBM-DIE-16G' comp_qty = '4' comp_unit = 'ST' )
      ( if_id = 'GS0015' item_seq = '0002' comp_product_id = 'HBM-DIE-16G' comp_qty = '4' comp_unit = 'ST' )
      ( if_id = 'GS0015' item_seq = '0003' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0016' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0016' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0017' item_seq = '0001' comp_product_id = 'D5D16G-DIE' comp_qty = '1' comp_unit = 'ST' )
      ( if_id = 'GS0017' item_seq = '0002' comp_product_id = 'SUB-FBGA78' comp_qty = '1' comp_unit = 'ST' ) ).

    SELECT if_id FROM zat_cih_gsbomh INTO TABLE @DATA(lt_exist).
    LOOP AT lt_h INTO DATA(h) WHERE if_id IS NOT INITIAL.
      IF line_exists( lt_exist[ if_id = h-if_id ] ).
        DELETE lt_h.
        DELETE lt_i WHERE if_id = h-if_id.
      ENDIF.
    ENDLOOP.
    IF lt_h IS INITIAL.
      out->write( |inbound: already loaded| ).
      RETURN.
    ENDIF.
    INSERT zat_cih_gsbomh FROM TABLE @lt_h.
    INSERT zat_cih_gsbomi FROM TABLE @lt_i.
    COMMIT WORK.
    out->write( |inbound: { lines( lt_h ) } headers, { lines( lt_i ) } items| ).
  ENDMETHOD.

ENDCLASS.
