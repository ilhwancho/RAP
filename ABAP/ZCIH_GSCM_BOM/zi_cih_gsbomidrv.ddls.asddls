@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM item - derivation'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T02: COMP_* (R01 부품 매핑), _Hdr LOOKUP (SAP_BOM_NO, PRODUCT, PLANT, BOM_ALT), BOM_ITEM_NO
define view entity ZI_CIH_GSBOMIDRV
  as select from    zat_cih_gsbomi   as i
    left outer join ZI_CIH_GSBOMHSAP as h on h.IfId = i.if_id
    left outer join ZI_CIH_GSMATOLD  as o on o.GscmId = i.comp_product_id
    left outer join ZI_CIH_GSMATCODE as c on c.GscmId = i.comp_product_id
{
  key i.if_id                                                   as IfId,
  key i.item_seq                                                as ItemSeq,
      i.comp_product_id                                         as CompProductId,
      @Semantics.quantity.unitOfMeasure: 'GscmUnit'
      i.comp_qty                                                as GscmQty,
      i.comp_unit                                               as GscmUnit,
      coalesce( o.CntOld, 0 )                                   as CompCntOld,
      cast( coalesce( o.ProductOld, '' ) as matnr )             as CompOld,
      coalesce( c.CntCode, 0 )                                  as CompCntCode,
      cast( coalesce( c.ProductCode, '' ) as matnr )            as CompCode,
      cast( case
        when coalesce( o.CntOld, 0 ) = 0 and coalesce( c.CntCode, 0 ) = 0 then 'NOT_FOUND'
        when o.CntOld > 1                                                  then 'AMBIGUOUS'
        when c.CntCode > 1                                                 then 'AMBIGUOUS'
        when o.CntOld = 1 and c.CntCode = 1 and o.ProductOld <> c.ProductCode then 'AMBIGUOUS'
        else 'OK'
      end as abap.char(10) )                                    as CompStatus,
      cast( case
        when coalesce( o.CntOld, 0 ) = 1 and ( coalesce( c.CntCode, 0 ) = 0 or o.ProductOld = c.ProductCode ) then o.ProductOld
        when coalesce( o.CntOld, 0 ) = 0 and c.CntCode = 1                                                  then c.ProductCode
        else ''
      end as matnr )                                            as CompProduct,
      cast( coalesce( h.SapBomNo, '' ) as abap.char(8) )        as SapBomNo,
      cast( coalesce( h.Product, '' ) as matnr )                as Product,
      cast( coalesce( h.Plant, '' ) as werks_d )                as Plant,
      cast( coalesce( h.BomAlt, '' ) as abap.char(2) )          as BomAlt,
      // 비교 기준일 = 생성 유효시작일 (max(VALID_FROM, 오늘)). 미래 유효 BOM 을 오늘 기준으로 보면 아이템이 안 보임 (ISS08)
      h.CreateFrom                                              as CheckDate,
      // ITEM_SEQ * 10: '0001' → '0010' (INT → NUMC CAST 불가라 문자 연결. 순번 999 까지)
      cast( concat( substring( i.item_seq, 2, 3 ), '0' ) as abap.numc(4) ) as BomItemNo
}
