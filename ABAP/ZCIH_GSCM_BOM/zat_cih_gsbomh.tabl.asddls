@EndUserText.label : 'GSCM BOM header (inbound + process status)'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #A
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zat_cih_gsbomh {

  key client      : abap.clnt not null;
  key if_id       : abap.char(20) not null;
  bom_type        : abap.char(3);
  plan_product_id : abap.char(40);
  facid           : abap.char(10);
  valid_from      : abap.dats;
  @Semantics.quantity.unitOfMeasure : 'zat_cih_gsbomh.base_unit'
  base_qty        : abap.quan(13,3);
  base_unit       : abap.unit(3);
  if_date         : abap.dats;
  latest_flag     : abap_boolean;
  proc_status     : abap.char(1);
  sap_bom         : abap.char(8);
  proc_msg        : abap.char(220);
  proc_date       : abap.dats;
  proc_time       : abap.tims;
  proc_by         : abap.char(12);

}
