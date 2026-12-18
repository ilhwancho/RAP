@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM ID -> product by MAT_MAP'
@Metadata.ignorePropagatedAnnotations: true
// 설계서 경로 _ProdByCode/_CompByCode (1:N, CODE_GROUP 'MAT_MAP', 기준일 유효) + COUNT/MIN
define view entity ZI_CIH_GSMATCODE
  as select from zat_cih_commcode
{
  key code1                as GscmId,
      count( * )           as CntCode,
      min( value1 )        as ProductCode
}
where
      code_group =  'MAT_MAP'
  and valid_from <= $session.system_date
  and valid_to   >= $session.system_date
group by
  code1
