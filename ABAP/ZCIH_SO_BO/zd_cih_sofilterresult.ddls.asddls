@EndUserText.label: 'SO Mass Action by Filter - Result'
define abstract entity ZD_CIH_SOFilterResult
{
  MatchedCount  : abap.int4;
  // 확인용: 대상 판매오더 번호 일부 (최대 20건)
  SalesOrderIDs : abap.char(255);
}
