"""작성 예시 2: GSCM → SAP 반도체 BOM(PKG / MODULE / WLP) 생성 + 생성 결과 체크 (신규 개발).

요구사항: docs/projects/gscm-bom/01_요구사항.md (가상 시나리오, 인터뷰·결정 모두 가정)
  - 자재: GSCM ID = I_Product.ProductOldID  ∪  공통코드 MAT_MAP  → 서로 다른 자재 0 / 1 / 2+ 로 판정
  - 플랜트: 공통코드 FAC_PLANT (FACID + BOM 유형)
  - BOM 용도·대체: 공통코드 BOM_TYPE_USAGE (BOM 유형)
  - 생성: Application Job 클래스가 T01/T02 도출값으로 I_BillOfMaterialTP_2 에 EML CREATE (수신 건 단위 커밋)
  - 체크: T01(헤더) / T02(GSCM 아이템 → SAP) / T03(SAP 아이템 → GSCM, 역방향)
Z5U 구현: ABAP/ZCIH_GSCM_BOM/
"""


def C(table, seq, column, label, dtype, length, deriv, **kw):
    d = dict(table_id=table, seq=seq, column=column, label=label, data_type=dtype, length=length,
             derivation=deriv, key_flag=kw.pop("key", "N"), ref_column=kw.pop("ref", "-"),
             placement=kw.pop("placement", "HIDDEN"))
    d.update(kw)
    return d


def PATH(pid, frm, target, card, mm="-", reason="-", desc=None):
    d = {"path_id": pid, "from": frm, "target_alias": target, "cardinality": card, "multi_match": mm,
         "pick_order": "-", "unique_reason": reason, "asis_method": "NEW", "fae_empty": "-", "tobe_impl": "CDS_ASSOCIATION"}
    if desc:
        d["desc"] = desc
    return d


def PC(path, seq, target, st, sv, op="EQ", desc=None):
    d = dict(path_id=path, seq=seq, target_field=target, operator=op, source_type=st, source_value=sv)
    if desc:
        d["desc"] = desc
    return d


def BR(table, column, branch, seq, cond, op, vt, v1, result=None, desc=None):
    d = dict(table_id=table, column=column, branch=branch, cond_seq=seq, cond_column=cond, operator=op,
             value_type=vt, value1=v1, value2="-")
    if result is not None:
        d["result"] = result
    if desc:
        d["desc"] = desc
    return d


def ELSE(table, column, branch, result):
    return dict(table_id=table, column=column, branch=branch, cond_seq=1, cond_column="ELSE", operator="-",
                value_type="-", value1="-", value2="-", result=result)


def CM(cid, table, status, seq, left, check, rt, rv, code, sev="ERROR", tol="-", origin="R08 / R09", desc=None):
    d = dict(cmp_id=cid, table_id=table, status_column=status, seq=seq, left_column=left, check=check,
             right_type=rt, right_value=rv, tolerance=tol, error_code=code, severity=sev, asis_origin=origin)
    if desc:
        d["desc"] = desc
    return d


def W(wid, field, st, src, desc=None):
    d = dict(wr_id=wid, target_field=field, source_type=st, source=src)
    if desc:
        d["desc"] = desc
    return d


def mat_map(table, prefix, gscm_field, label):
    """GSCM ID → SAP 자재 (ProductOldID ∪ 공통코드 MAT_MAP). T01 헤더, T02 부품 공통 패턴."""
    old, code = f"_{prefix}ByOld", f"_{prefix}ByCode"
    p = prefix.upper()
    paths = [
        PATH(old, gscm_field.split(".")[0], "P", "1:N", desc="ProductOldID 는 키가 아님 → 후보를 세서 판정 (R01)"),
        PATH(code, gscm_field.split(".")[0], "CC", "1:N", desc="원자재 매핑 (공통코드 MAT_MAP)"),
    ]
    conds = [
        PC(old, 1, "P.ProductOldID", "FIELD", gscm_field),
        PC(code, 1, "CC.CODE_GROUP", "CONST", "'MAT_MAP'"),
        PC(code, 2, "CC.CODE1", "FIELD", gscm_field),
        PC(code, 3, "CC.VALID_FROM", "SYSTEM", "$SY.DATUM", op="LE"),
        PC(code, 4, "CC.VALID_TO", "SYSTEM", "$SY.DATUM", op="GE"),
    ]
    agg = dict(agg_uom="NOT_APPLICABLE", asis_origin="R01")
    cols = [
        (f"{p}_CNT_OLD", f"{label} 후보(구자재번호)", "INT", "10", "AGGREGATE",
         dict(source=f"{old}.*", agg_function="COUNT", agg_empty_value="0", **agg)),
        (f"{p}_OLD", f"{label}(구자재번호)", "CHAR", "40", "AGGREGATE",
         dict(source=f"{old}.Product", agg_function="MIN", agg_empty_value="''", **agg)),
        (f"{p}_CNT_CODE", f"{label} 후보(공통코드)", "INT", "10", "AGGREGATE",
         dict(source=f"{code}.*", agg_function="COUNT", agg_empty_value="0", **agg)),
        (f"{p}_CODE", f"{label}(공통코드)", "CHAR", "40", "AGGREGATE",
         dict(source=f"{code}.VALUE1", agg_function="MIN", agg_empty_value="''", **agg)),
        (f"{p}_STATUS", f"{label} 매핑 결과", "CHAR", "10", "CASE",
         dict(asis_origin="R01", null_handling="건수는 집계 0건 값 0, 자재는 0건이면 '' → NULL 없음")),
    ]
    st = f"{p}_STATUS"
    branches = [
        BR(table, st, 1, 1, f"{p}_CNT_OLD", "EQ", "CONST", "0", "'NOT_FOUND'"),
        BR(table, st, 1, 2, f"{p}_CNT_CODE", "EQ", "CONST", "0"),
        BR(table, st, 2, 1, f"{p}_CNT_OLD", "GT", "CONST", "1", "'AMBIGUOUS'"),
        BR(table, st, 3, 1, f"{p}_CNT_CODE", "GT", "CONST", "1", "'AMBIGUOUS'"),
        BR(table, st, 4, 1, f"{p}_CNT_OLD", "EQ", "CONST", "1", "'AMBIGUOUS'", desc="두 곳에서 서로 다른 자재 (Q4)"),
        BR(table, st, 4, 2, f"{p}_CNT_CODE", "EQ", "CONST", "1"),
        BR(table, st, 4, 3, f"{p}_OLD", "NE", "COLUMN", f"{p}_CODE"),
        ELSE(table, st, 5, "'OK'"),
    ]
    return paths, conds, cols, branches


H_PATHS, H_CONDS, H_COLS, H_BR = mat_map("T01", "Prod", "GH.PLAN_PRODUCT_ID", "제품")
I_PATHS, I_CONDS, I_COLS, I_BR = mat_map("T02", "Comp", "GI.COMP_PRODUCT_ID", "부품")


def emit(table, start, specs):
    out = []
    for i, (col, lab, dt, ln, deriv, kw) in enumerate(specs):
        out.append(C(table, start + i, col, lab, dt, ln, deriv, tobe_element=col.title().replace("_", ""), **kw))
    return out


OVERVIEW = {
    "program_id": "-", "tcode": "-", "program_type": "NEW", "process_type": "MIXED",
    "summary": "GSCM 이 인터페이스한 반도체 BOM(PKG / MODULE / WLP)으로 SAP 자재 BOM 을 자동 생성하고(배치), "
               "생산기술 담당자가 생성 결과가 GSCM 과 같은지 헤더·아이템·역방향(SAP 에만 있는 부품) 단위로 확인한다.",
    "tobe_bo_type": "QUERY_CDS_PLUS_JOB", "draft": "N", "object_page": "Y", "tobe_package": "ZCIH_GSCM_BOM",
    "tobe_service_def": "ZUI_CIH_GSBOMCHK", "tobe_binding": "ZUI_CIH_GSBOMCHK_O4",
    "data_volume": "수신 헤더 월 약 2,000건 (PKG 1,500 / MOD 400 / WLP 100), 아이템 헤더당 PKG 4~15 / MOD 2~20 / WLP 2~8건",
    "author": "Claude", "reviewer": "생산기술 PL · PP 컨설턴트 (05_리뷰_결정.md) · UAT 리더 (07_UAT.md) — 모두 가정", "version": "1.4",
}

SI_KEYS = ("BillOfMaterial, BillOfMaterialCategory, BillOfMaterialVariant, BillOfMaterialVersion, "
           "BillOfMaterialItemNodeNumber, HeaderChangeDocument, Material, Plant")
# 읽기용: I_BillOfMaterialItemTP_2 는 transactional projection 이라 CDS 데이터 소스 불가 (v1.2 개발 중 확인)
SD_KEYS = ("BillOfMaterialCategory, BillOfMaterial, BillOfMaterialVariant, BillOfMaterialItemNodeNumber, "
           "BOMInstceInternalChangeNumber")

DATA = {
    "2_소스객체": [
        dict(alias="GH", object_name="ZAT_CIH_GSBOMH", object_type="TABLE", usage="READ_WRITE", key_fields="IF_ID",
             cloud_status="CUSTOM_Z", tobe_object="-", tobe_status="-", desc="GSCM BOM 헤더 수신 + 처리 상태 (A1)"),
        dict(alias="GI", object_name="ZAT_CIH_GSBOMI", object_type="TABLE", usage="READ", key_fields="IF_ID, ITEM_SEQ",
             cloud_status="CUSTOM_Z", tobe_object="-", tobe_status="-", desc="GSCM BOM 아이템 수신 (A1)"),
        dict(alias="CC", object_name="ZAT_CIH_COMMCODE", object_type="TABLE", usage="READ",
             key_fields="CODE_GROUP, CODE1, CODE2, VALID_TO",
             cloud_status="CUSTOM_Z", tobe_object="-", tobe_status="-", desc="공통코드 (A2)"),
        dict(alias="P", object_name="I_Product", object_type="CDS_VIEW", usage="READ", key_fields="Product",
             cloud_status="RELEASED", tobe_object="-", tobe_status="-", desc="C1 릴리스 확인 (ADT API State)"),
        dict(alias="L", object_name="I_MaterialBOMLink", object_type="CDS_VIEW", usage="READ",
             key_fields="BillOfMaterial, BillOfMaterialVariant, Material, Plant, BillOfMaterialVariantUsage",
             cloud_status="RELEASED", tobe_object="-", tobe_status="-", desc="자재-BOM 연결. C1 릴리스 확인"),
        dict(alias="BH", object_name="I_BillOfMaterialTP_2", object_type="CDS_VIEW", usage="WRITE",
             key_fields="BillOfMaterial, BillOfMaterialCategory, BillOfMaterialVariant, BillOfMaterialVersion, "
                        "EngineeringChangeDocument, Material, Plant",
             cloud_status="RELEASED", tobe_object="-", tobe_status="-", desc="BOM BO 루트. BDEF C1 릴리스 (create)"),
        dict(alias="SI", object_name="I_BillOfMaterialItemTP_2", object_type="CDS_VIEW", usage="WRITE",
             key_fields=SI_KEYS, cloud_status="RELEASED", tobe_object="-", tobe_status="-",
             desc="BOM 아이템 쓰기 전용. 생성은 BH 의 create by _BillOfMaterialItem"),
        dict(alias="SD", object_name="I_BillOfMaterialItemDEX_3", object_type="CDS_VIEW", usage="READ",
             key_fields=SD_KEYS, cloud_status="RELEASED", tobe_object="-", tobe_status="-",
             desc="BOM 아이템 읽기 (C1 릴리스). TP_2 는 CDS select 소스로 못 씀 (v1.2)"),
        dict(alias="SH", object_name="I_BillOfMaterialHeaderDEX_2", object_type="CDS_VIEW", usage="READ",
             key_fields="BillOfMaterialCategory, BillOfMaterial, BillOfMaterialVariant, BOMHeaderInternalChangeCount",
             cloud_status="RELEASED", tobe_object="-", tobe_status="-",
             desc="BOM 헤더 읽기 (C1 릴리스). 기준수량 비교 (v1.3 P-1)"),
    ],
    "3_테이블": [
        dict(table_id="T01", role="LR_MAIN", label="GSCM BOM 헤더 체크", base_alias="GH", grain="GH.IF_ID",
             parent_table="-", parent_link="-", sort="IF_DATE DESC, IF_ID DESC", asis_location="신규 (As-Is 없음)",
             tobe_entity="ZC_CIH_GSBOMCHK"),
        dict(table_id="T02", role="OP_SUBTABLE", label="GSCM 아이템 → SAP 비교", base_alias="GI", grain="GI.IF_ID, GI.ITEM_SEQ",
             parent_table="T01", parent_link="GI.IF_ID = IF_ID", sort="ITEM_SEQ ASC", asis_location="신규 (As-Is 없음)",
             tobe_entity="ZC_CIH_GSBOMCHKITEM"),
        dict(table_id="T03", role="OP_SUBTABLE", label="SAP BOM 아이템 → GSCM 역방향", base_alias="SD",
             grain=", ".join(f"SD.{k.strip()}" for k in SD_KEYS.split(",")),
             parent_table="T01",
             parent_link="SD.BillOfMaterial = SAP_BOM_NO, SD.BillOfMaterialVariant = BOM_ALT",
             sort="ITEM_NO ASC", asis_location="신규 (As-Is 없음)", tobe_entity="ZC_CIH_GSBOMCHKSAP",
             desc="GSCM 에 없는 부품을 찾기 위한 역방향 테이블"),
    ],
    "3-1_행조건": [
        dict(table_id="T01", group=1, seq=1, field="GH.LATEST_FLAG", operator="EQ", value_type="CONST", value1="'X'", value2="-",
             asis_location="Q7 최신본만 (A4)"),
        dict(table_id="T03", group=1, seq=1, field="SD.BillOfMaterialCategory", operator="EQ", value_type="CONST", value1="'M'",
             value2="-", asis_location="자재 BOM 만"),
        dict(table_id="T03", group=1, seq=2, field="SD.IsDeleted", operator="IS_INITIAL", value_type="NONE", value1="-", value2="-",
             asis_location="R10 삭제 아이템 제외"),
        dict(table_id="T03", group=1, seq=3, field="SD.ValidityStartDate", operator="LE", value_type="FIELD", value1="_T03Hdr.CREATE_FROM",
             value2="-", asis_location="R10 비교 기준일 유효 (v1.2: 조회일 → 생성 유효시작일, ISS08)"),
        dict(table_id="T03", group=1, seq=4, field="SD.ValidityEndDate", operator="GE", value_type="FIELD", value1="_T03Hdr.CREATE_FROM",
             value2="-", asis_location="R10 비교 기준일 유효 (ISS08)"),
        dict(table_id="T03", group=1, seq=5, field="_T03Hdr.IF_ID", operator="IS_NOT_NULL", value_type="NONE", value1="-",
             value2="-", asis_location="GSCM 헤더와 연결된 SAP BOM 의 아이템만"),
    ],
    "4_경로": H_PATHS + [
        PATH("_PlantMap", "GH", "CC", "N:1", "UNIQUE_BY_RULE", "공통코드는 같은 코드의 유효기간이 겹치지 않음 (A2) → 기준일 1건"),
        PATH("_UsageMap", "GH", "CC", "N:1", "UNIQUE_BY_RULE", "공통코드 유효기간 비중첩 (A2)"),
        PATH("_SapBom", "T01", "L", "N:1", "UNIQUE_BY_RULE", "자재·플랜트·용도·대체 BOM 당 BOM 번호는 1개 (MAST 구조)",
             desc="도출 컬럼으로 연결 → 2층 CDS"),
        PATH("_ErrItems", "T01", "T02", "1:N", desc="불일치 아이템 수"),
        PATH("_CompErrItems", "T01", "T02", "1:N", desc="생성 불가 부품 수 (생성 전 검사 R05, v1.4 수량·단위 포함)"),
        PATH("_SapOnly", "T01", "T03", "1:N", desc="SAP 에만 있는 아이템 수"),
        PATH("_SameLatest", "T01", "GH", "1:N", desc="같은 GSCM 키(제품·공장·유형)의 최신본 수 — A4 위반 감지 (v1.4 UAT F4)"),
        PATH("_SapHdr", "T01", "SH", "N:1", "UNIQUE_BY_RULE",
             "변경번호(ECM) 미사용 → 범주·BOM·대체 BOM 당 헤더 1건. Z5U 실측: 헤더 218건 중 BOM 번호 중복은 전부 대체 BOM 차이 (ISS12)",
             desc="SAP BOM 헤더 기준수량·단위 (v1.3 P-1)"),
    ] + I_PATHS + [
        PATH("_Hdr", "GI", "T01", "N:1", "FULL_KEY", desc="헤더에서 도출한 SAP 키를 가져옴"),
        PATH("_SapItems", "T02", "SD", "1:N", desc="같은 부품이 여러 줄이면 수량 합계로 비교, 줄 수는 경고"),
        PATH("_SameComp", "T02", "GI", "1:N", desc="같은 수신 건의 같은 GSCM 부품 줄 (HBM 다이 적층 등, v1.3 R-1)"),
        PATH("_CompMat", "T02", "P", "N:1", "FULL_KEY", desc="도출 부품 자재마스터 — 기본단위 (v1.4 UAT F3)"),
        PATH("_T03Hdr", "SD", "T01", "N:1", "UNIQUE_BY_RULE",
             "T01 은 LATEST_FLAG='X' 만 → BOM 번호·대체 BOM (= 자재·플랜트·용도) 당 최신 GSCM 헤더 1건 (A4)"),
        PATH("_GscmItems", "T03", "T02", "1:N", desc="같은 수신 건에서 도출 부품이 같은 GSCM 아이템"),
    ],
    "4-1_경로조건": H_CONDS + [
        PC("_PlantMap", 1, "CC.CODE_GROUP", "CONST", "'FAC_PLANT'"),
        PC("_PlantMap", 2, "CC.CODE1", "FIELD", "GH.FACID"),
        PC("_PlantMap", 3, "CC.CODE2", "FIELD", "GH.BOM_TYPE", desc="같은 공장이라도 PKG/MODULE 라인 플랜트가 다름 (Q5)"),
        PC("_PlantMap", 4, "CC.VALID_FROM", "SYSTEM", "$SY.DATUM", op="LE"),
        PC("_PlantMap", 5, "CC.VALID_TO", "SYSTEM", "$SY.DATUM", op="GE"),
        PC("_UsageMap", 1, "CC.CODE_GROUP", "CONST", "'BOM_TYPE_USAGE'"),
        PC("_UsageMap", 2, "CC.CODE1", "FIELD", "GH.BOM_TYPE"),
        PC("_UsageMap", 3, "CC.CODE2", "CONST", "''"),
        PC("_UsageMap", 4, "CC.VALID_FROM", "SYSTEM", "$SY.DATUM", op="LE"),
        PC("_UsageMap", 5, "CC.VALID_TO", "SYSTEM", "$SY.DATUM", op="GE"),
        PC("_SapBom", 1, "L.Material", "COLUMN", "PRODUCT"),
        PC("_SapBom", 2, "L.Plant", "COLUMN", "PLANT"),
        PC("_SapBom", 3, "L.BillOfMaterialVariantUsage", "COLUMN", "BOM_USAGE"),
        PC("_SapBom", 4, "L.BillOfMaterialVariant", "COLUMN", "BOM_ALT"),
        PC("_ErrItems", 1, "T02.IF_ID", "COLUMN", "IF_ID"),
        PC("_ErrItems", 2, "T02.ITEM_STATUS", "CONST", "'OK'", op="NE"),
        PC("_CompErrItems", 1, "T02.IF_ID", "COLUMN", "IF_ID"),
        PC("_CompErrItems", 2, "T02.COMP_CHECK", "CONST", "'OK'", op="NE", desc="v1.4: 매핑 + 수량 + 단위 (UAT F2·F3)"),
        PC("_SameLatest", 1, "GH.PLAN_PRODUCT_ID", "COLUMN", "PLAN_PRODUCT_ID"),
        PC("_SameLatest", 2, "GH.FACID", "COLUMN", "FACID"),
        PC("_SameLatest", 3, "GH.BOM_TYPE", "COLUMN", "BOM_TYPE"),
        PC("_SameLatest", 4, "GH.LATEST_FLAG", "COLUMN", "LATEST_FLAG"),
        PC("_SapOnly", 1, "T03.IF_ID", "COLUMN", "IF_ID"),
        PC("_SapOnly", 2, "T03.ITEM_STATUS", "CONST", "'SAP_ONLY'"),
        PC("_SapHdr", 1, "SH.BillOfMaterialCategory", "CONST", "'M'"),
        PC("_SapHdr", 2, "SH.BillOfMaterial", "COLUMN", "SAP_BOM_NO"),
        PC("_SapHdr", 3, "SH.BillOfMaterialVariant", "COLUMN", "BOM_ALT"),
        PC("_SapHdr", 4, "SH.HeaderValidityStartDate", "COLUMN", "CREATE_FROM", op="LE", desc="비교 기준일 = 생성 유효시작일 (R10)"),
        PC("_SapHdr", 5, "SH.HeaderValidityEndDate", "COLUMN", "CREATE_FROM", op="GE"),
    ] + I_CONDS + [
        PC("_Hdr", 1, "T01.IF_ID", "FIELD", "GI.IF_ID"),
        PC("_CompMat", 1, "P.Product", "COLUMN", "COMP_PRODUCT"),
        PC("_SapItems", 1, "SD.BillOfMaterial", "COLUMN", "SAP_BOM_NO", desc="BOM 번호가 자재·플랜트·용도를 대신함 (MAST)"),
        PC("_SapItems", 2, "SD.BillOfMaterialVariant", "COLUMN", "BOM_ALT"),
        PC("_SapItems", 3, "SD.BillOfMaterialComponent", "COLUMN", "COMP_PRODUCT"),
        PC("_SapItems", 4, "SD.BillOfMaterialCategory", "CONST", "'M'"),
        PC("_SapItems", 5, "SD.IsDeleted", "CONST", "''"),
        PC("_SapItems", 6, "SD.ValidityStartDate", "COLUMN", "CHECK_DATE", op="LE", desc="v1.2 ISS08"),
        PC("_SapItems", 7, "SD.ValidityEndDate", "COLUMN", "CHECK_DATE", op="GE"),
        PC("_T03Hdr", 1, "T01.SAP_BOM_NO", "FIELD", "SD.BillOfMaterial"),
        PC("_T03Hdr", 2, "T01.BOM_ALT", "FIELD", "SD.BillOfMaterialVariant"),
        PC("_SameComp", 1, "GI.IF_ID", "COLUMN", "IF_ID"),
        PC("_SameComp", 2, "GI.COMP_PRODUCT_ID", "COLUMN", "COMP_PRODUCT_ID"),
        PC("_GscmItems", 1, "T02.IF_ID", "COLUMN", "IF_ID"),
        PC("_GscmItems", 2, "T02.COMP_PRODUCT", "COLUMN", "COMPONENT"),
    ],
    "5_컬럼": [
        # ---- T01 헤더: 수신 값
        C("T01", 1, "IF_ID", "인터페이스 ID", "CHAR", "20", "DIRECT", source="GH.IF_ID", key="Y", placement="SHOW_AND_OP",
          position="10", op_section="S01", asis_origin="GSCM 헤더", tobe_element="InterfaceID"),
        C("T01", 2, "BOM_TYPE", "BOM 유형", "CHAR", "3", "DIRECT", source="GH.BOM_TYPE", placement="SHOW_AND_OP", position="20",
          op_section="S01", asis_origin="Q1 (PKG / MOD / WLP)", tobe_element="BOMType"),
        C("T01", 3, "PLAN_PRODUCT_ID", "GSCM 제품", "CHAR", "40", "DIRECT", source="GH.PLAN_PRODUCT_ID", placement="SHOW_AND_OP",
          position="30", op_section="S01", asis_origin="Q2", tobe_element="PlanProductID"),
        C("T01", 4, "FACID", "GSCM 공장", "CHAR", "10", "DIRECT", source="GH.FACID", placement="SHOW_AND_OP", position="40",
          op_section="S01", asis_origin="Q5", tobe_element="FactoryID"),
        C("T01", 5, "IF_DATE", "수신일", "DATS", "8", "DIRECT", source="GH.IF_DATE", placement="SHOW", position="50",
          asis_origin="Q7", tobe_element="InterfaceDate"),
        C("T01", 6, "VALID_FROM", "GSCM 유효시작일", "DATS", "8", "DIRECT", source="GH.VALID_FROM", placement="OP_ONLY",
          op_section="S01", asis_origin="Q9", tobe_element="ValidFrom"),
        C("T01", 7, "BASE_QTY", "기준수량", "QUAN", "13,3", "DIRECT", source="GH.BASE_QTY", ref="BASE_UNIT",
          placement="OP_ONLY", op_section="S01", asis_origin="GSCM 헤더", tobe_element="BaseQuantity"),
        C("T01", 8, "BASE_UNIT", "기준단위", "UNIT", "3", "DIRECT", source="GH.BASE_UNIT", asis_origin="GSCM 헤더 (A3)",
          tobe_element="BaseUnit"),
        C("T01", 9, "PROC_STATUS", "생성 처리", "CHAR", "1", "DIRECT", source="GH.PROC_STATUS", placement="SHOW_AND_OP",
          position="55", op_section="S02", asis_origin="Q15 (' ' 미처리 / C 생성 / E 오류 / X 기존 BOM)", tobe_element="ProcessStatus"),
        C("T01", 10, "PROC_MSG", "처리 메시지", "CHAR", "220", "DIRECT", source="GH.PROC_MSG", placement="OP_ONLY",
          op_section="S02", asis_origin="Q15", tobe_element="ProcessMessage"),
    ] + emit("T01", 11, H_COLS) + [
        C("T01", 16, "PRODUCT", "SAP 제품", "CHAR", "40", "CASE", placement="SHOW_AND_OP", position="60", op_section="S01",
          asis_origin="R01", tobe_element="Product", desc="매핑 결과 OK 일 때만 값",
          null_handling="입력 컬럼은 집계값 (NULL 없음)"),
        C("T01", 17, "PLANT", "SAP 플랜트", "CHAR", "4", "LOOKUP", source="_PlantMap.VALUE1", no_match="INITIAL",
          placement="SHOW_AND_OP", position="70", op_section="S01", asis_origin="R02", tobe_element="Plant"),
        C("T01", 18, "BOM_USAGE", "BOM 용도", "CHAR", "1", "LOOKUP", source="_UsageMap.VALUE1", no_match="INITIAL",
          placement="OP_ONLY", op_section="S01", asis_origin="R03", tobe_element="BillOfMaterialVariantUsage"),
        C("T01", 19, "BOM_ALT", "대체 BOM", "CHAR", "2", "LOOKUP", source="_UsageMap.VALUE2", no_match="INITIAL",
          placement="OP_ONLY", op_section="S01", asis_origin="R03", tobe_element="BillOfMaterialVariant"),
        C("T01", 31, "LATEST_FLAG", "최신본", "CHAR", "1", "DIRECT", source="GH.LATEST_FLAG", asis_origin="A4",
          tobe_element="IsLatest", desc="행조건으로 항상 'X'. _SameLatest 조건용"),
        C("T01", 32, "SAME_LATEST_CNT", "같은 키 최신본 수", "INT", "10", "AGGREGATE", source="_SameLatest.*",
          agg_function="COUNT", agg_empty_value="NOT_POSSIBLE", agg_uom="NOT_APPLICABLE", placement="OP_ONLY", op_section="S05",
          asis_origin="UAT F4", tobe_element="SameKeyLatestCount", desc="자기 자신 포함 → 정상이면 1"),
        C("T01", 20, "SAP_BOM_NO", "SAP BOM", "CHAR", "8", "LOOKUP", source="_SapBom.BillOfMaterial", no_match="INITIAL",
          placement="SHOW_AND_OP", position="80", op_section="S02", action="BR01", asis_origin="SAP 생성 결과",
          tobe_element="BillOfMaterial"),
        C("T01", 21, "ERR_ITEM_CNT", "불일치 아이템", "INT", "10", "AGGREGATE", source="_ErrItems.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", placement="SHOW_AND_OP", position="90", op_section="S02",
          asis_origin="T02 집계", tobe_element="MismatchItemCount"),
        C("T01", 22, "COMP_ERR_CNT", "부품 매핑 오류", "INT", "10", "AGGREGATE", source="_CompErrItems.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", placement="OP_ONLY", op_section="S02",
          asis_origin="R05", tobe_element="ComponentMappingErrorCount"),
        C("T01", 23, "SAP_ONLY_CNT", "SAP 초과 아이템", "INT", "10", "AGGREGATE", source="_SapOnly.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", placement="SHOW_AND_OP", position="100", op_section="S02",
          asis_origin="T03 집계", tobe_element="SAPOnlyItemCount"),
        C("T01", 24, "CHECK_STATUS", "체크 결과", "CHAR", "20", "COMPARE_STATUS", status_ok_value="'OK'",
          placement="SHOW_AND_OP", position="15", op_section="S02", asis_origin="R08 (5-2 CM01~CM10)", tobe_element="CheckStatus",
          desc="v1.3: 리스트 두 번째 열 (UI 테스트·H1 — 화면에서 결과를 먼저 봄)"),
        C("T01", 25, "CHECK_CRIT", "결과 색상", "INT", "1", "CRITICALITY", crit_target="CHECK_STATUS",
          asis_origin="Q12", tobe_element="CheckStatusCriticality"),
        C("T01", 26, "CREATE_FROM", "생성 유효시작일", "DATS", "8", "CASE", asis_origin="Q9 (과거면 오늘)",
          null_handling="VALID_FROM 은 수신 필수 필드 (빈 값이면 오늘보다 작아 오늘)",
          tobe_element="CreateValidFrom"),
        C("T01", 27, "PROC_DATE", "처리일", "DATS", "8", "DIRECT", source="GH.PROC_DATE", placement="OP_ONLY",
          op_section="S02", asis_origin="H1 리뷰 (v1.3: 개발 중 화면에만 있던 항목을 설계서로)", tobe_element="ProcessDate"),
        C("T01", 28, "SAP_BASE_QTY", "SAP 기준수량", "QUAN", "13,3", "LOOKUP", source="_SapHdr.BOMHeaderQuantityInBaseUnit",
          ref="SAP_BASE_UNIT", no_match="INITIAL", placement="OP_ONLY", op_section="S02", asis_origin="H2 리뷰 P-1",
          tobe_element="SAPBaseQuantity"),
        C("T01", 29, "SAP_BASE_UNIT", "SAP 기준단위", "UNIT", "3", "LOOKUP", source="_SapHdr.BOMHeaderBaseUnit",
          no_match="INITIAL", asis_origin="H2 리뷰 P-1", tobe_element="SAPBaseUnit"),
        C("T01", 30, "SAP_BOM_STATE", "SAP BOM 상태", "CHAR", "10", "CASE", placement="OP_ONLY", op_section="S02",
          asis_origin="H2 리뷰 P-5", tobe_element="SAPBOMState",
          null_handling="입력은 LOOKUP(미일치 초기값)·수신 필드 → NULL 없음",
          desc="생성(C) 후 SAP 에서 BOM 이 지워지면 '없음' 이 아니라 '삭제됨' 으로 구분"),
        # ---- T02 GSCM 아이템
        C("T02", 1, "IF_ID", "인터페이스 ID", "CHAR", "20", "DIRECT", source="GI.IF_ID", key="Y", asis_origin="GSCM 아이템",
          tobe_element="InterfaceID"),
        C("T02", 2, "ITEM_SEQ", "순번", "NUMC", "4", "DIRECT", source="GI.ITEM_SEQ", key="Y", placement="SHOW", position="10",
          asis_origin="GSCM 아이템", tobe_element="ItemSequence"),
        C("T02", 3, "COMP_PRODUCT_ID", "GSCM 부품", "CHAR", "40", "DIRECT", source="GI.COMP_PRODUCT_ID", placement="SHOW",
          position="20", asis_origin="Q1 (PKG: Die·Substrate·Wire·EMC / MOD: PKG·PCB / WLP: Wafer·Bump)",
          tobe_element="ComponentPlanProductID"),
        C("T02", 4, "GSCM_QTY", "GSCM 수량", "QUAN", "13,3", "DIRECT", source="GI.COMP_QTY", ref="GSCM_UNIT", placement="SHOW",
          position="30", asis_origin="GSCM 아이템", tobe_element="GSCMQuantity"),
        C("T02", 5, "GSCM_UNIT", "단위", "UNIT", "3", "DIRECT", source="GI.COMP_UNIT", placement="SHOW", position="35",
          asis_origin="A3", tobe_element="GSCMUnit"),
    ] + emit("T02", 6, I_COLS) + [
        C("T02", 11, "COMP_PRODUCT", "SAP 부품", "CHAR", "40", "CASE", placement="SHOW", position="40",
          asis_origin="R01", tobe_element="Component", null_handling="입력 컬럼은 집계값 (NULL 없음)"),
        C("T02", 12, "SAP_BOM_NO", "SAP BOM", "CHAR", "8", "LOOKUP", source="_Hdr.SAP_BOM_NO", no_match="INITIAL",
          asis_origin="T01 도출값", tobe_element="BillOfMaterial", desc="최신본이 아닌 헤더의 아이템은 미일치 (T01 행조건)"),
        C("T02", 15, "BOM_ALT", "대체 BOM", "CHAR", "2", "LOOKUP", source="_Hdr.BOM_ALT", no_match="INITIAL",
          asis_origin="T01 도출값", tobe_element="BillOfMaterialVariant"),
        C("T02", 16, "SAP_ITEM_CNT", "SAP 아이템 수", "INT", "10", "AGGREGATE", source="_SapItems.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", asis_origin="R09", tobe_element="SAPItemCount"),
        C("T02", 17, "SAP_QTY", "SAP 수량", "QUAN", "13,3", "AGGREGATE", source="_SapItems.BillOfMaterialItemQuantity",
          ref="GSCM_UNIT", agg_function="SUM", agg_empty_value="0", agg_uom="CONVERT_BEFORE_AGG", placement="SHOW",
          position="50", asis_origin="Q13", tobe_element="SAPQuantity",
          desc="SAP 아이템 단위(BillOfMaterialItemUnit) → GSCM 단위로 unit_conversion 후 합계"),
        C("T02", 23, "GSCM_LINE_CNT", "GSCM 같은 부품 줄 수", "INT", "10", "AGGREGATE", source="_SameComp.*",
          agg_function="COUNT", agg_empty_value="NOT_POSSIBLE", agg_uom="NOT_APPLICABLE", asis_origin="H1 리뷰 R-1",
          tobe_element="GSCMLineCount", desc="자기 자신 포함 → 최소 1"),
        C("T02", 24, "GSCM_QTY_TOTAL", "GSCM 부품 합계", "QUAN", "13,3", "AGGREGATE", source="_SameComp.COMP_QTY",
          ref="GSCM_UNIT", agg_function="SUM", agg_empty_value="NOT_POSSIBLE", agg_uom="CONVERT_BEFORE_AGG", placement="SHOW",
          position="45", asis_origin="H1 리뷰 R-1", tobe_element="GSCMQuantityTotal",
          desc="같은 부품 줄을 이 줄 단위로 환산해 합계. SAP 합계와 비교 (다이 적층 HBM: 4+4 줄)"),
        C("T02", 18, "QTY_DIFF", "수량 차이", "QUAN", "13,3", "CALC", ref="GSCM_UNIT", expression="SAP_QTY - GSCM_QTY_TOTAL",
          null_handling="SAP_QTY·GSCM_QTY_TOTAL 은 집계 0건 값 0 (자기 줄 포함이라 GSCM 합계는 0건 없음)", rounding="ROUND_HALF_UP",
          placement="SHOW", position="60", asis_origin="Q13", tobe_element="QuantityDifference"),
        C("T02", 19, "ITEM_STATUS", "체크 결과", "CHAR", "20", "COMPARE_STATUS", status_ok_value="'OK'", placement="SHOW",
          position="70", asis_origin="R09 (5-2 CM11~CM16)", tobe_element="ItemCheckStatus"),
        C("T02", 20, "ITEM_CRIT", "결과 색상", "INT", "1", "CRITICALITY", crit_target="ITEM_STATUS", asis_origin="Q12",
          tobe_element="ItemCheckCriticality"),
        C("T02", 22, "CHECK_DATE", "비교 기준일", "DATS", "8", "LOOKUP", source="_Hdr.CREATE_FROM", no_match="INITIAL",
          asis_origin="R10 (v1.2)", tobe_element="CheckDate",
          desc="SAP 아이템 유효성 판단일 = 생성 유효시작일. 미래 유효 BOM 도 비교 가능 (ISS08)"),
        C("T02", 25, "COMP_BASE_UNIT", "부품 기본단위", "UNIT", "3", "LOOKUP", source="_CompMat.BaseUnit", no_match="INITIAL",
          placement="SHOW", position="38", asis_origin="UAT F3", tobe_element="ComponentBaseUnit",
          desc="매핑 실패 부품은 '' (COMP_CHECK 가 매핑 오류를 먼저 판정)"),
        C("T02", 26, "COMP_CHECK", "생성 전 부품 검사", "CHAR", "20", "CASE", asis_origin="R05 + UAT F2·F3",
          tobe_element="ComponentPreCheck", null_handling="입력은 집계·LOOKUP 초기값 (NULL 없음)",
          desc="생성 Job 이 이 값으로 부분 BOM 금지 판단 (COMP_ERR_CNT). SAP 저장 단계까지 가서 실패하지 않게"),
        C("T02", 21, "BOM_ITEM_NO", "생성 아이템 번호", "NUMC", "4", "CALC", expression="ITEM_SEQ * 10",
          null_handling="ITEM_SEQ 는 키 (NULL 없음)", rounding="NOT_APPLICABLE", asis_origin="Q10", tobe_element="BOMItemNumber"),
        # ---- T03 SAP 아이템 역방향 (키 5개는 I_BillOfMaterialItemDEX_3 키)
        *[C("T03", i + 1, col, lab, dt, ln, "DIRECT", source=f"SD.{fld}", key="Y", asis_origin="SAP BOM 아이템 키",
            tobe_element=fld)
          for i, (col, lab, dt, ln, fld) in enumerate([
              ("BOM_CAT", "BOM 범주", "CHAR", "1", "BillOfMaterialCategory"),
              ("BOM_NO", "BOM", "CHAR", "8", "BillOfMaterial"),
              ("BOM_ALT", "대체 BOM", "CHAR", "2", "BillOfMaterialVariant"),
              ("ITEM_NODE", "아이템 노드", "NUMC", "8", "BillOfMaterialItemNodeNumber"),
              ("ITEM_CHG", "아이템 변경 카운터", "NUMC", "8", "BOMInstceInternalChangeNumber")])],

        C("T03", 9, "ITEM_NO", "아이템", "CHAR", "4", "DIRECT", source="SD.BillOfMaterialItemNumber", placement="SHOW",
          position="5", asis_origin="SAP BOM 아이템", tobe_element="BillOfMaterialItemNumber"),
        C("T03", 10, "COMPONENT", "SAP 부품", "CHAR", "40", "DIRECT", source="SD.BillOfMaterialComponent", placement="SHOW",
          position="10", asis_origin="SAP BOM 아이템", tobe_element="BillOfMaterialComponent"),
        C("T03", 11, "SAP_QTY", "SAP 수량", "QUAN", "13,3", "DIRECT", source="SD.BillOfMaterialItemQuantity", ref="SAP_UNIT",
          placement="SHOW", position="20", asis_origin="SAP BOM 아이템", tobe_element="BillOfMaterialItemQuantity"),
        C("T03", 12, "SAP_UNIT", "단위", "UNIT", "3", "DIRECT", source="SD.BillOfMaterialItemUnit", placement="SHOW",
          position="25", asis_origin="SAP BOM 아이템", tobe_element="BillOfMaterialItemUnit"),
        C("T03", 13, "IF_ID", "인터페이스 ID", "CHAR", "20", "LOOKUP", source="_T03Hdr.IF_ID", no_match="INITIAL",
          asis_origin="T01 역참조", tobe_element="InterfaceID", desc="행조건으로 연결된 것만 남으므로 실제 미일치 없음"),
        C("T03", 14, "GSCM_MATCH_CNT", "GSCM 일치 수", "INT", "10", "AGGREGATE", source="_GscmItems.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", asis_origin="Q12", tobe_element="GSCMMatchCount"),
        C("T03", 15, "ITEM_STATUS", "체크 결과", "CHAR", "20", "COMPARE_STATUS", status_ok_value="'MATCHED'", placement="SHOW",
          position="40", asis_origin="5-2 CM21", tobe_element="SAPItemCheckStatus"),
    ],
    "5-1_분기": H_BR + [
        BR("T01", "PRODUCT", 1, 1, "PROD_STATUS", "EQ", "CONST", "'OK'", "PROD_OLD", desc="구자재번호 1건"),
        BR("T01", "PRODUCT", 1, 2, "PROD_CNT_OLD", "EQ", "CONST", "1"),
        BR("T01", "PRODUCT", 2, 1, "PROD_STATUS", "EQ", "CONST", "'OK'", "PROD_CODE", desc="공통코드 1건"),
        ELSE("T01", "PRODUCT", 3, "''"),
        BR("T01", "CREATE_FROM", 1, 1, "VALID_FROM", "LT", "SYSTEM", "$SY.DATUM", "$SY.DATUM", desc="소급 금지 (Q9)"),
        ELSE("T01", "CREATE_FROM", 2, "VALID_FROM"),
        BR("T01", "CHECK_CRIT", 1, 1, "CHECK_STATUS", "EQ", "CONST", "'OK'", "3"),
        BR("T01", "CHECK_CRIT", 2, 1, "CHECK_STATUS", "EQ", "CONST", "'SAP_EXTRA_ITEM'", "2", desc="CM07 은 경고"),
        ELSE("T01", "CHECK_CRIT", 3, "1"),
        BR("T01", "SAP_BOM_STATE", 1, 1, "SAP_BOM_NO", "IS_NOT_INITIAL", "NONE", "-", "'EXISTS'"),
        BR("T01", "SAP_BOM_STATE", 2, 1, "PROC_STATUS", "EQ", "CONST", "'C'", "'DELETED'", desc="생성 성공 기록이 있는데 SAP 에 없음"),
        ELSE("T01", "SAP_BOM_STATE", 3, "'NONE'"),
    ] + I_BR + [
        BR("T02", "COMP_PRODUCT", 1, 1, "COMP_STATUS", "EQ", "CONST", "'OK'", "COMP_OLD"),
        BR("T02", "COMP_PRODUCT", 1, 2, "COMP_CNT_OLD", "EQ", "CONST", "1"),
        BR("T02", "COMP_PRODUCT", 2, 1, "COMP_STATUS", "EQ", "CONST", "'OK'", "COMP_CODE"),
        ELSE("T02", "COMP_PRODUCT", 3, "''"),
        BR("T02", "COMP_CHECK", 1, 1, "COMP_STATUS", "NE", "CONST", "'OK'", "COMP_STATUS", desc="매핑 오류 그대로"),
        BR("T02", "COMP_CHECK", 2, 1, "GSCM_QTY", "LE", "CONST", "0", "'QTY_INVALID'",
           desc="UAT F2: 0 이면 SAP 저장에서 'mandatory field' 로 실패"),
        BR("T02", "COMP_CHECK", 3, 1, "GSCM_UNIT", "NE", "COLUMN", "COMP_BASE_UNIT", "'UNIT_MISMATCH'",
           desc="UAT F3: 기본단위와 다르면 SAP 저장 실패 (대체단위 환산은 2단계, ISS19)"),
        ELSE("T02", "COMP_CHECK", 4, "'OK'"),
        BR("T02", "ITEM_CRIT", 1, 1, "ITEM_STATUS", "EQ", "CONST", "'OK'", "3"),
        BR("T02", "ITEM_CRIT", 2, 1, "ITEM_STATUS", "EQ", "CONST", "'SAP_ITEM_DUPLICATE'", "2", desc="CM15 는 경고"),
        ELSE("T02", "ITEM_CRIT", 3, "1"),
    ],
    "5-2_비교규칙": [
        CM("CM19", "T01", "CHECK_STATUS", 1, "SAME_LATEST_CNT", "LE", "CONST", "1", "'DUPLICATE_LATEST'", origin="UAT F4 / A4",
           desc="최신본이 2건 이상이면 어느 것으로 만들지 모름 → 임의로 고르지 않음 (Q4 원칙). T03 역방향 행도 중복되므로 맨 먼저"),
        CM("CM01", "T01", "CHECK_STATUS", 2, "PROD_STATUS", "NE", "CONST", "'NOT_FOUND'", "'PRODUCT_NOT_FOUND'"),
        CM("CM02", "T01", "CHECK_STATUS", 3, "PROD_STATUS", "NE", "CONST", "'AMBIGUOUS'", "'PRODUCT_AMBIGUOUS'",
           desc="Q4: 임의로 고르지 않음"),
        CM("CM03", "T01", "CHECK_STATUS", 4, "PLANT", "NOT_INITIAL", "NONE", "-", "'PLANT_NOT_MAPPED'"),
        CM("CM04", "T01", "CHECK_STATUS", 5, "BOM_USAGE", "NOT_INITIAL", "NONE", "-", "'USAGE_NOT_MAPPED'"),
        CM("CM08", "T01", "CHECK_STATUS", 6, "SAP_BOM_STATE", "NE", "CONST", "'DELETED'", "'SAP_BOM_DELETED'",
           origin="H2 리뷰 P-5", desc="생성했는데 SAP 에서 사라짐 → 재처리 필요 (MISSING 보다 먼저)"),
        CM("CM05", "T01", "CHECK_STATUS", 7, "SAP_BOM_NO", "NOT_INITIAL", "NONE", "-", "'SAP_BOM_MISSING'"),
        CM("CM09", "T01", "CHECK_STATUS", 8, "SAP_BASE_UNIT", "EQ", "COLUMN", "BASE_UNIT", "'BASE_UNIT_DIFF'",
           origin="H2 리뷰 P-1"),
        CM("CM10", "T01", "CHECK_STATUS", 9, "SAP_BASE_QTY", "TOL_ABS", "COLUMN", "BASE_QTY", "'BASE_QTY_DIFF'", tol="0.001",
           origin="H2 리뷰 P-1", desc="기준수량이 바뀌면 모든 부품 비율이 바뀜 → 아이템 비교보다 먼저"),
        CM("CM06", "T01", "CHECK_STATUS", 10, "ERR_ITEM_CNT", "EQ", "CONST", "0", "'ITEM_MISMATCH'"),
        CM("CM07", "T01", "CHECK_STATUS", 11, "SAP_ONLY_CNT", "EQ", "CONST", "0", "'SAP_EXTRA_ITEM'", sev="WARNING"),
        CM("CM11", "T02", "ITEM_STATUS", 1, "COMP_STATUS", "NE", "CONST", "'NOT_FOUND'", "'COMP_NOT_FOUND'"),
        CM("CM12", "T02", "ITEM_STATUS", 2, "COMP_STATUS", "NE", "CONST", "'AMBIGUOUS'", "'COMP_AMBIGUOUS'"),
        CM("CM17", "T02", "ITEM_STATUS", 3, "COMP_CHECK", "NE", "CONST", "'QTY_INVALID'", "'GSCM_QTY_INVALID'",
           origin="UAT F2"),
        CM("CM18", "T02", "ITEM_STATUS", 4, "COMP_CHECK", "NE", "CONST", "'UNIT_MISMATCH'", "'UNIT_MISMATCH'",
           origin="UAT F3"),
        CM("CM13", "T02", "ITEM_STATUS", 5, "SAP_BOM_NO", "NOT_INITIAL", "NONE", "-", "'NO_SAP_BOM'"),
        CM("CM14", "T02", "ITEM_STATUS", 6, "SAP_ITEM_CNT", "GE", "CONST", "1", "'SAP_ITEM_MISSING'"),
        CM("CM15", "T02", "ITEM_STATUS", 7, "SAP_ITEM_CNT", "LE", "COLUMN", "GSCM_LINE_CNT", "'SAP_ITEM_DUPLICATE'", sev="WARNING",
           desc="v1.3 R-1: SAP 줄 수가 GSCM 같은 부품 줄 수보다 많을 때만"),
        CM("CM16", "T02", "ITEM_STATUS", 8, "SAP_QTY", "TOL_ABS", "COLUMN", "GSCM_QTY_TOTAL", "'QTY_DIFF'", tol="0.001",
           origin="Q13 / H1 R-1", desc="부품별 합계끼리 비교. GSCM 단위 환산 후 소수 3자리 오차 허용"),
        CM("CM21", "T03", "ITEM_STATUS", 1, "GSCM_MATCH_CNT", "GE", "CONST", "1", "'SAP_ONLY'", origin="Q12"),
    ],
    "6_선택필드": [
        dict(sf_id="SF01", asis_param="-", asis_type="NONE", table_id="T01", target_column="IF_DATE", input_kind="RANGE",
             mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-", value_help="-",
             check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF02", asis_param="-", asis_type="NONE", table_id="T01", target_column="BOM_TYPE", input_kind="MULTI_VALUE",
             mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-", value_help="-", check_rule="-",
             tobe_impl="FILTER_FIELD", removal_reason="-", desc="PKG / MOD / WLP"),
        dict(sf_id="SF03", asis_param="-", asis_type="NONE", table_id="T01", target_column="PLANT", input_kind="MULTI_VALUE",
             mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-", value_help="I_PlantStdVH", check_rule="-",
             tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF04", asis_param="-", asis_type="NONE", table_id="T01", target_column="CHECK_STATUS",
             input_kind="MULTI_VALUE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="-", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF05", asis_param="-", asis_type="NONE", table_id="T01", target_column="PROC_STATUS",
             input_kind="MULTI_VALUE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="-", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
    ],
    "7_OP레이아웃": [
        dict(section_id="S01", table_id="T01", seq=1, section_type="HEADER_FIELD_GROUP", label="GSCM → SAP 도출", subtable="-"),
        dict(section_id="S02", table_id="T01", seq=2, section_type="FIELD_GROUP", label="생성·체크 결과", subtable="-"),
        dict(section_id="S05", table_id="T01", seq=3, section_type="FIELD_GROUP", label="매핑 상세", subtable="-",
             desc="v1.3: 개발 중 화면에만 추가돼 있던 섹션 (왕복 검증 RT11 로 발견) → H1 확인 후 설계서로"),
        dict(section_id="S03", table_id="T01", seq=4, section_type="SUBTABLE", label="GSCM 아이템 비교", subtable="T02"),
        dict(section_id="S04", table_id="T01", seq=5, section_type="SUBTABLE", label="SAP BOM 아이템 (역방향)", subtable="T03"),
    ],
    "8_업무규칙": [
        dict(br_id="BR01", rule_type="NAVIGATION", asis_location="Q12", target="T01.SAP_BOM_NO", trigger="USER_ACTION",
             trigger_columns="-", condition="ALWAYS", outcome="SAP BOM 조회 앱으로 이동", message_id="-",
             tobe_impl="UI_ANNOTATION", tobe_name="@Consumption.semanticObject: 'MaterialBOM'"),
        dict(br_id="BR02", rule_type="VALIDATION", asis_location="R05 / Q11", target="T01", trigger="JOB_RUN",
             trigger_columns="-", condition="T01.CHECK_STATUS <> 'SAP_BOM_MISSING' AND T01.SAP_BOM_NO = ''",
             outcome="생성하지 않음, 처리상태 E + 메시지 (헤더 오류)", message_id="M01", tobe_impl="JOB_CLASS",
             tobe_name="ZCL_CIH_GSBOM_CREATE->precheck"),
        dict(br_id="BR03", rule_type="VALIDATION", asis_location="R06 / Q8", target="T01", trigger="JOB_RUN",
             trigger_columns="-", condition="T01.SAP_BOM_NO <> '' — 처리 대상을 읽은 시점이 아니라 그 건을 처리하는 시점에 다시 읽음 "
                                             "(같은 실행 안에서 앞 건이 같은 BOM 을 만들었을 수 있음, v1.4 UAT F1)",
             outcome="생성하지 않음, 처리상태 X + 기존 BOM 번호", message_id="M02", tobe_impl="JOB_CLASS",
             tobe_name="ZCL_CIH_GSBOM_CREATE->precheck"),
        dict(br_id="BR06", rule_type="VALIDATION", asis_location="R05 / Q11 (v1.4 UAT)", target="T01", trigger="JOB_RUN",
             trigger_columns="-", condition="T01.CHECK_STATUS = 'SAP_BOM_MISSING' AND T01.COMP_ERR_CNT > 0",
             outcome="생성하지 않음 (부분 BOM 금지), 처리상태 E + 생성 불가 부품 수", message_id="M05", tobe_impl="JOB_CLASS",
             tobe_name="ZCL_CIH_GSBOM_CREATE->process_one",
             desc="v1.3 까지 M01 로 'header SAP_BOM_MISSING' 이 찍혀 헤더 문제처럼 보임 (UAT 피드백)"),
        dict(br_id="BR04", rule_type="DETERMINATION", asis_location="R04 / R07", target="T01", trigger="JOB_RUN",
             trigger_columns="-", condition="T01.PROC_STATUS <> 'C' AND T01.PROC_STATUS <> 'X'",
             outcome="처리 대상 선정 → WR01·WR02 생성 → 성공 시 처리상태 C + BOM 번호 (WR03)", message_id="M03",
             tobe_impl="JOB_CLASS", tobe_name="ZCL_CIH_GSBOM_CREATE->process"),
        dict(br_id="BR05", rule_type="VALIDATION", asis_location="R07 / Q11 (v1.2)", target="T01", trigger="JOB_RUN",
             trigger_columns="-", condition="T01.CHECK_STATUS = 'SAP_BOM_MISSING' AND T01.COMP_ERR_CNT = 0 (BR02·BR03 통과) 이고 EML 저장 실패",
             outcome="ROLLBACK ENTITIES, 처리상태 E + 저장 오류 텍스트, 다음 수신 건 계속", message_id="M04",
             tobe_impl="JOB_CLASS", tobe_name="ZCL_CIH_GSBOM_CREATE->process_one"),
    ],
    "9_DB변경": [
        dict(wr_id="WR01", target_alias="BH", operation="INSERT", row_source="T01",
             key_fields="Material, Plant, BillOfMaterialCategory, BillOfMaterialVariant",
             asis_commit="신규 (As-Is 없음)", lock_object="I_BillOfMaterialTP_2 lock master",
             error_rollback="수신 건(IF_ID) 단위: 헤더·아이템·수신 상태 함께 롤백 후 상태 E 만 별도 커밋",
             tobe_impl="EML_IN_JOB", tobe_target="I_BillOfMaterialTP_2 CREATE", desc="BOM 번호는 시스템 채번 (mapped)"),
        dict(wr_id="WR02", target_alias="SI", operation="INSERT", row_source="T02", key_fields="BillOfMaterialItemNumber",
             asis_commit="신규 (As-Is 없음)", lock_object="WR01 과 같음", error_rollback="WR01 과 같은 LUW",
             tobe_impl="EML_IN_JOB", tobe_target="CREATE BY \\_BillOfMaterialItem", desc="한 아이템이라도 실패하면 BOM 전체 미생성 (Q11)"),
        dict(wr_id="WR03", target_alias="GH", operation="UPDATE", row_source="T01", key_fields="IF_ID",
             asis_commit="신규 (As-Is 없음)", lock_object="없음 (Job 단일 실행: 카탈로그 중복 실행 금지)",
             error_rollback="성공: WR01 과 같은 LUW / 실패: ROLLBACK ENTITIES 후 상태 E 만 커밋",
             tobe_impl="SQL_IN_JOB", tobe_target="UPDATE ZAT_CIH_GSBOMH"),
    ],
    "9-1_쓰기필드": [
        W("WR01", "Material", "COLUMN", "PRODUCT"),
        W("WR01", "Plant", "COLUMN", "PLANT"),
        W("WR01", "BillOfMaterialCategory", "CONST", "'M'"),
        W("WR01", "BillOfMaterialVariantUsage", "COLUMN", "BOM_USAGE"),
        W("WR01", "BillOfMaterialVariant", "COLUMN", "BOM_ALT"),
        W("WR01", "HeaderValidityStartDate", "COLUMN", "CREATE_FROM"),
        W("WR01", "BOMHeaderBaseUnit", "COLUMN", "BASE_UNIT"),
        W("WR01", "BOMHeaderQuantityInBaseUnit", "COLUMN", "BASE_QTY"),
        W("WR02", "BillOfMaterialItemNumber", "COLUMN", "BOM_ITEM_NO"),
        W("WR02", "BillOfMaterialItemCategory", "CONST", "'L'", "Q10 재고 품목"),
        W("WR02", "BillOfMaterialComponent", "COLUMN", "COMP_PRODUCT"),
        W("WR02", "BillOfMaterialItemQuantity", "COLUMN", "GSCM_QTY"),
        W("WR02", "BillOfMaterialItemUnit", "COLUMN", "GSCM_UNIT"),
        W("WR02", "IsProductionRelevant", "CONST", "'X'", "필수 필드 (스파이크에서 확인)"),
        W("WR02", "BOMItemIsCostingRelevant", "CONST", "'X'", "빈 값이면 저장 시 원가 관련 지시자 오류 (스파이크)"),
        W("WR02", "ValidityStartDate", "COLUMN", "CHECK_DATE",
          "v1.2: 비우면 오늘로 들어가 미래 유효 헤더(TC02)와 충돌 → 'Bill of material is not valid'"),
        W("WR03", "IF_ID", "COLUMN", "IF_ID"),
        W("WR03", "PROC_STATUS", "CONST", "'C'", "성공 C / BR02 E / BR03 X / 저장 실패 E"),
        W("WR03", "SAP_BOM", "COLUMN", "SAP_BOM_NO", "성공 시 EML mapped 의 BOM 번호, BR03 이면 기존 BOM"),
        W("WR03", "PROC_MSG", "CONST", "'M01~M04 텍스트'", "메시지 텍스트 (Application Log 에도 기록)"),
        W("WR03", "PROC_DATE", "SYSTEM", "$SY.DATUM"),
        W("WR03", "PROC_TIME", "SYSTEM", "$SY.UZEIT"),
        W("WR03", "PROC_BY", "SYSTEM", "$SY.UNAME"),
    ],
    "10_메시지": [
        dict(msg_id="M01", msg_class="ZCIH_GSBOM", msg_no="001", msg_type="E", text="BOM not created: header check &1",
             var1="T01.CHECK_STATUS", var2="-", var3="-", var4="-", tobe_handling="APPLICATION_LOG"),
        dict(msg_id="M02", msg_class="ZCIH_GSBOM", msg_no="002", msg_type="W", text="SAP BOM &1 already exists, not created",
             var1="T01.SAP_BOM_NO", var2="-", var3="-", var4="-", tobe_handling="APPLICATION_LOG"),
        dict(msg_id="M03", msg_class="ZCIH_GSBOM", msg_no="003", msg_type="S", text="SAP BOM &1 created (&2)",
             var1="T01.SAP_BOM_NO", var2="T01.IF_ID", var3="-", var4="-", tobe_handling="APPLICATION_LOG"),
        dict(msg_id="M04", msg_class="ZCIH_GSBOM", msg_no="004", msg_type="E", text="SAP BOM save failed: &1",
             var1="T01.PROC_MSG", var2="-", var3="-", var4="-", tobe_handling="APPLICATION_LOG",
             desc="&1 = EML reported 첫 메시지 텍스트 앞 50자 (v1.2)"),
        dict(msg_id="M05", msg_class="ZCIH_GSBOM", msg_no="007", msg_type="E",
             text="BOM not created: &1 component(s) unusable (see item check)",
             var1="T01.COMP_ERR_CNT", var2="-", var3="-", var4="-", tobe_handling="APPLICATION_LOG", desc="v1.4 BR06"),
    ],
    "11_테스트케이스": [
        dict(tc_id="TC01", targets="T01, T02, T03, T01.PROD_CNT_OLD, T01.PROD_OLD, T01.PROD_STATUS, T01.PRODUCT, T01.PLANT, "
                                  "T01.BOM_USAGE, T01.BOM_ALT, T01.SAP_BOM_NO, T01.ERR_ITEM_CNT, T01.SAP_ONLY_CNT, T01.COMP_ERR_CNT, "
                                  "T01.CHECK_STATUS, T01.CHECK_CRIT, T01.CREATE_FROM, T01.SAP_BOM_STATE, T01.SAP_BASE_QTY, T01.SAP_BASE_UNIT, T01.PROD_CNT_CODE, T01.PROD_CODE, T02.COMP_CNT_OLD, T02.COMP_OLD, "
                                  "T02.COMP_CNT_CODE, T02.COMP_CODE, T02.COMP_STATUS, T02.COMP_PRODUCT, T02.SAP_BOM_NO, "
                                  "T02.BOM_ALT, T02.SAP_ITEM_CNT, T02.SAP_QTY, T02.QTY_DIFF, "
                                  "T02.ITEM_STATUS, T02.ITEM_CRIT, T02.BOM_ITEM_NO, T02.COMP_CHECK, T02.COMP_BASE_UNIT, T03.IF_ID, T03.GSCM_MATCH_CNT, "
                                  "T03.ITEM_STATUS, BR04, WR01, WR02, WR03",
             precondition="PKG BOM GS0001: D5P16G-FBGA(=ZGSPKG01 구자재번호) / FAB-ICN / 부품 Die(구자재번호)·Substrate·EMC(공통코드 MAT_MAP)·Wire(구자재번호). "
                          "FAC_PLANT(FAB-ICN, PKG)=4310, BOM_TYPE_USAGE(PKG)=1/01, SAP BOM 없음",
             input="생성 Job 실행 → 체크 앱 조회", expected="생성 C, SAP BOM 채번, 아이템 0010~0040. 헤더 OK·녹색, 아이템 4건 OK, 역방향 4건 MATCHED",
             test_method="E2E_SYSTEM"),
        dict(tc_id="TC02", targets="T01.CREATE_FROM, T02.COMP_STATUS, T02.COMP_PRODUCT, T02.CHECK_DATE",
             precondition="MODULE BOM GS0002: D5M32G-RDIMM(구자재번호) / FAB-ICN / 유효시작일 미래(+30일) / 부품 D5P16G-FBGA 8ST + PCB(공통코드). FAC_PLANT(FAB-ICN, MOD)=4330",
             input="TC01", expected="플랜트 4330 (PKG 와 다름), 생성 유효시작일 = GSCM 유효시작일, 생성 C. 비교 기준일 = 생성 유효시작일 → 체크 OK (v1.2)", test_method="E2E_SYSTEM"),
        dict(tc_id="TC03", targets="T01.PROD_CNT_OLD, T01.PROD_OLD, T01.PROD_CNT_CODE, T01.PROD_CODE, T01.PROD_STATUS, T01.PRODUCT, T02.COMP_STATUS", precondition="WLP BOM GS0003: 제품 HB3-WLP(공통코드 MAT_MAP) / 웨이퍼(구자재번호) 1ST + Bump(구자재번호) 2,000ST, FAB-CJU → 4310",
             input="TC01", expected="생성 C, 체크 OK", test_method="E2E_SYSTEM"),
        dict(tc_id="TC04", targets="CM01, BR02, T01.SAP_BOM_STATE, T01.PROD_CNT_OLD, T01.PROD_OLD, T01.PROD_CNT_CODE, T01.PROD_CODE, T01.PROD_STATUS, T01.PRODUCT, T01.CHECK_CRIT", precondition="GS0004 제품 D5P24G-FBGA 매핑 없음", input="TC01",
             expected="생성 안 됨, 처리 E, 체크 PRODUCT_NOT_FOUND·빨강", test_method="E2E_SYSTEM"),
        dict(tc_id="TC05", targets="CM02, T01.PROD_CNT_OLD, T01.PROD_OLD, T01.PROD_CNT_CODE, T01.PROD_CODE, T01.PROD_STATUS", precondition="GS0005 제품 AMB-PKG-01: 구자재번호는 ZGSAMB01, 공통코드는 ZGSAMB02",
             input="TC01", expected="생성 안 됨, PRODUCT_AMBIGUOUS, 행 1건 (중복 없음)", test_method="E2E_SYSTEM"),
        dict(tc_id="TC06", targets="CM03, T01.PROD_STATUS", precondition="GS0006 FACID FAB-XXX (공통코드 없음)", input="TC01",
             expected="생성 안 됨, PLANT_NOT_MAPPED", test_method="E2E_SYSTEM"),
        dict(tc_id="TC07", targets="CM04, T01.BOM_USAGE", precondition="BOM_TYPE_USAGE 에 TST 유형 없음, GS0007 BOM 유형 TST",
             input="TC01", expected="생성 안 됨, USAGE_NOT_MAPPED", test_method="E2E_SYSTEM"),
        dict(tc_id="TC08", targets="CM05, CM11, CM13, T01.COMP_ERR_CNT, T02.COMP_CNT_OLD, T02.COMP_OLD, T02.COMP_CNT_CODE, T02.COMP_CODE, T02.COMP_STATUS, T02.COMP_PRODUCT, T02.SAP_ITEM_CNT, T02.SAP_QTY, T02.COMP_CHECK",
             precondition="GS0008 부품 SUB-UNKNOWN 매핑 없음 (나머지 정상)", input="TC01",
             expected="생성 안 됨(부분 BOM 금지), 처리 E, 헤더 SAP_BOM_MISSING, 해당 아이템 COMP_NOT_FOUND, 나머지 NO_SAP_BOM",
             test_method="E2E_SYSTEM"),
        dict(tc_id="TC09", targets="CM12, T02.COMP_OLD, T02.COMP_CNT_CODE, T02.COMP_CODE, T02.COMP_STATUS", precondition="GS0009 부품 AMB-COMP-01 을 구자재번호로 가진 자재 2개", input="TC01",
             expected="생성 안 됨, COMP_AMBIGUOUS", test_method="E2E_SYSTEM"),
        dict(tc_id="TC10", targets="CM06, CM16, T01.ERR_ITEM_CNT, T02.QTY_DIFF, T02.ITEM_CRIT",
             precondition="GS0010 생성 후 SAP 에서 Wire 수량 0.12 → 0.15 변경 (EML update)", input="체크 앱 조회",
             expected="Wire QTY_DIFF, 수량 차이 0.030 / 헤더 ITEM_MISMATCH", test_method="E2E_SYSTEM"),
        dict(tc_id="TC11", targets="CM07, CM21, T01.CHECK_CRIT, T01.SAP_ONLY_CNT, T03.GSCM_MATCH_CNT",
             precondition="GS0011 생성 후 SAP 에 EMC 아이템 추가 (EML create)", input="체크 앱 조회",
             expected="역방향 EMC SAP_ONLY, 헤더 SAP_EXTRA_ITEM·노랑", test_method="E2E_SYSTEM"),
        dict(tc_id="TC12", targets="CM14, T02.SAP_ITEM_CNT, T02.SAP_QTY", precondition="GS0012 생성 후 SAP 에서 Die 아이템 삭제", input="체크 앱 조회",
             expected="Die SAP_ITEM_MISSING, 헤더 ITEM_MISMATCH", test_method="E2E_SYSTEM"),
        dict(tc_id="TC13", targets="CM15, T02.ITEM_CRIT", precondition="GS0013 생성 후 SAP 에서 Substrate 1 → 0.5 로 바꾸고 0.5 한 줄 더 (합계 1)",
             input="체크 앱 조회", expected="Substrate SAP_ITEM_DUPLICATE·노랑, 수량 일치", test_method="E2E_SYSTEM"),
        dict(tc_id="TC14", targets="BR03", precondition="GS0014: GS0001 과 같은 제품·공장·유형 재수신 (GS0001 최신 플래그 해제)",
             input="생성 Job 재실행", expected="생성 안 됨, 처리 X, 기존 BOM 번호 기록, 체크 OK", test_method="E2E_SYSTEM"),
        dict(tc_id="TC16", targets="BR05",
             precondition="v1.1 코드 (아이템 유효시작일 미지정) 로 GS0002(유효시작일 미래) 생성",
             input="생성 Job 실행 → 코드 수정 후 재실행",
             expected="1차: GS0002 만 E + 004 'Bill of material is not valid', 다른 건은 C (건별 커밋). 2차: E 재처리 → C",
             test_method="E2E_SYSTEM"),
        dict(tc_id="TC15", targets="BR01", precondition="TC01", input="SAP BOM 번호 클릭",
             expected="BOM 조회 앱으로 이동", test_method="MANUAL_UI"),
        dict(tc_id="TC17", targets="T02.GSCM_LINE_CNT, T02.GSCM_QTY_TOTAL, CM15, CM16",
             precondition="GS0015 HBM 형 PKG: 같은 Die(HBM-DIE-16G) 가 두 줄 (4ST + 4ST, 다이 적층 상·하단) + Substrate 1ST",
             input="생성 Job 실행 → 체크 앱 조회",
             expected="생성 C, SAP 아이템 Die 2줄. Die 두 줄 모두 GSCM 합계 8 = SAP 합계 8, OK (v1.2 였으면 QTY_DIFF + DUPLICATE)",
             test_method="E2E_SYSTEM"),
        dict(tc_id="TC18", targets="CM10, T01.SAP_BASE_QTY, T01.SAP_BASE_UNIT",
             precondition="GS0016 PKG 생성 후 SAP 에서 헤더 기준수량 1 → 10 변경 (EML update)", input="체크 앱 조회",
             expected="헤더 BASE_QTY_DIFF·빨강, SAP 기준수량 10", test_method="E2E_SYSTEM"),
        dict(tc_id="TC19", targets="CM08, T01.SAP_BOM_STATE",
             precondition="GS0017 PKG 생성(C) 후 SAP BOM 삭제 (EML delete)", input="체크 앱 조회",
             expected="헤더 SAP_BOM_DELETED (SAP_BOM_MISSING 아님), SAP BOM 상태 DELETED", test_method="E2E_SYSTEM"),
        dict(tc_id="TC20", targets="CM09, T01.CHECK_STATUS, T01.SAP_BOM_STATE, T01.CHECK_CRIT, T01.PROD_STATUS, T02.COMP_STATUS, "
                                  "T02.ITEM_STATUS, T02.ITEM_CRIT, T03.ITEM_STATUS",
             precondition="설계서 5-1·5-2 에서 생성한 ABAP Unit (tools/spec-gen/gen_aunit.py)",
             input="ABAP Unit 실행 (CDS test double: 식 뷰의 입력 뷰만 채움)",
             expected="모든 분기·규칙이 설계서 순서대로 판정 (단위 불일치 BASE_UNIT_DIFF 포함 — 실시스템에서 헤더 단위 변경은 재현 어려움)",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC21", targets="BR03",
             precondition="UAT U00246~U00255: U00001~U00010 과 같은 제품·공장·유형이 최신 플래그 'X' 로 한 번 더 (GSCM 재전송, 같은 실행에서 처리)",
             input="생성 Job 1회 실행", expected="앞 건 C, 뒤 건 X + 앞 건 BOM 번호 (SAP 저장 오류 'Alternative 1 already exists' 아님)",
             test_method="E2E_SYSTEM"),
        dict(tc_id="TC22", targets="CM17, BR06, T02.COMP_CHECK, T01.COMP_ERR_CNT",
             precondition="UAT U00041·U00042: Die 수량 0", input="생성 Job → 체크 앱",
             expected="SAP 저장 시도 없음, 처리 E + M05 (생성 불가 부품 1), 아이템 GSCM_QTY_INVALID", test_method="E2E_SYSTEM"),
        dict(tc_id="TC23", targets="CM18, T02.COMP_CHECK, T02.COMP_BASE_UNIT",
             precondition="UAT U00043·U00044: Die 단위 EA (자재 기본단위 ST)", input="생성 Job → 체크 앱",
             expected="SAP 저장 시도 없음, 처리 E + M05, 아이템 UNIT_MISMATCH, 부품 기본단위 ST 표시", test_method="E2E_SYSTEM"),
        dict(tc_id="TC24", targets="CM19, T01.SAME_LATEST_CNT, T01.LATEST_FLAG",
             precondition="UAT U00248: U00003 과 같은 제품·공장·유형이 둘 다 최신 플래그 'X' (인바운드 API 를 거치지 않고 적재)",
             input="체크 앱 조회", expected="두 헤더 모두 DUPLICATE_LATEST·빨강, 같은 키 최신본 수 2. Job 은 생성 안 함",
             test_method="E2E_SYSTEM"),
    ],
    "12_이슈결정": [
        dict(iss_id="ISS01", kind="ASSUMPTION", content="GSCM 수신 테이블 구조 (헤더·아이템) = 2_소스객체 GH·GI (요구사항 A1)",
             related="GH, GI", status="CLOSED", resolution="가정으로 설계. 실제 구조를 받으면 2_소스객체·컬럼 갱신 후 재검사", owner="Claude"),
        dict(iss_id="ISS02", kind="ASSUMPTION", content="공통코드 키 = CODE_GROUP, CODE1, CODE2, VALID_TO / 값 VALUE1, VALUE2 / 같은 코드 유효기간 비중첩 (A2)",
             related="_PlantMap, _UsageMap, _ProdByCode, _CompByCode", status="CLOSED", resolution="가정으로 설계", owner="Claude"),
        dict(iss_id="ISS03", kind="ASSUMPTION", content="최신 플래그는 제품·공장·유형당 1건 (A4)",
             related="T01, _T03Hdr", status="CLOSED", resolution="가정으로 설계", owner="Claude"),
        dict(iss_id="ISS04", kind="DECISION", content="구자재번호와 공통코드가 서로 다른 자재를 가리키면?",
             related="T01.PROD_STATUS, T02.COMP_STATUS, CM02, CM12", status="CLOSED",
             resolution="임의로 고르지 않고 AMBIGUOUS 오류 (Q4)", owner="Claude"),
        dict(iss_id="ISS05", kind="DECISION", content="이미 SAP BOM 이 있으면?", related="BR03", status="CLOSED",
             resolution="1단계는 생성하지 않고 X 로 기록, 체크 앱에서 차이 확인 (Q8). 변경 반영은 2단계", owner="Claude"),
        dict(iss_id="ISS06", kind="DECISION", content="일부 부품 매핑 실패 시 부분 BOM 생성?", related="BR02, WR02", status="CLOSED",
             resolution="생성하지 않음 (Q11)", owner="Claude"),
        dict(iss_id="ISS07", kind="ASSUMPTION", content="GSCM 단위 코드 = SAP 내부 단위 코드 (A3)",
             related="T02.GSCM_UNIT, T02.SAP_QTY", status="CLOSED", resolution="가정으로 설계", owner="Claude"),
        dict(iss_id="ISS08", kind="RISK", content="체크 기준일이 조회일이라 유효시작일이 미래인 BOM 은 SAP 아이템이 없어 보임 (TC02)",
             related="R10, _SapItems, TC02", status="CLOSED",
             resolution="v1.2: 통합 테스트(TC02)에서 실제로 재현 → 비교 기준일을 생성 유효시작일(CREATE_FROM)로 변경 (T02.CHECK_DATE, T03 행조건)", owner="Claude"),
        dict(iss_id="ISS09", kind="DECISION", content="BOM 아이템 유효시작일 미지정 시 오늘로 들어가 미래 헤더와 충돌 (TC02 생성 실패)",
             related="WR02", status="CLOSED", resolution="v1.2: 아이템 ValidityStartDate = CHECK_DATE (헤더와 동일)", owner="Claude"),
        dict(iss_id="ISS10", kind="DECISION", content="I_BillOfMaterialItemTP_2 를 체크 CDS 소스로 못 씀 (transactional projection)",
             related="SI, SD, T03, _SapItems", status="CLOSED", resolution="v1.2: 읽기는 C1 릴리스 I_BillOfMaterialItemDEX_3 (SD), 쓰기만 SI", owner="Claude"),
        dict(iss_id="ISS11", kind="DECISION",
             content="H1 R-1: HBM·MCP 는 같은 다이가 여러 줄 (적층 위치별). 줄마다 SAP 합계와 비교하면 QTY_DIFF·DUPLICATE 오탐",
             related="_SameComp, T02.GSCM_QTY_TOTAL, T02.GSCM_LINE_CNT, CM15, CM16, TC17", status="CLOSED",
             resolution="v1.3: 부품별 합계끼리 비교, 중복은 SAP 줄 수 > GSCM 줄 수일 때만. 생성은 줄 그대로 (적층 위치 추적)",
             owner="생산기술 PL (H1, 가정)"),
        dict(iss_id="ISS12", kind="DECISION",
             content="H2 P-1: 헤더 기준수량이 SAP 에서 바뀌면 부품 비율이 전부 바뀌는데 체크가 못 봄. 헤더 뷰 키에 변경 카운터가 있음",
             related="SH, _SapHdr, CM09, CM10, TC18", status="CLOSED",
             resolution="v1.3: I_BillOfMaterialHeaderDEX_2 를 UNIQUE_BY_RULE 로 연결 (ECM 미사용 전제, Z5U 실측 근거). ECM 도입 시 재설계 필요",
             owner="PP 컨설턴트 (H2, 가정)"),
        dict(iss_id="ISS13", kind="DECISION",
             content="H2 P-5: 생성(C) 후 SAP 에서 BOM 이 삭제되면 SAP_BOM_MISSING 으로 보여 '아직 안 만든 건' 과 구분 안 됨. Job 도 C 라 재생성 안 함",
             related="T01.SAP_BOM_STATE, CM08, TC19", status="CLOSED",
             resolution="v1.3: SAP_BOM_DELETED 상태 분리. 재생성은 담당자가 처리상태를 비워 재처리 (자동 재생성 안 함 — 의도된 삭제일 수 있음)",
             owner="PP 컨설턴트 (H2, 가정)"),
        dict(iss_id="ISS14", kind="DECISION",
             content="H1 R-2: GSCM ID 에 소문자·앞뒤 공백이 섞여 들어오면 매핑 실패",
             related="T01.PROD_STATUS, T02.COMP_STATUS", status="CLOSED",
             resolution="SAP 에서 보정하지 않음. I/F 규약(대문자·trim)을 GSCM 이 보장하고, 어기면 NOT_FOUND 로 드러나게 둠 (UAT 로 확인)",
             owner="생산기술 PL (H1, 가정)"),
        dict(iss_id="ISS15", kind="DECISION",
             content="왕복 검증(roundtrip.py)에서 시스템에만 있던 UI 결정 3건 발견: 매핑 상세 섹션, 체크 결과 열 위치, 아이템 매핑 결과 표시",
             related="S05, T01.CHECK_STATUS, T02.COMP_STATUS, T01.PROC_DATE", status="CLOSED",
             resolution="v1.3: H1 확인 후 설계서에 반영 → 소비 뷰·DDLX 를 설계서에서 재생성 (손 수정 금지)", owner="Claude"),
        dict(iss_id="ISS16", kind="DECISION",
             content="H2: R10 비교 기준일 = 생성 유효시작일 (v1.2 에서 Claude 가 테스트 후 바꾼 기대값 TC02) 승인 여부",
             related="R10, TC02, T02.CHECK_DATE", status="CLOSED",
             resolution="승인. 단 ECM 으로 나중 날짜 변경을 쓰기 시작하면 '오늘' 기준 비교를 추가해야 함 (2단계)",
             owner="PP 컨설턴트 (H2, 가정)"),
        dict(iss_id="ISS17", kind="DECISION",
             content="UAT F1: GSCM 이 같은 제품을 최신 2건으로 보내면 같은 실행 안에서 두 번째가 SAP 저장 오류(E)",
             related="BR03, TC21", status="CLOSED",
             resolution="v1.4: Job 이 건마다 처리 직전에 기존 BOM 을 다시 읽음 → 두 번째는 X. 근본 원인(최신 2건)은 인바운드 API 가 막음 (ADR C1)",
             owner="UAT 리더 (H4, 가정)"),
        dict(iss_id="ISS18", kind="DECISION",
             content="UAT F2: 부품 수량 0 이 SAP 저장까지 가서 'BILLOFMATERIALITEMQUANTITY is a mandatory field' 로 실패 — 원인을 알기 어려움",
             related="T02.COMP_CHECK, CM17, BR06, TC22", status="CLOSED",
             resolution="v1.4: 생성 전 부품 검사(COMP_CHECK)에 수량 > 0 추가 → 부분 BOM 금지와 같은 경로로 E", owner="UAT 리더 (H4, 가정)"),
        dict(iss_id="ISS19", kind="DECISION",
             content="UAT F3: GSCM 단위 EA 가 자재 기본단위 ST 와 달라 SAP 저장 실패",
             related="T02.COMP_BASE_UNIT, CM18, TC23", status="CLOSED",
             resolution="v1.4: 기본단위와 다르면 UNIT_MISMATCH 로 생성 전 차단. GSCM 은 SAP 기본단위로 보내는 것이 I/F 규약 "
                        "(대체단위 환산 허용은 2단계 — 자재별 환산 계수 필요)", owner="PP 컨설턴트 (H2, 가정)"),
        dict(iss_id="ISS20", kind="DECISION",
             content="UAT F4: 최신본이 같은 키로 2건이면(A4 위반) 역방향 T03 행이 헤더 수만큼 중복되고 일치 수가 합쳐짐 — "
                     "설계서가 _T03Hdr 를 UNIQUE_BY_RULE 로 선언했고 검사기는 그 선언을 믿음",
             related="_T03Hdr, _SameLatest, CM19, TC24", status="CLOSED",
             resolution="1차 통제: 인바운드 API 가 이전 최신 플래그 해제 (ADR C1). 2차: CM19 DUPLICATE_LATEST 로 화면·Job 에서 드러냄. "
                        "도구: grain_check.py 로 실데이터에서 테이블 grain 유일성 검사 (UNIQUE_BY_RULE 가정 감시)",
             owner="UAT 리더 (H4, 가정)"),
    ],
    "13_변경이력": [
        dict(version="1.0", date="2026-12-11", author="Claude", sheets="전체", content="최초 작성 (체크만)"),
        dict(version="1.1", date="2026-12-18", author="Claude", sheets="전체",
             content="요구사항 인터뷰 반영: 자재 매핑 구자재번호 ∪ 공통코드, BOM 생성 배치(8·9·10 시트), 생성 테스트 케이스"),
        dict(version="1.2", date="2026-12-18", author="Claude", sheets="2, 3, 3-1, 4-1, 5, 9-1, 10, 11, 12",
             content="개발·통합 테스트 반영: 아이템 읽기 소스 DEX_3, 비교 기준일 = 생성 유효시작일, 아이템 유효시작일 쓰기, 메시지 영문, 저장 실패 규칙 BR05·M04·TC16"),
        dict(version="1.3", date="2026-12-18", author="Claude", sheets="1, 2, 4, 4-1, 5, 5-1, 5-2, 7, 11, 12",
             content="H1·H2 리뷰 + 왕복 검증 반영: 부품별 합계 비교(R-1), 헤더 기준수량·단위 비교(P-1), 삭제된 SAP BOM 구분(P-5), "
                     "UI 결정 설계서화(S05, 결과 열 위치), 생성 ABAP Unit TC20"),
        dict(version="1.4", date="2026-12-18", author="Claude", sheets="4, 4-1, 5, 5-1, 5-2, 8, 10, 11, 12",
             content="UAT(H4) 반영: 생성 전 부품 검사 COMP_CHECK (수량 > 0, 기본단위 일치), 부품 오류 메시지 분리(BR06·M05), "
                     "기존 BOM 재확인 시점(BR03, 같은 실행 중복), 같은 키 최신본 중복 CM19"),
    ],
}


# v1.3 (H1 + 왕복 검증 ISS15): 매핑 판단 근거를 Object Page '매핑 상세'(S05)에, 아이템 매핑 결과는 아이템 표에
for _c in DATA["5_컬럼"]:
    if _c["table_id"] == "T01" and _c["column"] in ("PROD_CNT_OLD", "PROD_OLD", "PROD_CNT_CODE", "PROD_CODE", "PROD_STATUS"):
        _c.update(placement="OP_ONLY", op_section="S05")
    if _c["table_id"] == "T02" and _c["column"] == "COMP_STATUS":
        _c.update(placement="SHOW", position="42")

