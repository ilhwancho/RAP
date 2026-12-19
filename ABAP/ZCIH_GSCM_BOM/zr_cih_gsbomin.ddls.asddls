@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'GSCM BOM inbound header'
// ADR-01 조건 C1: GSCM → 수신 테이블 인바운드 (Web API ZAPI_CIH_GSBOMIN_O4). 설계서 example_gscm_inbound
define root view entity ZR_CIH_GSBOMIN
  as select from zat_cih_gsbomh
  composition [0..*] of ZR_CIH_GSBOMINITEM as _Item
{
  key if_id           as InterfaceID,
      bom_type        as BOMType,
      plan_product_id as PlanProductID,
      facid           as FactoryID,
      valid_from      as ValidFrom,
      @Semantics.quantity.unitOfMeasure: 'BaseUnit'
      base_qty        as BaseQuantity,
      base_unit       as BaseUnit,
      if_date         as InterfaceDate,
      latest_flag     as IsLatest,
      proc_status     as ProcessStatus,
      sap_bom         as BillOfMaterial,
      proc_msg        as ProcessMessage,
      _Item
}
