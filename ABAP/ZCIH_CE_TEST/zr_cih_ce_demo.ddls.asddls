@EndUserText.label: 'Custom entity create test'
@ObjectModel.query.implementedBy: 'ABAP:ZCL_CIH_CE_DEMO_QUERY'
define root custom entity ZR_CIH_CE_DEMO
{
  key Id     : abap.char(10);
      Text   : abap.char(40);
      // 응답을 누가 만들었는지 표시: 'BDEF_READ' | 'QUERY'
      Source : abap.char(10);
}
