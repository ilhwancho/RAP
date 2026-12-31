*&---------------------------------------------------------------------*
*& Include ZSD_ORDER_MONITOR_F01 - 서브루틴
*&---------------------------------------------------------------------*
FORM init_selection.
  s_audat-sign   = 'I'.
  s_audat-option = 'BT'.
  s_audat-low    = sy-datum - 90.
  s_audat-high   = sy-datum.
  APPEND s_audat.
ENDFORM.

FORM check_selection.
  DATA lv_vkorg TYPE tvko-vkorg.
  SELECT SINGLE vkorg FROM tvko INTO lv_vkorg WHERE vkorg = p_vkorg.
  IF sy-subrc <> 0.
    MESSAGE e002 WITH p_vkorg.
  ENDIF.
ENDFORM.

FORM check_authority.
  AUTHORITY-CHECK OBJECT 'V_VBAK_VKO'
    ID 'VKORG' FIELD p_vkorg
    ID 'VTWEG' DUMMY
    ID 'SPART' DUMMY
    ID 'ACTVT' FIELD '03'.
  IF sy-subrc <> 0.
    MESSAGE e003 WITH p_vkorg.
  ENDIF.
ENDFORM.

FORM select_orders.
  SELECT vbak~vbeln vbap~posnr vbak~vkorg vbak~kunnr vbak~audat vbak~vdatu
         vbap~matnr vbap~kwmeng vbap~vrkme vbap~netwr vbap~waerk
         vbap~lfsta vbap~abgru
    INTO CORRESPONDING FIELDS OF TABLE gt_order
    FROM vbak INNER JOIN vbap ON vbap~vbeln = vbak~vbeln
    WHERE vbak~vkorg = p_vkorg
      AND vbak~kunnr IN s_kunnr
      AND vbak~vbeln IN s_vbeln
      AND vbak~audat IN s_audat
      AND vbak~vbtyp = 'C'
      AND vbap~matnr IN s_matnr.

  IF p_open = 'X'.
    DELETE gt_order WHERE lfsta = 'C' OR abgru <> space.
  ENDIF.
  SORT gt_order BY vdatu vbeln posnr.
ENDFORM.

FORM complete_data.
  LOOP AT gt_order INTO gs_order.
    SELECT SINGLE name1 FROM kna1 INTO gs_order-name1
      WHERE kunnr = gs_order-kunnr.
    SELECT SINGLE maktx FROM makt INTO gs_order-maktx
      WHERE matnr = gs_order-matnr
        AND spras = sy-langu.

    gs_order-days_late = sy-datum - gs_order-vdatu.
    IF gs_order-lfsta = 'C' OR gs_order-abgru <> space.
      gs_order-light = '0'.
    ELSEIF gs_order-days_late > 0.
      gs_order-light = '1'.
    ELSEIF gs_order-days_late > gc_warn_days * -1.
      gs_order-light = '2'.
    ELSE.
      gs_order-light = '3'.
    ENDIF.
    MODIFY gt_order FROM gs_order.
  ENDLOOP.

  IF p_late = 'X'.
    DELETE gt_order WHERE light <> '1'.
  ENDIF.
ENDFORM.

FORM add_field USING iv_name TYPE c iv_text TYPE c iv_hotspot TYPE c.
  DATA ls_fieldcat TYPE slis_fieldcat_alv.
  ls_fieldcat-fieldname = iv_name.
  ls_fieldcat-seltext_m = iv_text.
  ls_fieldcat-hotspot   = iv_hotspot.
  CASE iv_name.
    WHEN 'NETWR'.
      ls_fieldcat-cfieldname = 'WAERK'.
      ls_fieldcat-do_sum     = 'X'.
    WHEN 'KWMENG'.
      ls_fieldcat-qfieldname = 'VRKME'.
  ENDCASE.
  APPEND ls_fieldcat TO gt_fieldcat.
ENDFORM.

FORM display_alv.
  REFRESH gt_fieldcat.
  PERFORM add_field USING 'VBELN'     '판매오더'     'X'.
  PERFORM add_field USING 'POSNR'     '품목'         ' '.
  PERFORM add_field USING 'KUNNR'     '고객'         ' '.
  PERFORM add_field USING 'NAME1'     '고객명'       ' '.
  PERFORM add_field USING 'AUDAT'     '오더일'       ' '.
  PERFORM add_field USING 'VDATU'     '납품요청일'   ' '.
  PERFORM add_field USING 'DAYS_LATE' '지연일수'     ' '.
  PERFORM add_field USING 'MATNR'     '자재'         ' '.
  PERFORM add_field USING 'MAKTX'     '자재명'       ' '.
  PERFORM add_field USING 'KWMENG'    '수량'         ' '.
  PERFORM add_field USING 'VRKME'     '단위'         ' '.
  PERFORM add_field USING 'NETWR'     '금액'         ' '.
  PERFORM add_field USING 'WAERK'     '통화'         ' '.
  PERFORM add_field USING 'ABGRU'     '거절사유'     ' '.

  gs_layout-box_fieldname     = 'SEL'.
  gs_layout-lights_fieldname  = 'LIGHT'.
  gs_layout-colwidth_optimize = 'X'.

  CALL FUNCTION 'REUSE_ALV_GRID_DISPLAY'
    EXPORTING
      i_callback_program       = sy-repid
      i_callback_pf_status_set = 'SET_STATUS'
      i_callback_user_command  = 'USER_COMMAND'
      is_layout                = gs_layout
      it_fieldcat              = gt_fieldcat
      i_save                   = 'A'
    TABLES
      t_outtab                 = gt_order
    EXCEPTIONS
      program_error            = 1
      OTHERS                   = 2.
  IF sy-subrc <> 0.
    MESSAGE e004.
  ENDIF.
ENDFORM.

FORM set_status USING it_extab TYPE slis_t_extab.
  SET PF-STATUS 'ZSTANDARD' EXCLUDING it_extab.
ENDFORM.

FORM user_command USING iv_ucomm    TYPE sy-ucomm
                        is_selfield TYPE slis_selfield.
  CASE iv_ucomm.
    WHEN '&IC1'.
      READ TABLE gt_order INTO gs_order INDEX is_selfield-tabindex.
      IF sy-subrc = 0 AND is_selfield-fieldname = 'VBELN'.
        SET PARAMETER ID 'AUN' FIELD gs_order-vbeln.
        CALL TRANSACTION 'VA03' AND SKIP FIRST SCREEN.
      ENDIF.
    WHEN 'ZDATE'.
      PERFORM change_date.
      is_selfield-refresh = 'X'.
    WHEN 'ZREJ'.
      PERFORM reject_items.
      is_selfield-refresh = 'X'.
  ENDCASE.
ENDFORM.

FORM change_date.
  DATA: lt_fields TYPE STANDARD TABLE OF sval,
        ls_field  TYPE sval,
        lv_rc     TYPE c LENGTH 1,
        lv_date   TYPE vbak-vdatu,
        ls_head   TYPE bapisdh1,
        ls_headx  TYPE bapisdh1x,
        lt_return TYPE STANDARD TABLE OF bapiret2.

  ls_field-tabname   = 'VBAK'.
  ls_field-fieldname = 'VDATU'.
  APPEND ls_field TO lt_fields.
  CALL FUNCTION 'POPUP_GET_VALUES'
    EXPORTING
      popup_title = '새 납품요청일'
    IMPORTING
      returncode  = lv_rc
    TABLES
      fields      = lt_fields
    EXCEPTIONS
      OTHERS      = 1.
  IF sy-subrc <> 0 OR lv_rc = 'A'.
    RETURN.
  ENDIF.
  READ TABLE lt_fields INTO ls_field INDEX 1.
  lv_date = ls_field-value.
  IF lv_date < sy-datum.
    MESSAGE i005.
    RETURN.
  ENDIF.

  LOOP AT gt_order INTO gs_order WHERE sel = 'X'.
    CLEAR: ls_head, ls_headx, lt_return.
    ls_head-req_date_h  = lv_date.
    ls_headx-req_date_h = 'X'.
    ls_headx-updateflag = 'U'.
    CALL FUNCTION 'BAPI_SALESORDER_CHANGE'
      EXPORTING
        salesdocument    = gs_order-vbeln
        order_header_in  = ls_head
        order_header_inx = ls_headx
      TABLES
        return           = lt_return.
    PERFORM finish_bapi TABLES lt_return USING 'DATE'.
    IF sy-subrc = 0.
      gs_order-vdatu = lv_date.
      MODIFY gt_order FROM gs_order.
    ENDIF.
  ENDLOOP.
ENDFORM.

FORM reject_items.
  DATA: ls_headx  TYPE bapisdh1x,
        lt_item   TYPE STANDARD TABLE OF bapisditm,
        ls_item   TYPE bapisditm,
        lt_itemx  TYPE STANDARD TABLE OF bapisditmx,
        ls_itemx  TYPE bapisditmx,
        lt_return TYPE STANDARD TABLE OF bapiret2.

  LOOP AT gt_order INTO gs_order WHERE sel = 'X' AND lfsta <> 'C' AND abgru = space.
    CLEAR: ls_headx, lt_item, ls_item, lt_itemx, ls_itemx, lt_return.
    ls_headx-updateflag = 'U'.
    ls_item-itm_number  = gs_order-posnr.
    ls_item-reason_rej  = gc_reject_reason.
    APPEND ls_item TO lt_item.
    ls_itemx-itm_number = gs_order-posnr.
    ls_itemx-updateflag = 'U'.
    ls_itemx-reason_rej = 'X'.
    APPEND ls_itemx TO lt_itemx.
    CALL FUNCTION 'BAPI_SALESORDER_CHANGE'
      EXPORTING
        salesdocument    = gs_order-vbeln
        order_header_inx = ls_headx
      TABLES
        return           = lt_return
        order_item_in    = lt_item
        order_item_inx   = lt_itemx.
    PERFORM finish_bapi TABLES lt_return USING 'REJ'.
    IF sy-subrc = 0.
      gs_order-abgru = gc_reject_reason.
      MODIFY gt_order FROM gs_order.
    ENDIF.
  ENDLOOP.
ENDFORM.

FORM finish_bapi TABLES it_return STRUCTURE bapiret2
                 USING  iv_action TYPE c.
  DATA ls_log TYPE zsd_ordlog.

  LOOP AT it_return WHERE type = 'E' OR type = 'A'.
    EXIT.
  ENDLOOP.
  IF sy-subrc = 0.
    CALL FUNCTION 'BAPI_TRANSACTION_ROLLBACK'.
    ls_log-status  = 'E'.
    ls_log-message = it_return-message.
  ELSE.
    CALL FUNCTION 'BAPI_TRANSACTION_COMMIT'
      EXPORTING
        wait = 'X'.
    ls_log-status = 'S'.
  ENDIF.

  ls_log-vbeln  = gs_order-vbeln.
  ls_log-posnr  = gs_order-posnr.
  ls_log-action = iv_action.
  ls_log-uname  = sy-uname.
  ls_log-datum  = sy-datum.
  ls_log-uzeit  = sy-uzeit.
  INSERT zsd_ordlog FROM ls_log.
  COMMIT WORK.
ENDFORM.
