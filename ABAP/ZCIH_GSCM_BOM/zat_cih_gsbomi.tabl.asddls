@EndUserText.label : 'GSCM BOM item (inbound)'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #A
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zat_cih_gsbomi {

  key client      : abap.clnt not null;
  key if_id       : abap.char(20) not null;
  key item_seq    : abap.numc(4) not null;
  comp_product_id : abap.char(40);
  @Semantics.quantity.unitOfMeasure : 'zat_cih_gsbomi.comp_unit'
  comp_qty        : abap.quan(13,3);
  comp_unit       : abap.unit(3);

}
