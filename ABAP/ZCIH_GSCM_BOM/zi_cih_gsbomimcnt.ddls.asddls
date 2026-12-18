@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM item count per derived comp'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T03 경로 _GscmItems (T03 → T02: IF_ID, COMP_PRODUCT) 를 집계로
define view entity ZI_CIH_GSBOMIMCNT
  as select from ZI_CIH_GSBOMIDRV
{
  key IfId,
  key CompProduct,
      count( * ) as GscmMatchCnt
}
where
  CompProduct <> ''
group by
  IfId,
  CompProduct
