@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM item - SAP item aggregate'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T02.SAP_ITEM_CNT (COUNT), T02.SAP_QTY (SUM, GSCM 단위)
define view entity ZI_CIH_GSBOMISAPA
  as select from ZI_CIH_GSBOMISAPR
{
  key IfId,
  key ItemSeq,
      GscmUnit,
      count( * )      as SapItemCnt,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      sum( ConvQty )  as SapQty
}
group by
  IfId,
  ItemSeq,
  GscmUnit
