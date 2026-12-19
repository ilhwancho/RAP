CLASS lhc_header DEFINITION INHERITING FROM cl_abap_behavior_handler.
  PRIVATE SECTION.
    CONSTANTS c_msgid TYPE symsgid VALUE 'ZCIH_GSBOM'.
    METHODS get_global_authorizations FOR GLOBAL AUTHORIZATION
      IMPORTING REQUEST requested_authorizations FOR Header RESULT result.
    METHODS checkheader FOR VALIDATE ON SAVE
      IMPORTING keys FOR Header~checkHeader.
    METHODS checkitems FOR VALIDATE ON SAVE
      IMPORTING keys FOR Header~checkItems.
    METHODS setinbound FOR DETERMINE ON SAVE
      IMPORTING keys FOR Header~setInbound.
ENDCLASS.

CLASS lhc_header IMPLEMENTATION.

  METHOD get_global_authorizations.
    " 호출 권한은 통신 약정(통신 사용자)·IAM 으로 통제. BO 안에서는 생성 허용
    IF requested_authorizations-%create = if_abap_behv=>mk-on.
      result-%create = if_abap_behv=>auth-allowed.
    ENDIF.
  ENDMETHOD.

  METHOD checkheader.
    " BR06 (M05): BOM 유형 PKG/MOD/WLP, 제품·공장·유효시작일·기준단위 필수, 기준수량 > 0
    READ ENTITIES OF zr_cih_gsbomin IN LOCAL MODE
      ENTITY Header FIELDS ( BOMType PlanProductID FactoryID ValidFrom BaseQuantity BaseUnit )
      WITH CORRESPONDING #( keys ) RESULT DATA(hdrs).
    LOOP AT hdrs INTO DATA(h).
      IF ( h-BOMType <> 'PKG' AND h-BOMType <> 'MOD' AND h-BOMType <> 'WLP' )
         OR h-PlanProductID IS INITIAL OR h-FactoryID IS INITIAL OR h-ValidFrom IS INITIAL
         OR h-BaseQuantity <= 0 OR h-BaseUnit IS INITIAL.
        APPEND VALUE #( %tky = h-%tky ) TO failed-header.
        APPEND VALUE #( %tky = h-%tky
                        %msg = new_message( id = c_msgid number = '005' severity = if_abap_behv_message=>severity-error
                                            v1 = h-InterfaceID ) ) TO reported-header.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  METHOD checkitems.
    " BR07 (M06): 아이템 0건 또는 부품·수량(>0)·단위 누락 → 헤더 포함 전체 거부 (부분 수신 금지)
    READ ENTITIES OF zr_cih_gsbomin IN LOCAL MODE
      ENTITY Header BY \_Item FIELDS ( ComponentPlanProductID GSCMQuantity GSCMUnit )
      WITH CORRESPONDING #( keys ) LINK DATA(links) RESULT DATA(items).
    LOOP AT keys INTO DATA(k).
      DATA(ok) = xsdbool( line_exists( links[ KEY id source-%tky = k-%tky ] ) ).
      LOOP AT links INTO DATA(l) USING KEY id WHERE source-%tky = k-%tky.
        DATA(i) = items[ KEY id %tky = l-target-%tky ].
        IF i-ComponentPlanProductID IS INITIAL OR i-GSCMQuantity <= 0 OR i-GSCMUnit IS INITIAL.
          ok = abap_false.
        ENDIF.
      ENDLOOP.
      IF ok = abap_false.
        APPEND VALUE #( %tky = k-%tky ) TO failed-header.
        APPEND VALUE #( %tky = k-%tky
                        %msg = new_message( id = c_msgid number = '006' severity = if_abap_behv_message=>severity-error
                                            v1 = k-InterfaceID ) ) TO reported-header.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.

  METHOD setinbound.
    " BR08: 수신일 = 오늘, 최신본, 미처리. 이전 최신본 해제는 saver (additional save)
    MODIFY ENTITIES OF zr_cih_gsbomin IN LOCAL MODE
      ENTITY Header UPDATE FIELDS ( InterfaceDate IsLatest ProcessStatus )
      WITH VALUE #( FOR k IN keys ( %tky          = k-%tky
                                    InterfaceDate = cl_abap_context_info=>get_system_date( )
                                    IsLatest      = abap_true
                                    ProcessStatus = space ) ).
  ENDMETHOD.

ENDCLASS.


CLASS lsc_zr_cih_gsbomin DEFINITION INHERITING FROM cl_abap_behavior_saver.
  PROTECTED SECTION.
    METHODS save_modified REDEFINITION.
ENDCLASS.

CLASS lsc_zr_cih_gsbomin IMPLEMENTATION.

  METHOD save_modified.
    " BR08 (A4): 같은 제품·공장·BOM 유형의 이전 최신본은 최신 해제 → 체크·생성은 새 수신 건만 대상
    LOOP AT create-header INTO DATA(h).
      UPDATE zat_cih_gsbomh SET latest_flag = @abap_false
        WHERE plan_product_id = @h-PlanProductID
          AND facid           = @h-FactoryID
          AND bom_type        = @h-BOMType
          AND if_id          <> @h-InterfaceID
          AND latest_flag     = @abap_true.
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
