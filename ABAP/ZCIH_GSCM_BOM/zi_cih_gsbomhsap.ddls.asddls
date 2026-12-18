@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM header - SAP BOM (layer 2)'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01 경로 _SapBom (출발 = T01 도출 컬럼 → 2층): PRODUCT·PLANT·BOM_USAGE·BOM_ALT 로 I_MaterialBOMLink
define view entity ZI_CIH_GSBOMHSAP
  as select from    ZI_CIH_GSBOMHDRV  as d
    left outer join I_MaterialBOMLink as l on  l.Material                   = d.Product
                                           and l.Plant                      = d.Plant
                                           and l.BillOfMaterialVariantUsage = d.BomUsage
                                           and l.BillOfMaterialVariant      = d.BomAlt
{
  key d.IfId,
      d.BomType,
      d.PlanProductId,
      d.FacId,
      d.IfDate,
      d.ValidFrom,
      @Semantics.quantity.unitOfMeasure: 'BaseUnit'
      d.BaseQty,
      d.BaseUnit,
      d.ProcStatus,
      d.ProcSapBom,
      d.ProcMsg,
      d.ProcDate,
      d.ProdCntOld,
      d.ProdOld,
      d.ProdCntCode,
      d.ProdCode,
      d.ProdStatus,
      d.Product,
      d.Plant,
      d.BomUsage,
      d.BomAlt,
      d.CreateFrom,
      cast( coalesce( l.BillOfMaterial, '' ) as abap.char(8) ) as SapBomNo
}
