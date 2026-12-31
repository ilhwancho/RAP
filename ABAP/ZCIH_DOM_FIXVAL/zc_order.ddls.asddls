@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Order (domain fixed value VH test)'
@UI.headerInfo: { typeName: 'Order', typeNamePlural: 'Orders' }
define view entity ZC_ORDER
  as select from zat_cih_order
{
      @UI.lineItem: [{ position: 10 }]
      @UI.selectionField: [{ position: 10 }]
      @EndUserText.label: 'Order'
  key order_id   as OrderID,

      @UI.lineItem: [{ position: 20 }]
      @UI.selectionField: [{ position: 20 }]
      @Consumption.valueHelpDefinition: [{
        entity: {
          name: 'ZI_DOMAIN_FIX_VAL',
          element: 'Low'
        },
        additionalBinding: [{
          element: 'DataElement',
          localConstant: 'ZDE_STATUS',
          usage: #FILTER
        }],
        distinctValues: true
      }]
      status     as Status,

      @UI.lineItem: [{ position: 30 }]
      @UI.selectionField: [{ position: 30 }]
      @Consumption.valueHelpDefinition: [{
        entity: {
          name: 'ZI_DOMAIN_FIX_VAL',
          element: 'Low'
        },
        additionalBinding: [{
          element: 'DataElement',
          localConstant: 'ZDE_ORDER_TYPE',
          usage: #FILTER
        }],
        distinctValues: true
      }]
      order_type as OrderType
}
