"""작성 예시 3 (H5): Classic 리포트 ZPP_BOM_COMP_CHK 'BOM 부품 기준정보 점검' → RAP 전환.

GSCM 예시와 달리 As-Is 테이블(MAST · STPO · MARA · MAKT)로 쓰고 2_소스객체 / 2-1_필드매핑 으로 To-Be 릴리스 CDS 를 짝짓는다.
작성자 가정: GSCM 프로젝트에 참여하지 않은 다른 PP 컨설턴트 (가상 인물 '박기준'). 이 파일은 검사·배포 반영 후 v1.1.
초안 v0.1 (작성자의 실수 10건 포함, 검사 FAIL) 은 draft_v01() 로 재현 → docs/projects/gscm-bom/08_H5_신규설계서.md

As-Is (가정): 플랜트별 자재 BOM 을 읽어 부품의 자재마스터 상태를 점검하는 ALV.
  FORM GET_BOM   : SELECT MAST WHERE werks = p_werks AND matnr IN s_matnr AND stlan IN s_stlan
  FORM GET_ITEMS : SELECT STAS + STPO FOR ALL ENTRIES IN gt_mast (stlty 'M', lkenz 공백, 오늘 유효한 변경 상태)
  FORM CHECK     : MARA 없음 → 'COMP_NOT_FOUND', LVORM 'X' → 'COMP_DELETED', MENGE 0 → 'QTY_ZERO',
                   MEINS <> MARA-MEINS → 'UNIT_DIFF' (경고, 노랑). 헤더 신호등: 아이템 없음 노랑, 점검 필요 있음 빨강
Z5U 구현: 생성기(tools/spec-gen) 가 만든 CDS 만 사용, 패키지 ZCIH_SPEC_BM
"""
import copy


def C(table, seq, column, label, dtype, length, deriv, **kw):
    d = dict(table_id=table, seq=seq, column=column, label=label, data_type=dtype, length=length,
             derivation=deriv, key_flag=kw.pop("key", "N"), ref_column=kw.pop("ref", "-"),
             placement=kw.pop("placement", "SHOW"))
    d.update(kw)
    return d


def PATH(pid, frm, target, card, mm="-", asis="FOR_ALL_ENTRIES", fae="SKIP_SELECT", desc=None):
    d = {"path_id": pid, "from": frm, "target_alias": target, "cardinality": card, "multi_match": mm,
         "pick_order": "-", "unique_reason": "-", "asis_method": asis, "fae_empty": fae if asis == "FOR_ALL_ENTRIES" else "-",
         "tobe_impl": "CDS_ASSOCIATION"}
    if desc:
        d["desc"] = desc
    return d


def PC(path, seq, target, st, sv, op="EQ", desc=None):
    d = dict(path_id=path, seq=seq, target_field=target, operator=op, source_type=st, source_value=sv)
    if desc:
        d["desc"] = desc
    return d


def BR(table, column, branch, seq, cond, op, vt, v1, result, desc=None):
    d = dict(table_id=table, column=column, branch=branch, cond_seq=seq, cond_column=cond, operator=op,
             value_type=vt, value1=v1, value2="-", result=result)
    if desc:
        d["desc"] = desc
    return d


def ELSE(table, column, branch, result):
    return dict(table_id=table, column=column, branch=branch, cond_seq=1, cond_column="ELSE", operator="-",
                value_type="-", value1="-", value2="-", result=result)


def CM(cid, seq, left, check, rt, rv, code, sev="ERROR", origin="FORM CHECK", desc=None):
    d = dict(cmp_id=cid, table_id="T02", status_column="ITEM_CHECK", seq=seq, left_column=left, check=check,
             right_type=rt, right_value=rv, tolerance="-", error_code=code, severity=sev, asis_origin=origin)
    if desc:
        d["desc"] = desc
    return d


def FM(alias, f, typ, tobe, conv="NONE", rule=None, desc=None):
    d = dict(alias=alias, asis_field=f, asis_type=typ, tobe_field=tobe, conversion=conv)
    if rule:
        d["conversion_rule"] = rule
    if desc:
        d["desc"] = desc
    return d


OVERVIEW = {
    "program_id": "ZPP_BOM_COMP_CHK", "tcode": "ZPP31", "program_type": "REPORT_ALV", "process_type": "READ_ONLY",
    "summary": "PP 기준정보 담당자가 플랜트의 자재 BOM 별로 부품의 자재마스터 상태(미존재·삭제 표시·수량 0·단위 불일치)를 "
               "점검하고, 점검이 필요한 BOM 을 골라 부품 목록을 확인한다.",
    "tobe_bo_type": "QUERY_ONLY_CDS", "draft": "N", "object_page": "Y", "tobe_package": "ZCIH_SPEC_BM",
    "tobe_service_def": "ZUI_CIH_BOMCOMPCHK", "tobe_binding": "ZUI_CIH_BOMCOMPCHK_O4",
    "data_volume": "플랜트당 MAST 약 3,000건, BOM 당 부품 5~40건 (플랜트 필수)",
    "author": "박기준 (가정)", "reviewer": "Claude (H5 리뷰·개발)", "version": "1.1",
}

DATA = {
    "2_소스객체": [
        dict(alias="L", object_name="MAST", object_type="TABLE", usage="READ", key_fields="MATNR, WERKS, STLAN, STLNR, STLAL",
             cloud_status="NOT_RELEASED", tobe_object="I_MaterialBOMLink", tobe_status="RELEASED", desc="자재-BOM 연결"),
        dict(alias="S", object_name="STPO", object_type="TABLE", usage="READ", key_fields="STLTY, STLNR, STLAL, STLKN, STPOZ",
             cloud_status="NOT_RELEASED", tobe_object="I_BillOfMaterialItemDEX_3", tobe_status="RELEASED",
             desc="BOM 아이템. As-Is 는 STAS 와 조인해 대체 BOM(STLAL) 별로 읽음 → 키에 STLAL 포함 (ISS03)"),
        dict(alias="M", object_name="MARA", object_type="TABLE", usage="READ", key_fields="MATNR",
             cloud_status="NOT_RELEASED", tobe_object="I_Product", tobe_status="RELEASED", desc="자재 일반"),
        dict(alias="T", object_name="MAKT", object_type="TABLE", usage="READ", key_fields="MATNR, SPRAS",
             cloud_status="NOT_RELEASED", tobe_object="I_ProductDescription", tobe_status="RELEASED", desc="자재 내역"),
    ],
    "2-1_필드매핑": [
        FM("L", "MATNR", "MATNR", "Material"), FM("L", "WERKS", "WERKS_D", "Plant"),
        FM("L", "STLAN", "STLAN", "BillOfMaterialVariantUsage"), FM("L", "STLNR", "STNUM", "BillOfMaterial"),
        FM("L", "STLAL", "STALT", "BillOfMaterialVariant"),
        FM("S", "STLTY", "STLTY", "BillOfMaterialCategory"), FM("S", "STLNR", "STNUM", "BillOfMaterial"),
        FM("S", "STLAL", "STALT", "BillOfMaterialVariant", desc="As-Is 는 STAS-STLAL"),
        FM("S", "STLKN", "STLKN", "BillOfMaterialItemNodeNumber"),
        FM("S", "STPOZ", "CIM_COUNT", "BOMInstceInternalChangeNumber"),
        FM("S", "POSNR", "SPOSN", "BillOfMaterialItemNumber"), FM("S", "IDNRK", "IDNRK", "BillOfMaterialComponent"),
        FM("S", "MENGE", "KMPMG", "BillOfMaterialItemQuantity"), FM("S", "MEINS", "KMPME", "BillOfMaterialItemUnit"),
        FM("S", "DATUV", "DATUV", "ValidityStartDate"),
        FM("S", "DATUB", "DATUB", "ValidityEndDate", conv="SEMANTIC",
           rule="As-Is 는 다음 변경 상태의 DATUV - 1 로 계산 (FORM GET_ITEMS). To-Be 는 표준 필드 ValidityEndDate (ISS01)"),
        FM("S", "LKENZ", "LKENZ", "IsDeleted"),
        FM("M", "MATNR", "MATNR", "Product"), FM("M", "MTART", "MTART", "ProductType"),
        FM("M", "LVORM", "LVOMA", "IsMarkedForDeletion"), FM("M", "MEINS", "MEINS", "BaseUnit"),
        FM("T", "MATNR", "MATNR", "Product"), FM("T", "SPRAS", "SPRAS", "Language"),
        FM("T", "MAKTX", "MAKTX", "ProductDescription"),
    ],
    "3_테이블": [
        dict(table_id="T01", role="LR_MAIN", label="자재 BOM", base_alias="L",
             grain="L.MATNR, L.WERKS, L.STLAN, L.STLNR, L.STLAL", parent_table="-", parent_link="-",
             sort="MATNR ASC, STLAN ASC, STLAL ASC", asis_location="GT_MAST (FORM GET_BOM)", tobe_entity="ZC_CIH_BMBOM"),
        dict(table_id="T02", role="OP_SUBTABLE", label="부품", base_alias="S",
             grain="S.STLTY, S.STLNR, S.STLAL, S.STLKN, S.STPOZ", parent_table="T01",
             parent_link="S.STLNR = STLNR, S.STLAL = STLAL", sort="POSNR ASC",
             asis_location="GT_ITEM (FORM GET_ITEMS), 더블클릭 팝업 ALV", tobe_entity="ZC_CIH_BMITEM"),
    ],
    "3-1_행조건": [
        dict(table_id="T02", group=1, seq=1, field="S.STLTY", operator="EQ", value_type="CONST", value1="'M'", value2="-",
             asis_location="FORM GET_ITEMS: stlty = 'M'", desc="자재 BOM 만 (장비 BOM 'E' 제외)"),
        dict(table_id="T02", group=1, seq=2, field="S.LKENZ", operator="IS_INITIAL", value_type="NONE", value1="-",
             value2="-", asis_location="FORM GET_ITEMS: lkenz = space"),
        dict(table_id="T02", group=1, seq=3, field="S.DATUV", operator="LE", value_type="SYSTEM", value1="$SY.DATUM",
             value2="-", asis_location="FORM GET_ITEMS: datuv <= sy-datum"),
        dict(table_id="T02", group=1, seq=4, field="S.DATUB", operator="GE", value_type="SYSTEM", value1="$SY.DATUM",
             value2="-", asis_location="FORM GET_ITEMS: 계산한 유효 종료일 >= sy-datum", desc="ISS01"),
    ],
    "4_경로": [
        PATH("_HdrText", "L", "T", "N:1", "FULL_KEY", asis="LOOP_READ_TABLE", desc="헤더 자재 내역"),
        PATH("_Items", "T01", "T02", "1:N", asis="FOR_ALL_ENTRIES", desc="부품 수"),
        PATH("_ErrItems", "T01", "T02", "1:N", asis="FOR_ALL_ENTRIES", desc="점검 필요 부품 수 (경고 포함, ISS02)"),
        PATH("_Comp", "S", "M", "N:1", "FULL_KEY", desc="부품 자재마스터"),
        PATH("_CompText", "S", "T", "N:1", "FULL_KEY", asis="LOOP_READ_TABLE", desc="부품 내역"),
    ],
    "4-1_경로조건": [
        PC("_HdrText", 1, "T.MATNR", "FIELD", "L.MATNR"),
        PC("_HdrText", 2, "T.SPRAS", "SYSTEM", "$SY.LANGU"),
        PC("_Items", 1, "T02.STLNR", "COLUMN", "STLNR"),
        PC("_Items", 2, "T02.STLAL", "COLUMN", "STLAL"),
        PC("_ErrItems", 1, "T02.STLNR", "COLUMN", "STLNR"),
        PC("_ErrItems", 2, "T02.STLAL", "COLUMN", "STLAL"),
        PC("_ErrItems", 3, "T02.ITEM_CHECK", "CONST", "'OK'", op="NE"),
        PC("_Comp", 1, "M.MATNR", "FIELD", "S.IDNRK"),
        PC("_CompText", 1, "T.MATNR", "FIELD", "S.IDNRK"),
        PC("_CompText", 2, "T.SPRAS", "SYSTEM", "$SY.LANGU"),
    ],
    "5_컬럼": [
        C("T01", 1, "MATNR", "자재", "CHAR", "40", "DIRECT", source="L.MATNR", key="Y", placement="SHOW_AND_OP",
          position="10", op_section="S01", asis_origin="GT_OUT-MATNR", tobe_element="Material"),
        C("T01", 2, "MAKTX", "자재내역", "CHAR", "40", "TEXT", source="_HdrText.MAKTX", no_match="INITIAL",
          code_column="MATNR", placement="SHOW_AND_OP", position="15", op_section="S01", asis_origin="GT_OUT-MAKTX",
          tobe_element="MaterialName"),
        C("T01", 3, "WERKS", "플랜트", "CHAR", "4", "DIRECT", source="L.WERKS", key="Y", position="20",
          asis_origin="GT_OUT-WERKS", tobe_element="Plant"),
        C("T01", 4, "STLAN", "BOM 용도", "CHAR", "1", "DIRECT", source="L.STLAN", key="Y", position="30",
          asis_origin="GT_OUT-STLAN", tobe_element="BillOfMaterialVariantUsage"),
        C("T01", 5, "STLNR", "BOM", "CHAR", "8", "DIRECT", source="L.STLNR", key="Y", position="40",
          asis_origin="GT_OUT-STLNR", tobe_element="BillOfMaterial"),
        C("T01", 6, "STLAL", "대체 BOM", "CHAR", "2", "DIRECT", source="L.STLAL", key="Y", position="50",
          asis_origin="GT_OUT-STLAL", tobe_element="BillOfMaterialVariant"),
        C("T01", 7, "ITEM_CNT", "부품 수", "INT", "10", "AGGREGATE", source="_Items.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", position="60", asis_origin="DESCRIBE TABLE gt_item (BOM 별)",
          tobe_element="ComponentCount"),
        C("T01", 8, "ERR_CNT", "점검 필요 부품", "INT", "10", "AGGREGATE", source="_ErrItems.*", agg_function="COUNT",
          agg_empty_value="0", agg_uom="NOT_APPLICABLE", position="70", asis_origin="FORM CHECK 결과 집계",
          tobe_element="ComponentIssueCount"),
        C("T01", 9, "HDR_STATUS", "BOM 점검 결과", "CHAR", "12", "CASE", null_handling="입력은 COUNT (0건이면 0, NULL 없음)",
          position="80", asis_origin="FORM SET_LIGHT", tobe_element="BOMCheckStatus"),
        C("T01", 10, "HDR_CRIT", "결과 색상", "INT", "1", "CRITICALITY", crit_target="HDR_STATUS", placement="HIDDEN",
          asis_origin="GT_OUT-LIGHT", tobe_element="BOMCheckCriticality"),
        C("T02", 1, "STLTY", "BOM 범주", "CHAR", "1", "DIRECT", source="S.STLTY", key="Y", placement="HIDDEN",
          asis_origin="GT_ITEM-STLTY", tobe_element="BillOfMaterialCategory"),
        C("T02", 2, "STLNR", "BOM", "CHAR", "8", "DIRECT", source="S.STLNR", key="Y", placement="HIDDEN",
          asis_origin="GT_ITEM-STLNR", tobe_element="BillOfMaterial"),
        C("T02", 3, "STLAL", "대체 BOM", "CHAR", "2", "DIRECT", source="S.STLAL", key="Y", placement="HIDDEN",
          asis_origin="GT_ITEM-STLAL", tobe_element="BillOfMaterialVariant"),
        C("T02", 4, "STLKN", "노드", "NUMC", "8", "DIRECT", source="S.STLKN", key="Y", placement="HIDDEN",
          asis_origin="GT_ITEM-STLKN", tobe_element="BillOfMaterialItemNodeNumber"),
        C("T02", 5, "STPOZ", "변경 카운터", "NUMC", "8", "DIRECT", source="S.STPOZ", key="Y", placement="HIDDEN",
          asis_origin="GT_ITEM-STPOZ", tobe_element="BOMInstceInternalChangeNumber"),
        C("T02", 6, "POSNR", "아이템", "CHAR", "4", "DIRECT", source="S.POSNR", position="10",
          asis_origin="GT_ITEM-POSNR", tobe_element="BillOfMaterialItemNumber"),
        C("T02", 7, "IDNRK", "부품", "CHAR", "40", "DIRECT", source="S.IDNRK", position="20",
          asis_origin="GT_ITEM-IDNRK", tobe_element="BillOfMaterialComponent"),
        C("T02", 8, "COMP_TEXT", "부품 내역", "CHAR", "40", "TEXT", source="_CompText.MAKTX", no_match="INITIAL",
          code_column="IDNRK", position="30", asis_origin="GT_ITEM-MAKTX", tobe_element="ComponentName"),
        C("T02", 9, "MENGE", "수량", "QUAN", "13,3", "DIRECT", source="S.MENGE", ref="MEINS", position="40",
          asis_origin="GT_ITEM-MENGE", tobe_element="BillOfMaterialItemQuantity"),
        C("T02", 10, "MEINS", "단위", "UNIT", "3", "DIRECT", source="S.MEINS", position="45",
          asis_origin="GT_ITEM-MEINS", tobe_element="BillOfMaterialItemUnit"),
        C("T02", 11, "DATUV", "유효 시작", "DATS", "8", "DIRECT", source="S.DATUV", position="50",
          asis_origin="GT_ITEM-DATUV", tobe_element="ValidityStartDate"),
        C("T02", 12, "COMP_TYPE", "부품 자재유형", "CHAR", "4", "LOOKUP", source="_Comp.MTART", no_match="INITIAL",
          position="60", asis_origin="FORM CHECK: SELECT SINGLE mtart FROM mara", tobe_element="ComponentProductType",
          desc="자재 없으면 공백 → CM01"),
        C("T02", 13, "COMP_DEL", "부품 삭제 표시", "CHAR", "1", "LOOKUP", source="_Comp.LVORM", no_match="INITIAL",
          placement="HIDDEN", asis_origin="FORM CHECK: mara-lvorm", tobe_element="ComponentIsDeleted",
          desc="자재 일반(클라이언트) 수준 삭제 표시만. 플랜트 수준 삭제는 범위 밖 (ISS04)"),
        C("T02", 14, "COMP_BASE_UNIT", "부품 기본단위", "UNIT", "3", "LOOKUP", source="_Comp.MEINS", no_match="INITIAL",
          position="70", asis_origin="FORM CHECK: mara-meins", tobe_element="ComponentBaseUnit"),
        C("T02", 15, "ITEM_CHECK", "부품 점검 결과", "CHAR", "16", "COMPARE_STATUS", status_ok_value="'OK'",
          position="80", asis_origin="FORM CHECK", tobe_element="ComponentCheckStatus"),
        C("T02", 16, "ITEM_CRIT", "결과 색상", "INT", "1", "CRITICALITY", crit_target="ITEM_CHECK", placement="HIDDEN",
          asis_origin="GT_ITEM-LIGHT", tobe_element="ComponentCheckCriticality"),
    ],
    "5-1_분기": [
        BR("T01", "HDR_STATUS", 1, 1, "ITEM_CNT", "EQ", "CONST", "0", "'NO_ITEMS'", desc="As-Is: 아이템 없음 → 노랑"),
        BR("T01", "HDR_STATUS", 2, 1, "ERR_CNT", "GT", "CONST", "0", "'CHECK_ITEMS'"),
        ELSE("T01", "HDR_STATUS", 3, "'OK'"),
        BR("T01", "HDR_CRIT", 1, 1, "HDR_STATUS", "EQ", "CONST", "'OK'", "3"),
        BR("T01", "HDR_CRIT", 2, 1, "HDR_STATUS", "EQ", "CONST", "'NO_ITEMS'", "2"),
        ELSE("T01", "HDR_CRIT", 3, "1"),
        BR("T02", "ITEM_CRIT", 1, 1, "ITEM_CHECK", "EQ", "CONST", "'OK'", "3"),
        BR("T02", "ITEM_CRIT", 2, 1, "ITEM_CHECK", "EQ", "CONST", "'UNIT_DIFF'", "2", desc="경고 (노랑)"),
        ELSE("T02", "ITEM_CRIT", 3, "1"),
    ],
    "5-2_비교규칙": [
        CM("CM01", 1, "COMP_TYPE", "NOT_INITIAL", "NONE", "-", "'COMP_NOT_FOUND'", desc="MARA 없음"),
        CM("CM02", 2, "COMP_DEL", "EQ", "CONST", "''", "'COMP_DELETED'"),
        CM("CM03", 3, "MENGE", "GT", "CONST", "0", "'QTY_ZERO'"),
        CM("CM04", 4, "MEINS", "EQ", "COLUMN", "COMP_BASE_UNIT", "'UNIT_DIFF'", sev="WARNING",
           desc="대체 단위 BOM 은 정상일 수 있음 → 경고 (ISS02)"),
    ],
    "6_선택필드": [
        dict(sf_id="SF01", asis_param="P_WERKS", asis_type="PARAMETER", table_id="T01", target_column="WERKS",
             input_kind="SINGLE", mandatory="Y", default="-", empty_meaning="-", value_mapping="-",
             value_help="I_PlantStdVH", check_rule="-", tobe_impl="MANDATORY_FILTER", removal_reason="-"),
        dict(sf_id="SF02", asis_param="S_MATNR", asis_type="SELECT_OPTIONS", table_id="T01", target_column="MATNR",
             input_kind="RANGE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="I_ProductStdVH", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF03", asis_param="S_STLAN", asis_type="SELECT_OPTIONS", table_id="T01", target_column="STLAN",
             input_kind="MULTI_VALUE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="-", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF04", asis_param="P_ERRONLY", asis_type="CHECKBOX", table_id="T01", target_column="HDR_STATUS",
             input_kind="SINGLE", mandatory="N", default="-", empty_meaning="NO_FILTER",
             value_mapping="'X' → HDR_STATUS EQ 'CHECK_ITEMS' / ' ' → 조건 없음", value_help="-", check_rule="-",
             tobe_impl="FILTER_FIELD", removal_reason="-"),
    ],
    "7_OP레이아웃": [
        dict(section_id="S01", table_id="T01", seq=1, section_type="HEADER_FIELD_GROUP", label="BOM", subtable="-"),
        dict(section_id="S02", table_id="T01", seq=2, section_type="SUBTABLE", label="부품", subtable="T02",
             desc="As-Is 더블클릭 팝업 → Object Page 섹션"),
    ],
    "11_테스트케이스": [
        dict(tc_id="TC01", targets="T01, T02, T01.MAKTX, T01.ITEM_CNT, T01.ERR_CNT, T01.HDR_STATUS, T01.HDR_CRIT, "
                                  "T02.COMP_TEXT, T02.COMP_TYPE, T02.COMP_BASE_UNIT, T02.ITEM_CHECK, T02.ITEM_CRIT",
             precondition="BOM B1 (자재 FG1, 부품 2건 모두 정상)", input="플랜트 1710",
             expected="B1: 부품 수 2, 점검 필요 0, OK·녹색. 부품 2행 OK·녹색, 부품 내역 표시",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC02", targets="CM01, T02.COMP_TYPE, T02.ITEM_CRIT, T01.ERR_CNT, T01.HDR_STATUS, T01.HDR_CRIT", precondition="부품 X99 (MARA 없음)", input="TC01",
             expected="X99 행 COMP_NOT_FOUND·빨강, 헤더 점검 필요 1·CHECK_ITEMS·빨강", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC03", targets="CM02, T02.COMP_DEL", precondition="부품 자재 삭제 표시", input="TC01",
             expected="COMP_DELETED·빨강", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC04", targets="CM03", precondition="부품 수량 0", input="TC01", expected="QTY_ZERO·빨강",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC05", targets="CM04, T02.ITEM_CRIT", precondition="부품 단위 KG, 기본단위 ST", input="TC01",
             expected="UNIT_DIFF·노랑, 헤더 CHECK_ITEMS (ISS02)", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC06", targets="T01.HDR_STATUS, T01.ITEM_CNT, T01.HDR_CRIT", precondition="BOM B2 유효 부품 없음",
             input="TC01", expected="부품 수 0, NO_ITEMS·노랑, 행 유지", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC07", targets="T02, T01.MAKTX, T02.COMP_TEXT", precondition="부품 내역 EN 만, 로그온 KO",
             input="TC01", expected="행 수 변화 없음, 내역 공백", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC08", targets="T02", precondition="부품 유효 시작 내일 / 유효 종료 어제 / 장비 BOM(E)",
             input="TC01", expected="세 행 모두 안 보임", test_method="E2E_SYSTEM"),
        dict(tc_id="TC09", targets="SF04", precondition="TC01 + TC02", input="점검 필요만 = 'X'",
             expected="CHECK_ITEMS 헤더만", test_method="MANUAL_UI"),
        dict(tc_id="TC10", targets="T01, T02", precondition="Z5U 실데이터", input="플랜트 1710",
             expected="생성 뷰 = 표준 뷰 직접 질의 (행 수·부품 수·점검 결과 대사)", test_method="E2E_SYSTEM"),
    ],
    "12_이슈결정": [
        dict(iss_id="ISS01", kind="DECISION", content="유효 종료일: As-Is 계산식 vs To-Be ValidityEndDate",
             related="S.DATUB, 3-1", status="CLOSED", resolution="표준 필드 사용. 실데이터 대사(TC10)로 확인", owner="박기준"),
        dict(iss_id="ISS02", kind="DECISION", content="UNIT_DIFF 를 오류로 볼지 경고로 볼지, 점검 필요 수에 넣을지",
             related="CM04, T01.ERR_CNT", status="CLOSED", resolution="경고(노랑). 점검 필요 수에는 포함 (As-Is 와 같음)",
             owner="박기준"),
        dict(iss_id="ISS03", kind="DECISION", content="To-Be 아이템 키에 대체 BOM 이 들어가 As-Is(STPO 키)와 grain 이 다름",
             related="T02", status="CLOSED", resolution="As-Is 도 STAS 조인으로 대체 BOM 별 행 → 같음. grain 에 STLAL 명시",
             owner="박기준"),
        dict(iss_id="ISS04", kind="DECISION", content="플랜트 수준 삭제 표시(MARC-LVORM) 점검 포함 여부",
             related="T02.COMP_DEL", status="CLOSED", resolution="이번 범위 제외 (As-Is 에도 없음). 개선 요청으로 등록",
             owner="박기준"),
    ],
    "13_변경이력": [
        dict(version="0.1", date="2026-12-19", author="박기준", sheets="전체", content="초안 (검사 FAIL 10건)"),
        dict(version="1.0", date="2026-12-19", author="박기준", sheets="2-1, 4, 4-1, 5, 5-1, 5-2, 6, 11, 12",
             content="검사 지적 13건 반영 + 재검사 TC02 3건 (08_H5_신규설계서.md)"),
        dict(version="1.1", date="2026-12-19", author="박기준", sheets="5",
             content="T02.STLKN·STPOZ 타입 CHAR → NUMC (배포 후 왕복 검증 RT14)"),
    ],
}


def draft_v01():
    """작성자 초안 v0.1: 실무에서 흔한 실수 10건. 검사기가 몇 건을 잡는지 확인용."""
    d = copy.deepcopy(DATA)
    ov = dict(OVERVIEW, version="0.1")
    col = {(c["table_id"], c["column"]): c for c in d["5_컬럼"]}
    # 1 헤더 내역 경로에 언어 조건 누락
    d["4-1_경로조건"] = [x for x in d["4-1_경로조건"] if not (x["path_id"] == "_HdrText" and x["seq"] == 2)]
    # 2 HDR_STATUS 에 ELSE 없음
    d["5-1_분기"] = [x for x in d["5-1_분기"] if not (x["column"] == "HDR_STATUS" and x["cond_column"] == "ELSE")]
    # 3 LOOKUP 미일치 처리 누락
    col[("T02", "COMP_TYPE")].pop("no_match")
    # 4 애매한 표현
    col[("T02", "COMP_DEL")]["desc"] = "플랜트 삭제 표시 포함 여부는 추후 협의"
    # 5 부품 행에 헤더 자재를 BOM 번호만으로 가져옴 (MAST 는 BOM 번호당 여러 행: 자재·플랜트·용도)
    d["4_경로"].append(PATH("_Link", "S", "L", "N:1", "FULL_KEY", asis="SELECT_JOIN", desc="헤더 자재"))
    d["4-1_경로조건"] += [PC("_Link", 1, "L.STLNR", "FIELD", "S.STLNR"), PC("_Link", 2, "L.STLAL", "FIELD", "S.STLAL")]
    d["5_컬럼"].append(C("T02", 17, "HDR_MATNR", "상위 자재", "CHAR", "40", "LOOKUP", source="_Link.MATNR",
                       no_match="NOT_POSSIBLE", position="5", asis_origin="GT_ITEM-MATNR", tobe_element="HeaderMaterial"))
    # 6 CM03 테스트 케이스 없음
    d["11_테스트케이스"] = [x for x in d["11_테스트케이스"] if x["tc_id"] != "TC04"]
    # 7 열린 이슈
    d["12_이슈결정"][1] = dict(d["12_이슈결정"][1], status="OPEN", resolution="-")
    # 8 MARA-LVORM 필드매핑 누락
    d["2-1_필드매핑"] = [x for x in d["2-1_필드매핑"] if not (x["alias"] == "M" and x["asis_field"] == "LVORM")]
    # 9 집계 0건 값 누락
    col[("T01", "ERR_CNT")].pop("agg_empty_value")
    # 10 체크박스 값 매핑 누락
    d["6_선택필드"][3] = dict(d["6_선택필드"][3], value_mapping="-")
    d["13_변경이력"] = d["13_변경이력"][:1]
    return ov, d
