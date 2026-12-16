@EndUserText.label: 'Sales Order - Selection parameter'
define root abstract entity ZD_CIH_SOSelParam
{
  key Dummy         : abap.raw(16);
      // 프론트가 화면과 같은 조건으로 센 활성 인스턴스 건수. 백엔드 조회 건수와 다르면 처리하지 않음
      ExpectedCount : abap.int4;
      // FIELD/SIGN/OPT/LOW/HIGH 행
      _Selection    : composition [0..*] of ZD_CIH_SOSelRow;
}
