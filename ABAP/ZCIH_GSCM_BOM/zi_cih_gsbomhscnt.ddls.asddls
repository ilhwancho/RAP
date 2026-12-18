@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM header - SAP only count'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 T01.SAP_ONLY_CNT (_SapOnly)
define view entity ZI_CIH_GSBOMHSCNT
  as select from ZI_CIH_GSBOMSITM
{
  key IfId,
      sum( case when ItemStatus = 'SAP_ONLY' then 1 else 0 end ) as SapOnlyCnt
}
group by
  IfId
