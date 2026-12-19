"! <p>GSCM BOM UAT 정리 — U* 수신 건으로 만든 SAP BOM 삭제 + U* 수신 데이터 삭제</p>
"! UAT 자재(ZGSU*)는 남긴다 (다음 UAT 라운드에서 재사용, 자재 삭제는 보관 기간 정책 대상).
"! BOM 이 많으면 HTTP 시간 제한 때문에 1회 최대 60건 삭제 → 남은 게 있으면 다시 실행.
CLASS zcl_cih_gsbom_uat_clean DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
ENDCLASS.



CLASS zcl_cih_gsbom_uat_clean IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    " UAT 자재로 만든 BOM 전부 (수신 상태와 무관 — 수신 행 없이 BOM 만 남은 경우도 지움)
    SELECT DISTINCT billofmaterial, billofmaterialvariant, material, plant
      FROM i_materialbomlink
      WHERE material LIKE 'ZGSU%' AND billofmaterialcategory = 'M'
      INTO TABLE @DATA(lt_bom) UP TO 60 ROWS.
    DATA(n) = 0.
    LOOP AT lt_bom INTO DATA(b).
      MODIFY ENTITIES OF i_billofmaterialtp_2
        ENTITY billofmaterial DELETE FROM VALUE #( ( billofmaterial = b-billofmaterial billofmaterialcategory = 'M'
                        billofmaterialvariant = b-billofmaterialvariant billofmaterialversion = ''
                        engineeringchangedocument = '' material = b-material plant = b-plant ) )
        FAILED DATA(f).
      IF f IS NOT INITIAL.
        ROLLBACK ENTITIES.
        out->write( |{ b-billofmaterial }: delete failed| ).
        CONTINUE.
      ENDIF.
      COMMIT ENTITIES RESPONSE OF i_billofmaterialtp_2 FAILED DATA(cf).
      IF cf IS NOT INITIAL.
        ROLLBACK ENTITIES.
        out->write( |{ b-billofmaterial }: commit failed| ).
      ELSE.
        n += 1.
      ENDIF.
    ENDLOOP.
    out->write( |SAP BOM deleted: { n }| ).
    IF lines( lt_bom ) = 60.
      out->write( `more BOMs left — run again` ).
      RETURN.
    ENDIF.
    DELETE FROM zat_cih_gsbomi WHERE if_id LIKE 'U%'.
    DATA(ni) = sy-dbcnt.
    DELETE FROM zat_cih_gsbomh WHERE if_id LIKE 'U%'.
    out->write( |inbound deleted: { sy-dbcnt } headers, { ni } items| ).
    COMMIT WORK.
  ENDMETHOD.

ENDCLASS.
