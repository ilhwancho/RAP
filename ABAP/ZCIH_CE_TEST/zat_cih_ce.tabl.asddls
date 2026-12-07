@EndUserText.label : 'Custom entity create test - latest'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #A
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zat_cih_ce {

  key client : abap.clnt not null;
  key id     : abap.char(10) not null;
  text       : abap.char(40);

}
