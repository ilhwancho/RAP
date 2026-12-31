@EndUserText.label : '오더 모니터 처리 로그'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #A
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zsd_ordlog {

  key mandt : mandt not null;
  key vbeln : vbeln_va not null;
  key posnr : posnr_va not null;
  key datum : sydatum not null;
  key uzeit : syuzeit not null;
  action    : abap.char(4);
  status    : abap.char(1);
  message   : abap.char(220);
  uname     : syuname;

}
