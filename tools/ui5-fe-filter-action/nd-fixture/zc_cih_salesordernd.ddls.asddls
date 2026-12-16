@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Sales Order non-draft projection (test)'
@Metadata.ignorePropagatedAnnotations: true
@UI.headerInfo: { typeName: 'Sales Order', typeNamePlural: 'Sales Orders' }
define root view entity ZC_CIH_SalesOrderND
  provider contract transactional_query
  as projection on ZR_CIH_SalesOrder
{
      @UI.hidden: true
  key SalesOrderUUID,
      @UI.lineItem: [{ position: 10 }]
      @UI.selectionField: [{ position: 10 }]
      SalesOrderID,
      @UI.lineItem: [{ position: 20 }]
      @UI.selectionField: [{ position: 20 }]
      CustomerID,
      @UI.lineItem: [{ position: 30 }]
      @UI.selectionField: [{ position: 30 }]
      Description,
      @UI.lineItem: [{ position: 40 }]
      @UI.selectionField: [{ position: 40 }]
      OrderDate,
      @UI.lineItem: [{ position: 50 }]
      @UI.selectionField: [{ position: 50 }]
      OverallStatus,
      @UI.lineItem: [{ position: 60 }]
      @UI.selectionField: [{ position: 60 }]
      @Semantics.amount.currencyCode: 'CurrencyCode'
      TotalAmount,
      @UI.selectionField: [{ position: 70 }]
      CurrencyCode
}
