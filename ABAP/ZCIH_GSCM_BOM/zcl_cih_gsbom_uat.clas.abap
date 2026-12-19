"! <p>GSCM BOM UAT (H4, 가정) — 현실적·지저분한 데이터 + 성능 측정</p>
"! classrun 1회마다 데이터 상태를 보고 다음 단계 1개를 수행한다 (HTTP 시간 제한 회피).
"! <ol>
"! <li>적재: UAT 자재 ZGSU001~045, 수신 U00001~U00255 (정상·지저분), 대량 U10000~U12999 (매핑 불가 3000건 × 5줄)</li>
"! <li>생성 Job: U00001~U00255 (BOM 생성 처리량)</li>
"! <li>생성 Job: 대량 3000건 (오류 처리 처리량)</li>
"! <li>측정: 체크 뷰 조회 시간 (3회 중앙값)</li>
"! </ol>
"! 정리는 ZCL_CIH_GSBOM_UAT_CLEAN.
CLASS zcl_cih_gsbom_uat DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
  PRIVATE SECTION.
    DATA out TYPE REF TO if_oo_adt_classrun_out.
    METHODS load.
    METHODS products.
    METHODS run_job IMPORTING iv_low TYPE zat_cih_gsbomh-if_id iv_high TYPE zat_cih_gsbomh-if_id.
    METHODS measure.
    METHODS pid IMPORTING i TYPE i RETURNING VALUE(r) TYPE string.
ENDCLASS.



CLASS zcl_cih_gsbom_uat IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    me->out = out.
    SELECT SINGLE proc_status FROM zat_cih_gsbomh WHERE if_id = 'U00001' INTO @DATA(s1).
    IF sy-subrc <> 0.
      out->write( `== 1. 적재` ).
      products( ).
      load( ).
      RETURN.
    ENDIF.
    IF s1 IS INITIAL.
      out->write( `== 2. 생성 Job — U00001~U00255` ).
      run_job( iv_low = 'U00001' iv_high = 'U00255' ).
      RETURN.
    ENDIF.
    SELECT SINGLE proc_status FROM zat_cih_gsbomh WHERE if_id = 'U10000' INTO @DATA(s2).
    IF s2 IS INITIAL.
      out->write( `== 3. 생성 Job — 대량 U10000~U12999 (전부 매핑 불가)` ).
      run_job( iv_low = 'U10000' iv_high = 'U12999' ).
      RETURN.
    ENDIF.
    out->write( `== 4. 체크 뷰 성능` ).
    measure( ).
  ENDMETHOD.


  METHOD pid.
    r = |UAT-PKG-{ i WIDTH = 3 ALIGN = RIGHT PAD = '0' }|.
  ENDMETHOD.


  METHOD products.
    DATA lt TYPE zcl_cih_gsbom_setup=>tt_prod.
    DO 45 TIMES.
      APPEND VALUE #( product = |ZGSU{ sy-index WIDTH = 3 ALIGN = RIGHT PAD = '0' }| type = 'FERT' unit = 'ST'
                      oldid = pid( sy-index ) text = |UAT product { sy-index }| ) TO lt.
    ENDDO.
    SELECT product FROM i_product FOR ALL ENTRIES IN @lt WHERE product = @lt-product INTO TABLE @DATA(lt_exist).
    DATA(n) = 0.
    LOOP AT lt INTO DATA(p).
      IF line_exists( lt_exist[ product = p-product ] ).
        CONTINUE.
      ENDIF.
      MODIFY ENTITIES OF i_producttp_2
        ENTITY product
          CREATE FIELDS ( product producttype baseunit industrysector productoldid )
          WITH VALUE #( ( %cid = 'P' %data-product = p-product %data-producttype = p-type
                          %data-baseunit = p-unit %data-industrysector = 'M' %data-productoldid = p-oldid ) )
        FAILED DATA(f0).
      MODIFY ENTITIES OF i_producttp_2
        ENTITY product
          CREATE BY \_productdescription FIELDS ( language productdescription )
          WITH VALUE #( ( product = p-product
                          %target = VALUE #( ( %cid = 'D1' product = p-product language = 'E' productdescription = p-text ) ) ) )
          CREATE BY \_productplant FIELDS ( plant )
          WITH VALUE #( ( product = p-product
                          %target = VALUE #( ( %cid = 'L1' product = p-product plant = '4310' )
                                             ( %cid = 'L2' product = p-product plant = '4330' ) ) ) )
        FAILED DATA(f1).
      IF f0 IS NOT INITIAL OR f1 IS NOT INITIAL.
        ROLLBACK ENTITIES.
        out->write( |{ p-product }: modify failed| ).
        CONTINUE.
      ENDIF.
      COMMIT ENTITIES RESPONSE OF i_producttp_2 FAILED DATA(cf).
      IF cf IS NOT INITIAL.
        ROLLBACK ENTITIES.
        out->write( |{ p-product }: commit failed| ).
      ELSE.
        n += 1.
      ENDIF.
    ENDLOOP.
    out->write( |products created: { n } (existing { lines( lt_exist ) })| ).
  ENDMETHOD.


  METHOD load.
    DATA: lt_h TYPE STANDARD TABLE OF zat_cih_gsbomh WITH EMPTY KEY,
          lt_i TYPE STANDARD TABLE OF zat_cih_gsbomi WITH EMPTY KEY.
    DATA(today) = cl_abap_context_info=>get_system_date( ).
    CONSTANTS lc_vf TYPE d VALUE '20261201'.

    " 헤더 1건 + 아이템 추가용 매크로 대신 로컬 람다가 없으므로 인라인
    DO 255 TIMES.
      DATA(k) = sy-index.
      DATA(id) = CONV zat_cih_gsbomh-if_id( |U{ k WIDTH = 5 ALIGN = RIGHT PAD = '0' }| ).
      DATA(h) = VALUE zat_cih_gsbomh( if_id = id bom_type = 'PKG' facid = 'FAB-ICN' valid_from = lc_vf
                                      base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' ).
      DATA(items) = VALUE string_table( ).   " comp|qty|unit
      IF k <= 30.                              " 정상 PKG. 3건 중 1건은 HBM (같은 다이 2줄 적층)
        h-plan_product_id = pid( k ).
        items = COND #( WHEN k MOD 3 = 0
                        THEN VALUE #( ( `HBM-DIE-16G|4|ST` ) ( `HBM-DIE-16G|4|ST` ) ( `SUB-FBGA78|1|ST` ) )
                        ELSE VALUE #( ( `D5D16G-DIE|1|ST` ) ( `SUB-FBGA78|1|ST` ) ( `WIRE-AU20|0.12|M` ) ( `EMC-G700|0.05|G` ) ) ).
      ELSEIF k <= 38.                          " 정상 MODULE
        h-plan_product_id = pid( k ). h-bom_type = 'MOD'.
        items = VALUE #( ( `D5P16G-FBGA|8|ST` ) ( `PCB-RDIMM10|1|ST` ) ).
      ELSEIF k <= 40.                          " 정상 WLP (CJU)
        h-plan_product_id = pid( k ). h-bom_type = 'WLP'. h-facid = 'FAB-CJU'.
        items = VALUE #( ( `D5W16G-WAF|1|ST` ) ( `BUMP-CU01|2000|ST` ) ).
      ELSEIF k <= 42.                          " 부품 수량 0
        h-plan_product_id = pid( k ).
        items = VALUE #( ( `D5D16G-DIE|0|ST` ) ( `SUB-FBGA78|1|ST` ) ).
      ELSEIF k <= 44.                          " 부품 단위가 SAP 기본단위와 다름 (EA vs ST)
        h-plan_product_id = pid( k ).
        items = VALUE #( ( `D5D16G-DIE|1|EA` ) ( `SUB-FBGA78|1|ST` ) ).
      ELSEIF k = 45.                           " 큰 BOM 120줄
        h-plan_product_id = pid( k ).
        DO 120 TIMES.
          APPEND SWITCH string( sy-index MOD 4 WHEN 0 THEN `D5D16G-DIE|1|ST` WHEN 1 THEN `SUB-FBGA78|1|ST`
                                WHEN 2 THEN `WIRE-AU20|0.01|M` ELSE `EMC-G700|0.01|G` ) TO items.
        ENDDO.
      ELSEIF k <= 85.                          " 소문자 제품 ID (I/F 규약 위반, ISS14)
        h-plan_product_id = to_lower( pid( k - 45 ) ).
        items = VALUE #( ( `D5D16G-DIE|1|ST` ) ).
      ELSEIF k <= 105.                         " 앞 공백 부품 ID → 부품 매핑 불가 (MOD 로 보내 BOM 없는 조합)
        h-plan_product_id = pid( k - 85 ). h-bom_type = 'MOD'.
        items = VALUE #( ( ` D5D16G-DIE|1|ST` ) ( `PCB-RDIMM10|1|ST` ) ).
      ELSEIF k <= 145.                         " 미등록 공장
        h-plan_product_id = pid( k - 105 ). h-facid = 'FAB-WUX'.
        items = VALUE #( ( `D5D16G-DIE|1|ST` ) ).
      ELSEIF k <= 245.                         " 이전 버전 (최신 아님 → 무시돼야 함)
        h-plan_product_id = pid( ( k - 146 ) MOD 40 + 1 ). h-latest_flag = ''.
        items = VALUE #( ( `D5D16G-DIE|2|ST` ) ).
      ELSE.                                    " 같은 제품 재전송 (최신 플래그 2건 — GSCM 데이터 품질 문제)
        h-plan_product_id = pid( k - 245 ).
        items = VALUE #( ( `D5D16G-DIE|1|ST` ) ( `SUB-FBGA78|1|ST` ) ( `WIRE-AU20|0.12|M` ) ( `EMC-G700|0.05|G` ) ).
      ENDIF.
      APPEND h TO lt_h.
      LOOP AT items INTO DATA(it).
        SPLIT it AT '|' INTO DATA(c) DATA(q) DATA(u).
        APPEND VALUE #( if_id = id item_seq = sy-tabix comp_product_id = c comp_qty = q comp_unit = u ) TO lt_i.
      ENDLOOP.
    ENDDO.
    " 대량: 매핑 불가 3000건 × 5줄 (뷰·Job 성능용)
    DO 3000 TIMES.
      id = |U{ 9999 + sy-index }|.
      APPEND VALUE #( if_id = id bom_type = 'PKG' plan_product_id = |BAL-{ sy-index }| facid = 'FAB-ICN'
                      valid_from = lc_vf base_qty = 1 base_unit = 'ST' if_date = today latest_flag = 'X' ) TO lt_h.
      DO 5 TIMES.
        APPEND VALUE #( if_id = id item_seq = sy-index comp_product_id = `D5D16G-DIE` comp_qty = 1 comp_unit = 'ST' ) TO lt_i.
      ENDDO.
    ENDDO.
    INSERT zat_cih_gsbomh FROM TABLE @lt_h.
    INSERT zat_cih_gsbomi FROM TABLE @lt_i.
    COMMIT WORK.
    out->write( |inbound: { lines( lt_h ) } headers, { lines( lt_i ) } items| ).
  ENDMETHOD.


  METHOD run_job.
    DATA(job) = NEW zcl_cih_gsbom_create( ).
    job->if_id = VALUE #( ( sign = 'I' option = 'BT' low = iv_low high = iv_high ) ).
    DATA(t0) = utclong_current( ).
    TRY.
        job->if_apj_rt_run~execute( ).
      CATCH cx_apj_rt_content INTO DATA(lx).
        out->write( lx->get_text( ) ).
    ENDTRY.
    DATA(sec) = utclong_diff( high = utclong_current( ) low = t0 ).
    DATA(n) = lines( job->results ).
    out->write( |processed { n } in { sec DECIMALS = 1 } s ({ COND decfloat34( WHEN n > 0 THEN sec / n ) DECIMALS = 3 } s/건)| ).
    DATA(lt_res) = job->results.
    SELECT status, COUNT(*) AS cnt FROM @lt_res AS r GROUP BY status INTO TABLE @DATA(lt_cnt).
    LOOP AT lt_cnt INTO DATA(c).
      out->write( |  status { c-status }: { c-cnt }| ).
    ENDLOOP.
    " 상태 C 가 아닌 것 중 BOM 생성을 시도한 건(=저장 실패) 메시지 전부, 그 밖은 종류별 1건
    LOOP AT job->results INTO DATA(r) WHERE if_id < 'U10000'.
      IF r-status <> 'C'.
        out->write( |  { r-if_id } { r-status } { r-message }| ).
      ENDIF.
    ENDLOOP.
  ENDMETHOD.


  METHOD measure.
    TYPES: BEGIN OF ty_m, name TYPE string, rows TYPE i, sec TYPE decfloat34, END OF ty_m.
    DATA lt_m TYPE STANDARD TABLE OF ty_m WITH EMPTY KEY.
    DO 3 TIMES.
      DATA(t0) = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchk INTO TABLE @DATA(a1).
      APPEND VALUE #( name = `ZC 헤더 전체` rows = lines( a1 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
      t0 = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchk WHERE checkstatus <> 'OK' ORDER BY interfaceid INTO TABLE @DATA(a2) UP TO 200 ROWS.
      APPEND VALUE #( name = `ZC 헤더 오류만 첫 200 (리스트 첫 화면)` rows = lines( a2 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
      t0 = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchk WHERE interfaceid = 'U00045' INTO TABLE @DATA(a3).
      APPEND VALUE #( name = `ZC 헤더 1건 (Object Page)` rows = lines( a3 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
      t0 = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchkitem WHERE interfaceid = 'U00045' INTO TABLE @DATA(a4).
      APPEND VALUE #( name = `ZC 아이템 120줄 BOM` rows = lines( a4 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
      t0 = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchkitem INTO TABLE @DATA(a5).
      APPEND VALUE #( name = `ZC 아이템 전체` rows = lines( a5 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
      t0 = utclong_current( ).
      SELECT * FROM zc_cih_gsbomchksap INTO TABLE @DATA(a6).
      APPEND VALUE #( name = `ZC SAP 전용 아이템 전체` rows = lines( a6 ) sec = utclong_diff( high = utclong_current( ) low = t0 ) ) TO lt_m.
    ENDDO.
    " 3회 중 중앙값
    LOOP AT lt_m INTO DATA(m) GROUP BY m-name INTO DATA(g).
      DATA lt_g TYPE STANDARD TABLE OF decfloat34 WITH EMPTY KEY.
      CLEAR lt_g.
      DATA(rows) = 0.
      LOOP AT GROUP g INTO DATA(x).
        APPEND x-sec TO lt_g. rows = x-rows.
      ENDLOOP.
      SORT lt_g BY table_line.
      out->write( |{ g }: { rows } rows, median { lt_g[ 2 ] * 1000 DECIMALS = 0 } ms| ).
    ENDLOOP.
    " UAT 결과 분포
    SELECT checkstatus, COUNT(*) AS cnt FROM zi_cih_gsbomchk WHERE interfaceid BETWEEN 'U00001' AND 'U00255'
      GROUP BY checkstatus ORDER BY checkstatus INTO TABLE @DATA(lt_d).
    LOOP AT lt_d INTO DATA(d).
      out->write( |  UAT { d-checkstatus }: { d-cnt }| ).
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
