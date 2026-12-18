@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM item - matching SAP item rows'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T02 경로 _SapItems (1:N): SAP_QTY 는 GSCM 단위로 변환 후 합계 (CONVERT_BEFORE_AGG) → 행 단위 변환
// I_BillOfMaterialItemTP_2 는 transactional projection 이라 CDS 데이터 소스로 못 씀 → C1 릴리스 I_BillOfMaterialItemDEX_3
// (BOM 번호는 MAST 에서 자재·플랜트·용도로 정해지므로 아이템은 BOM 번호 + 대체 BOM 으로 충분)
define view entity ZI_CIH_GSBOMISAPR
  as select from ZI_CIH_GSBOMIDRV          as g
    inner join   I_BillOfMaterialItemDEX_3 as s on  s.BillOfMaterial          = g.SapBomNo
                                                and s.BillOfMaterialVariant   = g.BomAlt
                                                and s.BillOfMaterialComponent = g.CompProduct
                                                and s.BillOfMaterialCategory  = 'M'
                                                and s.IsDeleted               = ''
                                                and s.ValidityStartDate       <= g.CheckDate
                                                and s.ValidityEndDate         >= g.CheckDate
{
  key g.IfId,
  key g.ItemSeq,
  key s.BillOfMaterialItemNodeNumber,
  key s.BOMInstceInternalChangeNumber,
      g.GscmUnit,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      unit_conversion( quantity    => s.BillOfMaterialItemQuantity,
                       source_unit => s.BillOfMaterialItemUnit,
                       target_unit => g.GscmUnit,
                       error_handling => 'SET_TO_NULL' ) as ConvQty
}
