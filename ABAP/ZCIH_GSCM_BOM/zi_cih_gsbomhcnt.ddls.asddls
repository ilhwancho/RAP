@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM header - item counts'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01.ERR_ITEM_CNT (_ErrItems), T01.COMP_ERR_CNT (_CompErrItems)
define view entity ZI_CIH_GSBOMHCNT
  as select from ZI_CIH_GSBOMICHK
{
  key IfId,
      sum( case when ItemStatus <> 'OK' then 1 else 0 end ) as ErrItemCnt,
      sum( case when CompStatus <> 'OK' then 1 else 0 end ) as CompErrCnt
}
group by
  IfId
