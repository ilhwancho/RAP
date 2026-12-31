@EndUserText.label : 'CIH domain fixed value VH test order'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #A
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zat_cih_order {

  key client   : abap.clnt not null;
  key order_id : abap.char(10) not null;
  status       : zde_status;
  order_type   : zde_order_type;

}
