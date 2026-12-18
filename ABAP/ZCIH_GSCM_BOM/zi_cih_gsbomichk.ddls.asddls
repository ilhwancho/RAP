@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM item - check result (T02)'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T02 최종: SAP_ITEM_CNT, SAP_QTY, QTY_DIFF, ITEM_STATUS (5-2 CM11~CM16 순서), ITEM_CRIT
define view entity ZI_CIH_GSBOMICHK
  as select from    ZI_CIH_GSBOMIDRV  as g
    left outer join ZI_CIH_GSBOMISAPA as a on  a.IfId    = g.IfId
                                           and a.ItemSeq = g.ItemSeq
{
  key g.IfId,
  key g.ItemSeq,
      g.CompProductId,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      g.GscmQty,
      g.GscmUnit,
      g.CompCntOld,
      g.CompOld,
      g.CompCntCode,
      g.CompCode,
      g.CompStatus,
      g.CompProduct,
      g.SapBomNo,
      g.Product,
      g.Plant,
      g.BomAlt,
      g.BomItemNo,
      coalesce( a.SapItemCnt, 0 )                                           as SapItemCnt,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      cast( coalesce( get_numeric_value( a.SapQty ), 0 ) as abap.quan(13,3) ) as SapQty,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      cast( coalesce( get_numeric_value( a.SapQty ), 0 ) - get_numeric_value( g.GscmQty ) as abap.quan(13,3) ) as QtyDiff,
      cast( case
        when g.CompStatus = 'NOT_FOUND'                     then 'COMP_NOT_FOUND'
        when g.CompStatus = 'AMBIGUOUS'                     then 'COMP_AMBIGUOUS'
        when g.SapBomNo   = ''                              then 'NO_SAP_BOM'
        when coalesce( a.SapItemCnt, 0 ) < 1                then 'SAP_ITEM_MISSING'
        when a.SapItemCnt > 1                               then 'SAP_ITEM_DUPLICATE'
        when abs( coalesce( get_numeric_value( a.SapQty ), 0 ) - get_numeric_value( g.GscmQty ) ) > 0.001
                                                            then 'QTY_DIFF'
        else 'OK'
      end as abap.char(20) )                                                as ItemStatus,
      case
        when g.CompStatus = 'OK' and g.SapBomNo <> '' and a.SapItemCnt = 1
         and abs( coalesce( get_numeric_value( a.SapQty ), 0 ) - get_numeric_value( g.GscmQty ) ) <= 0.001 then 3
        when g.CompStatus = 'OK' and g.SapBomNo <> '' and a.SapItemCnt > 1 then 2
        else 1
      end                                                                   as ItemCrit
}
