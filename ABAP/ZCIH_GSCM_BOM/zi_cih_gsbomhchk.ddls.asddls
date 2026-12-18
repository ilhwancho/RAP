@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM header - check result (T01)'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01 최종: ERR_ITEM_CNT, COMP_ERR_CNT, SAP_ONLY_CNT, CHECK_STATUS (5-2 CM01~CM07 순서), CHECK_CRIT
define view entity ZI_CIH_GSBOMHCHK
  as select from    ZI_CIH_GSBOMHSAP  as h
    left outer join ZI_CIH_GSBOMHCNT  as c on c.IfId = h.IfId
    left outer join ZI_CIH_GSBOMHSCNT as s on s.IfId = h.IfId
{
  key h.IfId,
      h.BomType,
      h.PlanProductId,
      h.FacId,
      h.IfDate,
      h.ValidFrom,
      @Semantics.quantity.unitOfMeasure: 'BaseUnit'
      h.BaseQty,
      h.BaseUnit,
      h.ProcStatus,
      h.ProcSapBom,
      h.ProcMsg,
      h.ProcDate,
      h.ProdCntOld,
      h.ProdOld,
      h.ProdCntCode,
      h.ProdCode,
      h.ProdStatus,
      h.Product,
      h.Plant,
      h.BomUsage,
      h.BomAlt,
      h.CreateFrom,
      h.SapBomNo,
      coalesce( c.ErrItemCnt, 0 )  as ErrItemCnt,
      coalesce( c.CompErrCnt, 0 )  as CompErrCnt,
      coalesce( s.SapOnlyCnt, 0 )  as SapOnlyCnt,
      cast( case
        when h.ProdStatus = 'NOT_FOUND'       then 'PRODUCT_NOT_FOUND'
        when h.ProdStatus = 'AMBIGUOUS'       then 'PRODUCT_AMBIGUOUS'
        when h.Plant      = ''                then 'PLANT_NOT_MAPPED'
        when h.BomUsage   = ''                then 'USAGE_NOT_MAPPED'
        when h.SapBomNo   = ''                then 'SAP_BOM_MISSING'
        when coalesce( c.ErrItemCnt, 0 ) <> 0 then 'ITEM_MISMATCH'
        when coalesce( s.SapOnlyCnt, 0 ) <> 0 then 'SAP_EXTRA_ITEM'
        else 'OK'
      end as abap.char(20) )       as CheckStatus,
      case
        when h.ProdStatus = 'OK' and h.Plant <> '' and h.BomUsage <> '' and h.SapBomNo <> ''
         and coalesce( c.ErrItemCnt, 0 ) = 0 and coalesce( s.SapOnlyCnt, 0 ) = 0 then 3
        when h.ProdStatus = 'OK' and h.Plant <> '' and h.BomUsage <> '' and h.SapBomNo <> ''
         and coalesce( c.ErrItemCnt, 0 ) = 0                                    then 2
        else 1
      end                          as CheckCrit
}
