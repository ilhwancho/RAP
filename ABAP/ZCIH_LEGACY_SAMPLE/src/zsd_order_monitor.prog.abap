*&---------------------------------------------------------------------*
*& Report ZSD_ORDER_MONITOR
*& 판매오더 납기 모니터: 미납품 오더 조회, 납품요청일 변경, 품목 거절
*&---------------------------------------------------------------------*
REPORT zsd_order_monitor MESSAGE-ID zsd_ordmon.

INCLUDE zsd_order_monitor_top.
INCLUDE zsd_order_monitor_sel.
INCLUDE zsd_order_monitor_f01.

INITIALIZATION.
  PERFORM init_selection.

AT SELECTION-SCREEN.
  PERFORM check_selection.

START-OF-SELECTION.
  PERFORM check_authority.
  PERFORM select_orders.
  PERFORM complete_data.

END-OF-SELECTION.
  IF gt_order IS INITIAL.
    MESSAGE s001.
  ELSE.
    PERFORM display_alv.
  ENDIF.
