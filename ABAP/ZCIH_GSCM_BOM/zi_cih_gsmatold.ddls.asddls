@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM ID -> product by ProductOldID'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01/T02 경로 _ProdByOld/_CompByOld (1:N) + AGGREGATE COUNT/MIN 을 GSCM ID 단위로 미리 집계
define view entity ZI_CIH_GSMATOLD
  as select from I_Product
{
  key ProductOldID         as GscmId,
      count( * )           as CntOld,
      min( Product )       as ProductOld
}
where
  ProductOldID <> ''
group by
  ProductOldID
