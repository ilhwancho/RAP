*&---------------------------------------------------------------------*
*& Include ZSD_ORDER_MONITOR_TOP - 전역 선언
*&---------------------------------------------------------------------*
TABLES: vbak, vbap.
TYPE-POOLS: slis.

TYPES: BEGIN OF ty_order,
         sel       TYPE c LENGTH 1,
         light     TYPE c LENGTH 1,
         vbeln     TYPE vbak-vbeln,
         posnr     TYPE vbap-posnr,
         vkorg     TYPE vbak-vkorg,
         kunnr     TYPE vbak-kunnr,
         name1     TYPE kna1-name1,
         audat     TYPE vbak-audat,
         vdatu     TYPE vbak-vdatu,
         matnr     TYPE vbap-matnr,
         maktx     TYPE makt-maktx,
         kwmeng    TYPE vbap-kwmeng,
         vrkme     TYPE vbap-vrkme,
         netwr     TYPE vbap-netwr,
         waerk     TYPE vbap-waerk,
         lfsta     TYPE vbap-lfsta,
         abgru     TYPE vbap-abgru,
         days_late TYPE i,
       END OF ty_order.

CONSTANTS: gc_reject_reason TYPE vbap-abgru VALUE 'Z1',
           gc_warn_days     TYPE i VALUE 7.

DATA: gt_order    TYPE STANDARD TABLE OF ty_order,
      gs_order    TYPE ty_order,
      gt_fieldcat TYPE slis_t_fieldcat_alv,
      gs_layout   TYPE slis_layout_alv.
