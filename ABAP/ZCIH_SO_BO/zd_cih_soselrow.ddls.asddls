@EndUserText.label: 'Sales Order - Selection row'
define abstract entity ZD_CIH_SOSelRow
{
  key Dummy  : abap.raw(16);
  key ToRoot : abap.raw(16);
      Field  : abap.char(30);
      Sign   : abap.char(1);
      Opt    : abap.char(2);
      Low    : abap.char(255);
      High   : abap.char(255);

      _Param : association to parent ZD_CIH_SOSelParam on _Param.Dummy = $projection.ToRoot;
}
