"! ZCL_CIH_RANGE_TO_WHERE 실행 테스트: 동적 WHERE 결과 건수 vs IN @range 결과 건수 비교
CLASS zcl_cih_range_to_where_demo DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
  PRIVATE SECTION.
    DATA out TYPE REF TO if_oo_adt_classrun_out.
    DATA failures TYPE i.
    METHODS report
      IMPORTING name TYPE string where TYPE string dyn TYPE i ref TYPE i.
    METHODS dyn_count
      IMPORTING where TYPE string RETURNING VALUE(cnt) TYPE i.
ENDCLASS.

CLASS zcl_cih_range_to_where_demo IMPLEMENTATION.
  METHOD if_oo_adt_classrun~main.
    me->out = out.
    DATA r_prod  TYPE RANGE OF i_product-product.
    DATA r_type  TYPE RANGE OF i_product-producttype.
    DATA r_date  TYPE RANGE OF i_product-creationdate.
    DATA r_wgt   TYPE RANGE OF i_product-grossweight.
    DATA r_grp   TYPE RANGE OF i_product-productgroup.
    DATA where   TYPE string.
    DATA dyn     TYPE i.
    DATA ref     TYPE i.

    SELECT COUNT(*) FROM i_product INTO @DATA(total).
    out->write( |I_Product 전체 건수: { total }| ).

    " 1) CP + E EQ (I/E 결합)
    SELECT SINGLE product FROM i_product INTO @DATA(any_prod).
    r_prod = VALUE #( ( sign = 'I' option = 'CP' low = '*1*' )
                      ( sign = 'E' option = 'EQ' low = any_prod ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCT' it_range = r_prod ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE product IN @r_prod INTO @ref.
    report( name = `1 CP + E EQ` where = where dyn = dyn ref = ref ).

    " 2) EQ 여러 건 (OR)
    r_type = VALUE #( ( sign = 'I' option = 'EQ' low = 'FERT' ) ( sign = 'I' option = 'EQ' low = 'HAWA' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCTTYPE' it_range = r_type ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE producttype IN @r_type INTO @ref.
    report( name = `2 EQ OR EQ` where = where dyn = dyn ref = ref ).

    " 3) 날짜 BT
    r_date = VALUE #( ( sign = 'I' option = 'BT' low = '20200101' high = '20261231' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'CREATIONDATE' it_range = r_date ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE creationdate IN @r_date INTO @ref.
    report( name = `3 DATE BT` where = where dyn = dyn ref = ref ).

    " 4) 숫자(packed) GT + NB
    r_wgt = VALUE #( ( sign = 'I' option = 'GT' low = '0.5' )
                     ( sign = 'E' option = 'BT' low = '10' high = '100' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'GROSSWEIGHT' it_range = r_wgt ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE grossweight IN @r_wgt INTO @ref.
    report( name = `4 NUM GT, E BT` where = where dyn = dyn ref = ref ).

    " 5) 음수, NB, LE
    r_wgt = VALUE #( ( sign = 'I' option = 'NB' low = '-5' high = '1' ) ( sign = 'I' option = 'LE' low = '-1' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'GROSSWEIGHT' it_range = r_wgt ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE grossweight IN @r_wgt INTO @ref.
    report( name = `5 NUM NB, negative` where = where dyn = dyn ref = ref ).

    " 6) NP, CP 와일드카드 없음, + 와일드카드
    r_prod = VALUE #( ( sign = 'I' option = 'NP' low = '*0*' )
                      ( sign = 'I' option = 'CP' low = any_prod )
                      ( sign = 'I' option = 'CP' low = '+++' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCT' it_range = r_prod ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE product IN @r_prod INTO @ref.
    report( name = `6 NP / CP exact / +` where = where dyn = dyn ref = ref ).

    " 7) 특수문자: 작은따옴표, %, _, #* (CP 이스케이프)
    r_prod = VALUE #( ( sign = 'I' option = 'EQ' low = `O'BRIEN` )
                      ( sign = 'I' option = 'CP' low = '*%*' )
                      ( sign = 'I' option = 'CP' low = '*_*' )
                      ( sign = 'I' option = 'CP' low = 'A#*B*' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCT' it_range = r_prod ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE product IN @r_prod INTO @ref.
    report( name = `7 quote / % / _ / #*` where = where dyn = dyn ref = ref ).

    " 8) E 만 있음 + NE/GE/LT
    r_grp = VALUE #( ( sign = 'E' option = 'LT' low = 'A' ) ( sign = 'E' option = 'GE' low = 'Z' ) ).
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCTGROUP' it_range = r_grp ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE productgroup IN @r_grp INTO @ref.
    report( name = `8 E only` where = where dyn = dyn ref = ref ).

    " 9) 빈 레인지 → 빈 문자열 (조건 없음)
    CLEAR r_grp.
    where = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCTGROUP' it_range = r_grp ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product WHERE productgroup IN @r_grp INTO @ref.
    report( name = `9 empty` where = where dyn = dyn ref = ref ).

    " 10) combine (빈 레인지 건너뜀)
    r_type = VALUE #( ( sign = 'I' option = 'NE' low = 'FERT' ) ).
    r_date = VALUE #( ( sign = 'I' option = 'GE' low = '20240101' ) ).
    where = zcl_cih_range_to_where=>combine( VALUE #( ( field = `ProductType`  range = REF #( r_type ) )
                                                      ( field = `CreationDate` range = REF #( r_date ) )
                                                      ( field = `ProductGroup` range = REF #( r_grp ) ) ) ).
    dyn = dyn_count( where ).
    SELECT COUNT(*) FROM i_product
      WHERE producttype IN @r_type AND creationdate IN @r_date AND productgroup IN @r_grp INTO @ref.
    report( name = `10 combine` where = where dyn = dyn ref = ref ).

    " 11) 레인지가 아닌 테이블 → 예외
    TRY.
        zcl_cih_range_to_where=>convert( iv_field = 'X' it_range = VALUE string_table( ( `a` ) ) ).
        failures += 1.
        out->write( `[FAIL] 11 non-range: 예외 없음` ).
      CATCH cx_sy_create_data_error.
        out->write( `[ OK ] 11 non-range: cx_sy_create_data_error` ).
    ENDTRY.

    out->write( |결과: 실패 { failures }건| ).
  ENDMETHOD.

  METHOD dyn_count.
    TRY.
        SELECT COUNT(*) FROM i_product WHERE (where) INTO @cnt.
      CATCH cx_sy_dynamic_osql_error INTO DATA(x).
        out->write( |       ERROR { x->get_text( ) }| ).
        cnt = -1.
    ENDTRY.
  ENDMETHOD.

  METHOD report.
    IF dyn <> ref.
      failures += 1.
    ENDIF.
    out->write( |{ COND #( WHEN dyn = ref THEN `[ OK ]` ELSE `[FAIL]` ) } { name }: dyn={ dyn } ref={ ref }| ).
    out->write( |       WHERE { where }| ).
  ENDMETHOD.
ENDCLASS.
