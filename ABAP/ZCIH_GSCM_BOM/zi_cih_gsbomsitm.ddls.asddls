@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'SAP BOM item -> GSCM reverse (T03)'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T03: SAP BOM 아이템 (비교 기준일 = 헤더 CreateFrom 에 유효·삭제 제외) 중 최신 GSCM 헤더와 연결된 것, GSCM 일치 수, ITEM_STATUS (CM21)
define view entity ZI_CIH_GSBOMSITM
  as select from    I_BillOfMaterialItemDEX_3 as s
    inner join      ZI_CIH_GSBOMHSAP          as h on  h.SapBomNo = s.BillOfMaterial
                                                   and h.BomAlt   = s.BillOfMaterialVariant
    left outer join ZI_CIH_GSBOMIMCNT         as m on  m.IfId        = h.IfId
                                                   and m.CompProduct = s.BillOfMaterialComponent
{
  key s.BillOfMaterialCategory                     as BomCategory,
  key s.BillOfMaterial                             as BomNo,
  key s.BillOfMaterialVariant                      as BomAlt,
  key s.BillOfMaterialItemNodeNumber               as ItemNode,
  key s.BOMInstceInternalChangeNumber              as ItemChangeCount,
      h.IfId,
      h.Product                                    as Material,
      h.Plant,
      s.BillOfMaterialItemNumber                   as ItemNo,
      s.BillOfMaterialComponent                    as Component,
      @Semantics.quantity.unitOfMeasure: 'SapUnit'
      s.BillOfMaterialItemQuantity                 as SapQty,
      s.BillOfMaterialItemUnit                     as SapUnit,
      coalesce( m.GscmMatchCnt, 0 )                as GscmMatchCnt,
      cast( case when coalesce( m.GscmMatchCnt, 0 ) >= 1 then 'MATCHED' else 'SAP_ONLY' end
            as abap.char(20) )                     as ItemStatus,
      case when coalesce( m.GscmMatchCnt, 0 ) >= 1 then 3 else 2 end as ItemCrit
}
where
      s.BillOfMaterialCategory =  'M'
  and s.IsDeleted              =  ''
  and s.ValidityStartDate      <= h.CreateFrom
  and s.ValidityEndDate        >= h.CreateFrom
