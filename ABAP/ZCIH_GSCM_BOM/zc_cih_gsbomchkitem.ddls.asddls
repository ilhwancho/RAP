@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM check - GSCM items (T02)'
@Metadata.allowExtensions: true
@Metadata.ignorePropagatedAnnotations: true
define view entity ZC_CIH_GSBOMCHKITEM
  as select from ZI_CIH_GSBOMICHK
  association [1..1] to ZC_CIH_GSBOMCHK as _Header on $projection.IfId = _Header.IfId
{
  key IfId,
      @EndUserText.label: 'Seq'
  key ItemSeq,
      @EndUserText.label: 'GSCM Component'
      CompProductId,
      @EndUserText.label: 'GSCM Qty'
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      GscmQty,
      GscmUnit,
      @EndUserText.label: 'Old ID Matches'
      CompCntOld,
      @EndUserText.label: 'Comp. by Old ID'
      CompOld,
      @EndUserText.label: 'Common Code Matches'
      CompCntCode,
      @EndUserText.label: 'Comp. by Common Code'
      CompCode,
      @EndUserText.label: 'Comp. Mapping'
      CompStatus,
      @EndUserText.label: 'SAP Component'
      CompProduct,
      @EndUserText.label: 'SAP BOM'
      SapBomNo,
      @EndUserText.label: 'BOM Item No.'
      BomItemNo,
      @EndUserText.label: 'SAP Item Count'
      SapItemCnt,
      @EndUserText.label: 'SAP Qty'
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      SapQty,
      @EndUserText.label: 'Qty Difference'
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      QtyDiff,
      @EndUserText.label: 'Item Status'
      ItemStatus,
      ItemCrit,
      _Header
}
