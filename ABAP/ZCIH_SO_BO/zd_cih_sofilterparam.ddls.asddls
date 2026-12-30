@EndUserText.label: 'SO Mass Action by Filter - Param'
define abstract entity ZD_CIH_SOFilterParam
{
  // FE 테이블 바인딩 필터를 range 로 바꾼 JSON: {"ranges":[{"field","sign","option","low","high"}]}
  FilterJson    : abap.string(0);
  // 화면(OData)에서 같은 조건으로 센 활성 인스턴스 건수. 백엔드 SELECT 건수와 다르면 에러
  ExpectedCount : abap.int4;
}
