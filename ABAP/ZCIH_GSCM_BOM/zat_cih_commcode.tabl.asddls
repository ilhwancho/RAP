@EndUserText.label : 'Common code (mapping)'
@AbapCatalog.enhancement.category : #NOT_EXTENSIBLE
@AbapCatalog.tableCategory : #TRANSPARENT
@AbapCatalog.deliveryClass : #C
@AbapCatalog.dataMaintenance : #RESTRICTED
define table zat_cih_commcode {

  key client     : abap.clnt not null;
  key code_group : abap.char(20) not null;
  key code1      : abap.char(40) not null;
  key code2      : abap.char(20) not null;
  key valid_to   : abap.dats not null;
  valid_from     : abap.dats;
  value1         : abap.char(40);
  value2         : abap.char(40);
  description    : abap.char(60);

}
