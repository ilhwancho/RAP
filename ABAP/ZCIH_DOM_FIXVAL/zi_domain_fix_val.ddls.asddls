@EndUserText.label: 'Common Domain Fixed Value Help'
@ObjectModel.resultSet.sizeCategory: #XS
@ObjectModel.query.implementedBy: 'ABAP:ZCL_DOMAIN_FIX_VAL'

define custom entity ZI_DOMAIN_FIX_VAL
{
      @UI.hidden: true
  key DataElement : abap.char(30);

      @UI.hidden: true
  key ValuePosition : abap.numc(4);

      @EndUserText.label: 'Code'
      @ObjectModel.text.element: ['Description']
      Low         : abap.char(10);

      @UI.hidden: true
      High        : abap.char(10);

      @EndUserText.label: 'Description'
      @Semantics.text: true
      Description : abap.char(60);
}
