@EndUserText.label: 'Sales Order - Custom Entity (DB source)'
@ObjectModel.query.implementedBy: 'ABAP:ZCL_CIH_CE_SOQUERY'
@Search.searchable: true
@UI.headerInfo: { typeName: 'Sales Order', typeNamePlural: 'Sales Orders', title: { value: 'SalesOrderID' } }
define root custom entity ZCE_CIH_SalesOrderDb
{
      @UI.hidden: true
  key SalesOrderUUID : sysuuid_x16;
      @UI.lineItem: [{ position: 10 }]
      @UI.selectionField: [{ position: 10 }]
      @Search.defaultSearchElement: true
      SalesOrderID   : abap.char(10);
      @UI.lineItem: [{ position: 20 }]
      @UI.selectionField: [{ position: 20 }]
      @Search.defaultSearchElement: true
      CustomerID     : abap.char(10);
      @UI.lineItem: [{ position: 30 }]
      @Search.defaultSearchElement: true
      Description    : abap.char(80);
      @UI.lineItem: [{ position: 40 }]
      @UI.selectionField: [{ position: 30 }]
      OrderDate      : abap.dats;
      @UI.lineItem: [{ position: 50 }]
      DeliveryDate   : abap.dats;
      @UI.lineItem: [{ position: 60 }]
      @UI.selectionField: [{ position: 40 }]
      OverallStatus  : abap.char(1);
      @UI.lineItem: [{ position: 70 }]
      @Semantics.amount.currencyCode: 'CurrencyCode'
      @Aggregation.default: #SUM
      TotalAmount    : abap.curr(15,2);
      CurrencyCode   : abap.cuky;
      LastChangedAt  : abp_lastchange_tstmpl;
}
