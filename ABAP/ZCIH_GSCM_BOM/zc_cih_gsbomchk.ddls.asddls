@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM check (List Report)'
@Metadata.allowExtensions: true
@Metadata.ignorePropagatedAnnotations: true
@ObjectModel.semanticKey: [ 'IfId' ]
// 설계서 T01 (LR_MAIN) — 조회 전용. 로직은 ZI_CIH_GSBOMHCHK, 화면 주석은 ZC_CIH_GSBOMCHK (DDLX)
define view entity ZC_CIH_GSBOMCHK
  as select from ZI_CIH_GSBOMHCHK
  association [0..*] to ZC_CIH_GSBOMCHKITEM as _Item    on _Item.IfId = $projection.IfId
  association [0..*] to ZC_CIH_GSBOMCHKSAP  as _SapItem on _SapItem.IfId = $projection.IfId
{
      @EndUserText.label: 'IF ID'
  key IfId,
      @EndUserText.label: 'BOM Type'
      BomType,
      @EndUserText.label: 'GSCM Product'
      PlanProductId,
      @EndUserText.label: 'GSCM Factory'
      FacId,
      @EndUserText.label: 'Received On'
      IfDate,
      @EndUserText.label: 'GSCM Valid From'
      ValidFrom,
      @EndUserText.label: 'Base Qty'
      @Semantics.quantity.unitOfMeasure: 'BaseUnit'
      BaseQty,
      BaseUnit,
      @EndUserText.label: 'Proc. Status'
      ProcStatus,
      @EndUserText.label: 'Proc. Message'
      ProcMsg,
      @EndUserText.label: 'Proc. Date'
      ProcDate,
      @EndUserText.label: 'Old ID Matches'
      ProdCntOld,
      @EndUserText.label: 'Product by Old ID'
      ProdOld,
      @EndUserText.label: 'Common Code Matches'
      ProdCntCode,
      @EndUserText.label: 'Product by Common Code'
      ProdCode,
      @EndUserText.label: 'Product Mapping'
      ProdStatus,
      @EndUserText.label: 'SAP Product'
      Product,
      @EndUserText.label: 'SAP Plant'
      Plant,
      @EndUserText.label: 'BOM Usage'
      BomUsage,
      @EndUserText.label: 'Alt. BOM'
      BomAlt,
      @EndUserText.label: 'Check / Create Date'
      CreateFrom,
      @EndUserText.label: 'SAP BOM'
      @Consumption.semanticObject: 'MaterialBOM'
      SapBomNo,
      @EndUserText.label: 'Mismatched Items'
      ErrItemCnt,
      @EndUserText.label: 'Component Mapping Errors'
      CompErrCnt,
      @EndUserText.label: 'SAP-only Items'
      SapOnlyCnt,
      @EndUserText.label: 'Check Status'
      CheckStatus,
      CheckCrit,
      _Item,
      _SapItem
}
