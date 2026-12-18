@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM check - SAP items (T03)'
@Metadata.allowExtensions: true
@Metadata.ignorePropagatedAnnotations: true
define view entity ZC_CIH_GSBOMCHKSAP
  as select from ZI_CIH_GSBOMSITM
  association [1..1] to ZC_CIH_GSBOMCHK as _Header on $projection.IfId = _Header.IfId
{
  key BomCategory,
  key BomNo,
  key BomAlt,
  key ItemNode,
  key ItemChangeCount,
      IfId,
      @EndUserText.label: 'BOM Item No.'
      ItemNo,
      @EndUserText.label: 'SAP Component'
      Component,
      @EndUserText.label: 'SAP Qty'
      @Semantics.quantity.unitOfMeasure: 'SapUnit'
      SapQty,
      SapUnit,
      @EndUserText.label: 'GSCM Matches'
      GscmMatchCnt,
      @EndUserText.label: 'Item Status'
      ItemStatus,
      ItemCrit,
      _Header
}
