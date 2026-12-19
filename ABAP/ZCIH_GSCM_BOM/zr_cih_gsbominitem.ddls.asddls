@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM inbound item'
define view entity ZR_CIH_GSBOMINITEM
  as select from zat_cih_gsbomi
  association to parent ZR_CIH_GSBOMIN as _Header on $projection.InterfaceID = _Header.InterfaceID
{
  key if_id           as InterfaceID,
  key item_seq        as ItemSequence,
      comp_product_id as ComponentPlanProductID,
      @Semantics.quantity.unitOfMeasure: 'GSCMUnit'
      comp_qty        as GSCMQuantity,
      comp_unit       as GSCMUnit,
      _Header
}
