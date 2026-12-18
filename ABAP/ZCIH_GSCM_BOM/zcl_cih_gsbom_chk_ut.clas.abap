"! @testing ZI_CIH_GSBOMHCHK
"! ABAP Unit: ZI_CIH_GSBOMHCHK 헤더 체크 결과 (설계서 5-2 CM01~CM07 우선순위, CHECK_CRIT)
"! CDS test double 로 직접 의존 뷰(HSAP, HCNT, HSCNT)를 대체 → 시스템 데이터와 무관하게 반복 실행
CLASS zcl_cih_gsbom_chk_ut DEFINITION PUBLIC FINAL CREATE PUBLIC
  FOR TESTING RISK LEVEL HARMLESS DURATION SHORT.
  PRIVATE SECTION.
    CLASS-DATA env TYPE REF TO if_cds_test_environment.
    CLASS-METHODS class_setup.
    CLASS-METHODS class_teardown.
    METHODS setup.
    METHODS status_priority FOR TESTING.
    METHODS criticality FOR TESTING.
    METHODS load.
    METHODS check IMPORTING iv_if_id TYPE zi_cih_gsbomhchk-ifid
                            iv_status TYPE string
                            iv_crit   TYPE i.
ENDCLASS.


CLASS zcl_cih_gsbom_chk_ut IMPLEMENTATION.

  METHOD class_setup.
    env = cl_cds_test_environment=>create( i_for_entity = 'ZI_CIH_GSBOMHCHK' ).
  ENDMETHOD.

  METHOD class_teardown.
    env->destroy( ).
  ENDMETHOD.

  METHOD setup.
    env->clear_doubles( ).
    load( ).
  ENDMETHOD.

  METHOD load.
    DATA hdr TYPE STANDARD TABLE OF zi_cih_gsbomhsap WITH EMPTY KEY.
    DATA cnt TYPE STANDARD TABLE OF zi_cih_gsbomhcnt WITH EMPTY KEY.
    DATA sap TYPE STANDARD TABLE OF zi_cih_gsbomhscnt WITH EMPTY KEY.
    hdr = VALUE #(
      " CM01 이 다른 오류보다 먼저 (플랜트도 없지만 PRODUCT_NOT_FOUND)
      ( ifid = 'U01' prodstatus = 'NOT_FOUND' plant = ''     bomusage = ''  sapbomno = '' )
      ( ifid = 'U02' prodstatus = 'AMBIGUOUS' plant = '4310' bomusage = '1' sapbomno = '' )
      ( ifid = 'U03' prodstatus = 'OK'        plant = ''     bomusage = '1' sapbomno = '' )
      ( ifid = 'U04' prodstatus = 'OK'        plant = '4310' bomusage = ''  sapbomno = '' )
      ( ifid = 'U05' prodstatus = 'OK'        plant = '4310' bomusage = '1' sapbomno = '' )
      " 아이템 불일치가 SAP 초과 아이템(경고)보다 먼저
      ( ifid = 'U06' prodstatus = 'OK'        plant = '4310' bomusage = '1' sapbomno = '00000001' )
      ( ifid = 'U07' prodstatus = 'OK'        plant = '4310' bomusage = '1' sapbomno = '00000002' )
      " 집계 뷰에 행이 없으면 0 (coalesce) → OK
      ( ifid = 'U08' prodstatus = 'OK'        plant = '4310' bomusage = '1' sapbomno = '00000003' ) ).
    cnt = VALUE #( ( ifid = 'U06' erritemcnt = 1 comperrcnt = 0 ) ).
    sap = VALUE #( ( ifid = 'U06' saponlycnt = 2 ) ( ifid = 'U07' saponlycnt = 1 ) ).
    env->insert_test_data( i_data = hdr ).
    env->insert_test_data( i_data = cnt ).
    env->insert_test_data( i_data = sap ).
  ENDMETHOD.

  METHOD check.
    SELECT SINGLE checkstatus, checkcrit FROM zi_cih_gsbomhchk WHERE ifid = @iv_if_id INTO @DATA(r).
    cl_abap_unit_assert=>assert_subrc( msg = |{ iv_if_id } 행 없음| ).
    cl_abap_unit_assert=>assert_equals( act = condense( CONV string( r-checkstatus ) ) exp = iv_status msg = |{ iv_if_id } 상태| ).
    cl_abap_unit_assert=>assert_equals( act = CONV i( r-checkcrit ) exp = iv_crit msg = |{ iv_if_id } 색상| ).
  ENDMETHOD.

  METHOD status_priority.
    check( iv_if_id = 'U01' iv_status = `PRODUCT_NOT_FOUND` iv_crit = 1 ).
    check( iv_if_id = 'U02' iv_status = `PRODUCT_AMBIGUOUS` iv_crit = 1 ).
    check( iv_if_id = 'U03' iv_status = `PLANT_NOT_MAPPED`  iv_crit = 1 ).
    check( iv_if_id = 'U04' iv_status = `USAGE_NOT_MAPPED`  iv_crit = 1 ).
    check( iv_if_id = 'U05' iv_status = `SAP_BOM_MISSING`   iv_crit = 1 ).
    check( iv_if_id = 'U06' iv_status = `ITEM_MISMATCH`     iv_crit = 1 ).
  ENDMETHOD.

  METHOD criticality.
    check( iv_if_id = 'U07' iv_status = `SAP_EXTRA_ITEM` iv_crit = 2 ).
    check( iv_if_id = 'U08' iv_status = `OK`             iv_crit = 3 ).
  ENDMETHOD.

ENDCLASS.
