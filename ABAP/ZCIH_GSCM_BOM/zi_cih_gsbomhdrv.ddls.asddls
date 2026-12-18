@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM header - derivation (layer 1)'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01 (행: GH, LATEST_FLAG = 'X') 의 도출 컬럼 1층:
//   PROD_* (R01 자재 매핑), PRODUCT, PLANT (R02), BOM_USAGE/BOM_ALT (R03), CREATE_FROM (Q9)
define view entity ZI_CIH_GSBOMHDRV
  as select from    zat_cih_gsbomh   as h
    left outer join ZI_CIH_GSMATOLD  as o  on o.GscmId = h.plan_product_id
    left outer join ZI_CIH_GSMATCODE as c  on c.GscmId = h.plan_product_id
    left outer join zat_cih_commcode as pm on  pm.code_group = 'FAC_PLANT'
                                           and pm.code1      = h.facid
                                           and pm.code2      = h.bom_type
                                           and pm.valid_from <= $session.system_date
                                           and pm.valid_to   >= $session.system_date
    left outer join zat_cih_commcode as um on  um.code_group = 'BOM_TYPE_USAGE'
                                           and um.code1      = h.bom_type
                                           and um.code2      = ''
                                           and um.valid_from <= $session.system_date
                                           and um.valid_to   >= $session.system_date
{
  key h.if_id                                              as IfId,
      h.bom_type                                           as BomType,
      h.plan_product_id                                    as PlanProductId,
      h.facid                                              as FacId,
      h.if_date                                            as IfDate,
      h.valid_from                                         as ValidFrom,
      @Semantics.quantity.unitOfMeasure: 'BaseUnit'
      h.base_qty                                           as BaseQty,
      h.base_unit                                          as BaseUnit,
      h.proc_status                                        as ProcStatus,
      h.sap_bom                                            as ProcSapBom,
      h.proc_msg                                           as ProcMsg,
      h.proc_date                                          as ProcDate,

      coalesce( o.CntOld, 0 )                              as ProdCntOld,
      cast( coalesce( o.ProductOld, '' ) as matnr )        as ProdOld,
      coalesce( c.CntCode, 0 )                             as ProdCntCode,
      cast( coalesce( c.ProductCode, '' ) as matnr )       as ProdCode,

      // PROD_STATUS (5-1 분기 1~5)
      cast( case
        when coalesce( o.CntOld, 0 ) = 0 and coalesce( c.CntCode, 0 ) = 0 then 'NOT_FOUND'
        when o.CntOld > 1                                                  then 'AMBIGUOUS'
        when c.CntCode > 1                                                 then 'AMBIGUOUS'
        when o.CntOld = 1 and c.CntCode = 1 and o.ProductOld <> c.ProductCode then 'AMBIGUOUS'
        else 'OK'
      end as abap.char(10) )                               as ProdStatus,

      // PRODUCT (5-1: 상태 OK 이고 구자재번호 1건 → 구자재번호, 상태 OK → 공통코드, 그 외 '')
      cast( case
        when coalesce( o.CntOld, 0 ) = 1 and ( coalesce( c.CntCode, 0 ) = 0 or o.ProductOld = c.ProductCode ) then o.ProductOld
        when coalesce( o.CntOld, 0 ) = 0 and c.CntCode = 1                                                  then c.ProductCode
        else ''
      end as matnr )                                       as Product,

      cast( coalesce( pm.value1, '' ) as werks_d )         as Plant,
      cast( coalesce( um.value1, '' ) as abap.char(1) )    as BomUsage,
      cast( coalesce( um.value2, '' ) as abap.char(2) )    as BomAlt,

      // CREATE_FROM (Q9 소급 금지)
      case when h.valid_from < $session.system_date then $session.system_date
           else h.valid_from end                           as CreateFrom
}
where
  h.latest_flag = 'X'
