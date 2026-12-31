*&---------------------------------------------------------------------*
*& Include ZSD_ORDER_MONITOR_SEL - 선택 화면
*&---------------------------------------------------------------------*
SELECTION-SCREEN BEGIN OF BLOCK b1 WITH FRAME TITLE TEXT-b01.
  PARAMETERS:     p_vkorg TYPE vbak-vkorg OBLIGATORY.
  SELECT-OPTIONS: s_kunnr FOR vbak-kunnr,
                  s_vbeln FOR vbak-vbeln,
                  s_audat FOR vbak-audat OBLIGATORY,
                  s_matnr FOR vbap-matnr.
SELECTION-SCREEN END OF BLOCK b1.

SELECTION-SCREEN BEGIN OF BLOCK b2 WITH FRAME TITLE TEXT-b02.
  PARAMETERS: p_open AS CHECKBOX DEFAULT 'X',
              p_late AS CHECKBOX.
SELECTION-SCREEN END OF BLOCK b2.
