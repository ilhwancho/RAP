"""RAP 전환 설계서 엑셀 템플릿 생성.

  python tools/spec-check/build_template.py                 # 예시 포함 (파란 글씨 행)
  python tools/spec-check/build_template.py --blank out.xlsx  # 예시 없는 빈 양식
"""
import argparse
import os
import sys

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import CODES, DATA_ROW, HEADER_ROW, KEY_ROW, OVERVIEW, RULES, SHEETS, BANNED_WORDS  # noqa: E402

DEFAULT_OUT = os.path.join(os.path.dirname(__file__), "..", "..", "templates", "rap-migration-spec",
                           "RAP_전환_설계서_템플릿.xlsx")

HDR_FILL = PatternFill("solid", fgColor="1F4E78")
KEY_FILL = PatternFill("solid", fgColor="DDEBF7")
IN_FILL = PatternFill("solid", fgColor="FFF2CC")
HDR_FONT = Font(bold=True, color="FFFFFF")
KEY_FONT = Font(color="1F4E78", size=8)
EX_FONT = Font(color="0000FF")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
INPUT_ROWS = 60

# ---------------------------------------------------------------- 작성 예시: 판매오더 아이템 ALV 리포트
EXAMPLE_OVERVIEW = {
    "program_id": "ZSD_ORDER_LIST", "tcode": "ZSD01", "program_type": "REPORT_ALV", "process_type": "READ_ONLY",
    "summary": "영업 담당자가 판매조직·기간별 판매오더 아이템을 조회하고 거부 여부와 단가를 확인한다.",
    "tobe_bo_type": "QUERY_ONLY_CDS", "draft": "N", "tobe_package": "ZCIH_SD_ORDER_LIST",
    "tobe_main_cds": "ZC_CIH_SOITEMLIST", "tobe_service_def": "ZUI_CIH_SOITEMLIST",
    "tobe_binding": "ZUI_CIH_SOITEMLIST_O4",
    "data_volume": "1회 최대 5,000행 (판매조직·생성일 필수). VBAK 약 200만, VBAP 약 900만",
    "author": "홍길동", "reviewer": "김검토", "version": "1.0",
}

EXAMPLE = {
    "2_소스객체": [
        dict(alias="H", object_name="VBAK", object_type="TABLE", usage="READ", cloud_status="NOT_RELEASED",
             tobe_object="I_SalesOrder", tobe_status="RELEASED", desc="판매오더 헤더"),
        dict(alias="I", object_name="VBAP", object_type="TABLE", usage="READ", cloud_status="NOT_RELEASED",
             tobe_object="I_SalesOrderItem", tobe_status="RELEASED", desc="판매오더 아이템"),
        dict(alias="C", object_name="KNA1", object_type="TABLE", usage="READ", cloud_status="NOT_RELEASED",
             tobe_object="I_Customer", tobe_status="RELEASED", desc="고객 마스터"),
        dict(alias="T", object_name="MAKT", object_type="TABLE", usage="READ", cloud_status="NOT_RELEASED",
             tobe_object="I_ProductText", tobe_status="RELEASED", desc="자재 내역"),
    ],
    "2-1_필드매핑": [
        dict(alias="H", asis_field="VBELN", asis_type="VBELN_VA", tobe_field="SalesOrder", conversion="NONE"),
        dict(alias="H", asis_field="ERDAT", asis_type="ERDAT", tobe_field="CreationDate", conversion="NONE"),
        dict(alias="H", asis_field="VKORG", asis_type="VKORG", tobe_field="SalesOrganization", conversion="NONE"),
        dict(alias="H", asis_field="AUART", asis_type="AUART", tobe_field="SalesOrderType", conversion="NONE"),
        dict(alias="H", asis_field="KUNNR", asis_type="KUNAG", tobe_field="SoldToParty", conversion="NONE"),
        dict(alias="I", asis_field="VBELN", asis_type="VBELN_VA", tobe_field="SalesOrder", conversion="NONE"),
        dict(alias="I", asis_field="POSNR", asis_type="POSNR_VA", tobe_field="SalesOrderItem", conversion="NONE"),
        dict(alias="I", asis_field="MATNR", asis_type="MATNR", tobe_field="Product", conversion="NONE",
             desc="Material 대신 Product 사용"),
        dict(alias="I", asis_field="KWMENG", asis_type="KWMENG", tobe_field="OrderQuantity", conversion="NONE"),
        dict(alias="I", asis_field="VRKME", asis_type="VRKME", tobe_field="OrderQuantityUnit", conversion="NONE"),
        dict(alias="I", asis_field="NETWR", asis_type="NETWR_AP", tobe_field="NetAmount", conversion="NONE"),
        dict(alias="I", asis_field="WAERK", asis_type="WAERK", tobe_field="TransactionCurrency", conversion="NONE"),
        dict(alias="I", asis_field="ABGRU", asis_type="ABGRU_VA", tobe_field="SalesDocumentRjcnReason", conversion="NONE"),
        dict(alias="C", asis_field="KUNNR", asis_type="KUNNR", tobe_field="Customer", conversion="NONE"),
        dict(alias="C", asis_field="NAME1", asis_type="NAME1_GP", tobe_field="CustomerName", conversion="OTHER",
             conversion_rule="CustomerName 은 KNA1-NAMECOMBINED 앞 80자. NAME1 과 다를 수 있음 (ISS02 결정)"),
        dict(alias="T", asis_field="MATNR", asis_type="MATNR", tobe_field="Product", conversion="NONE"),
        dict(alias="T", asis_field="SPRAS", asis_type="SPRAS", tobe_field="Language", conversion="NONE"),
        dict(alias="T", asis_field="MAKTX", asis_type="MAKTX", tobe_field="ProductName", conversion="NONE"),
    ],
    "3_선택조건": [
        dict(no=1, name="S_VBELN", sel_type="SELECT_OPTIONS", ref_field="H.VBELN", label="판매오더", mandatory="N",
             default="-", selopt_restrict="FULL", radio_group="-", check_rule="-", tobe_impl="FILTER_FIELD",
             tobe_element="SalesOrder", removal_reason="-"),
        dict(no=2, name="S_ERDAT", sel_type="SELECT_OPTIONS", ref_field="H.ERDAT", label="생성일", mandatory="Y",
             default="$SY.DATUM - 30 ~ $SY.DATUM", selopt_restrict="FULL", radio_group="-", check_rule="BR01",
             tobe_impl="MANDATORY_FILTER", tobe_element="CreationDate", removal_reason="-"),
        dict(no=3, name="P_VKORG", sel_type="PARAMETER", ref_field="H.VKORG", label="판매조직", mandatory="Y",
             default="-", selopt_restrict="-", radio_group="-", check_rule="BR02", tobe_impl="MANDATORY_FILTER",
             tobe_element="SalesOrganization", removal_reason="-"),
        dict(no=4, name="S_AUART", sel_type="SELECT_OPTIONS", ref_field="H.AUART", label="오더유형", mandatory="N",
             default="-", selopt_restrict="NO_INTERVALS", radio_group="-", check_rule="-", tobe_impl="FILTER_FIELD",
             tobe_element="SalesOrderType", removal_reason="-"),
        dict(no=5, name="P_EXREJ", sel_type="CHECKBOX", ref_field="XFELD", label="거부 품목 제외", mandatory="N",
             default="'X'", selopt_restrict="-", radio_group="-", check_rule="-", tobe_impl="UI_DEFAULT",
             tobe_element="ItemStatus", removal_reason="-",
             desc="To-Be: ItemStatus 필터 기본값 OPEN (@Consumption.filter.defaultValue)"),
    ],
    "4_데이터흐름": [
        dict(step_id="DS01", step_type="READ", left_input="H", right_input="-", join_type="-", cardinality="-",
             grain="H.VBELN", no_match_handling="-", asis_method="SELECT", fae_empty_handling="-", dedup_keys="-",
             tobe_impl="CDS_SELECT", desc="선택조건으로 판매오더 헤더 조회"),
        dict(step_id="DS02", step_type="JOIN", left_input="DS01", right_input="I", join_type="INNER",
             cardinality="1:N", grain="H.VBELN, I.POSNR", no_match_handling="-", asis_method="SELECT_JOIN",
             fae_empty_handling="-", dedup_keys="-", tobe_impl="CDS_JOIN",
             desc="헤더-아이템 조인. 아이템 없는 오더는 제외. To-Be 는 I_SalesOrderItem 기준 + _SalesOrder"),
        dict(step_id="DS03", step_type="JOIN", left_input="DS02", right_input="C", join_type="LEFT_OUTER",
             cardinality="N:1", grain="H.VBELN, I.POSNR",
             no_match_handling="C.NAME1 NULL → 출력 NAME1 은 DR01 에서 '(미등록)'", asis_method="FOR_ALL_ENTRIES",
             fae_empty_handling="SKIP_SELECT", dedup_keys="-", tobe_impl="CDS_ASSOCIATION",
             desc="판매처 고객명. As-Is 는 LT_ITEM IS NOT INITIAL 체크 후 FAE + READ TABLE"),
        dict(step_id="DS04", step_type="JOIN", left_input="DS03", right_input="T", join_type="LEFT_OUTER",
             cardinality="N:1", grain="H.VBELN, I.POSNR", no_match_handling="T.MAKTX NULL → 공백 출력",
             asis_method="LOOP_READ_TABLE", fae_empty_handling="-", dedup_keys="-", tobe_impl="CDS_ASSOCIATION",
             desc="로그온 언어 자재내역. 언어 조건으로 N:1 보장"),
    ],
    "4-1_조인조건": [
        dict(step_id="DS02", seq=1, left_field="I.VBELN", operator="EQ", right_type="FIELD", right_value="H.VBELN"),
        dict(step_id="DS03", seq=1, left_field="C.KUNNR", operator="EQ", right_type="FIELD", right_value="H.KUNNR"),
        dict(step_id="DS04", seq=1, left_field="T.MATNR", operator="EQ", right_type="FIELD", right_value="I.MATNR"),
        dict(step_id="DS04", seq=2, left_field="T.SPRAS", operator="EQ", right_type="SYSTEM", right_value="$SY.LANGU",
             desc="빠지면 언어 수만큼 행 중복"),
    ],
    "4-2_필터조건": [
        dict(step_id="DS01", group=1, seq=1, field="H.VBELN", operator="IN_SELOPT", value_type="PARAM",
             value1="$P.S_VBELN", value2="-", apply_when="ALWAYS", empty_param_handling="IGNORE_CONDITION", position="-"),
        dict(step_id="DS01", group=1, seq=2, field="H.ERDAT", operator="IN_SELOPT", value_type="PARAM",
             value1="$P.S_ERDAT", value2="-", apply_when="ALWAYS", empty_param_handling="ERROR", position="-"),
        dict(step_id="DS01", group=1, seq=3, field="H.VKORG", operator="EQ", value_type="PARAM",
             value1="$P.P_VKORG", value2="-", apply_when="ALWAYS", empty_param_handling="ERROR", position="-"),
        dict(step_id="DS01", group=1, seq=4, field="H.AUART", operator="IN_SELOPT", value_type="PARAM",
             value1="$P.S_AUART", value2="-", apply_when="ALWAYS", empty_param_handling="IGNORE_CONDITION", position="-"),
        dict(step_id="DS02", group=1, seq=1, field="I.ABGRU", operator="IS_INITIAL", value_type="NONE",
             value1="-", value2="-", apply_when="$P.P_EXREJ = 'X'", empty_param_handling="-",
             position="WHERE", desc="거부 품목 제외 체크 시에만"),
    ],
    "5_출력": [
        dict(output_id="O01", output_type="ALV_GRID", final_step="DS04", grain="H.VBELN, I.POSNR",
             sort="H.VBELN ASC, I.POSNR ASC", layout_variant="Y", tobe_ui="LIST_REPORT",
             tobe_cds="ZC_CIH_SOITEMLIST", desc="판매오더 아이템 목록"),
    ],
    "5-1_출력필드": [
        dict(output_id="O01", seq=1, field_name="VBELN", label="판매오더", data_type="CHAR", length="10",
             source_type="DIRECT", source="H.VBELN", ref_field="-", key_flag="Y", visible="Y", alv_feature="HOTSPOT",
             feature_action="BR03", tobe_element="SalesOrder", tobe_position="10", tobe_filter="Y"),
        dict(output_id="O01", seq=2, field_name="POSNR", label="품목", data_type="NUMC", length="6",
             source_type="DIRECT", source="I.POSNR", ref_field="-", key_flag="Y", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="SalesOrderItem", tobe_position="20", tobe_filter="N"),
        dict(output_id="O01", seq=3, field_name="ERDAT", label="생성일", data_type="DATS", length="8",
             source_type="DIRECT", source="H.ERDAT", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="CreationDate", tobe_position="30", tobe_filter="Y"),
        dict(output_id="O01", seq=4, field_name="AUART", label="오더유형", data_type="CHAR", length="4",
             source_type="DIRECT", source="H.AUART", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="SalesOrderType", tobe_position="40", tobe_filter="Y"),
        dict(output_id="O01", seq=5, field_name="KUNNR", label="판매처", data_type="CHAR", length="10",
             source_type="DIRECT", source="H.KUNNR", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="SoldToParty", tobe_position="50", tobe_filter="N"),
        dict(output_id="O01", seq=6, field_name="NAME1", label="판매처명", data_type="CHAR", length="80",
             source_type="DERIVED", source="DR01", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="CustomerName", tobe_position="60", tobe_filter="N"),
        dict(output_id="O01", seq=7, field_name="MATNR", label="자재", data_type="CHAR", length="40",
             source_type="DIRECT", source="I.MATNR", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="Product", tobe_position="70", tobe_filter="N"),
        dict(output_id="O01", seq=8, field_name="MAKTX", label="자재내역", data_type="CHAR", length="40",
             source_type="DIRECT", source="T.MAKTX", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="ProductName", tobe_position="80", tobe_filter="N"),
        dict(output_id="O01", seq=9, field_name="KWMENG", label="수량", data_type="QUAN", length="15,3",
             source_type="DIRECT", source="I.KWMENG", ref_field="VRKME", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="OrderQuantity", tobe_position="90", tobe_filter="N"),
        dict(output_id="O01", seq=10, field_name="VRKME", label="단위", data_type="UNIT", length="3",
             source_type="DIRECT", source="I.VRKME", ref_field="-", key_flag="N", visible="N", alv_feature="NONE",
             feature_action="-", tobe_element="OrderQuantityUnit", tobe_position="-", tobe_filter="N"),
        dict(output_id="O01", seq=11, field_name="NETWR", label="순금액", data_type="CURR", length="15,2",
             source_type="DIRECT", source="I.NETWR", ref_field="WAERK", key_flag="N", visible="Y", alv_feature="SUM",
             feature_action="-", tobe_element="NetAmount", tobe_position="110", tobe_filter="N"),
        dict(output_id="O01", seq=12, field_name="WAERK", label="통화", data_type="CUKY", length="5",
             source_type="DIRECT", source="I.WAERK", ref_field="-", key_flag="N", visible="N", alv_feature="NONE",
             feature_action="-", tobe_element="TransactionCurrency", tobe_position="-", tobe_filter="N"),
        dict(output_id="O01", seq=13, field_name="UNIT_PRICE", label="단가", data_type="CURR", length="15,2",
             source_type="DERIVED", source="DR03", ref_field="WAERK", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="NetPricePerUnit", tobe_position="120", tobe_filter="N"),
        dict(output_id="O01", seq=14, field_name="ITEM_STATUS", label="품목상태", data_type="CHAR", length="10",
             source_type="DERIVED", source="DR02", ref_field="-", key_flag="N", visible="Y", alv_feature="NONE",
             feature_action="-", tobe_element="ItemStatus", tobe_position="130", tobe_filter="Y"),
    ],
    "6_파생규칙": [
        dict(dr_id="DR01", target_field="NAME1", rule_type="CASE", inputs="C.NAME1", expression="CASE → 6-1",
             result_type="CHAR(80)", null_handling="고객 마스터 미일치(NULL) → '(미등록)'", zero_div_handling="-",
             rounding="-", conv_params="-", tobe_impl="CDS_CASE", tobe_class="-"),
        dict(dr_id="DR02", target_field="ITEM_STATUS", rule_type="CASE", inputs="I.ABGRU", expression="CASE → 6-1",
             result_type="CHAR(10)", null_handling="INNER 조인 필드라 NULL 없음. 초기값 = OPEN", zero_div_handling="-",
             rounding="-", conv_params="-", tobe_impl="CDS_CASE", tobe_class="-"),
        dict(dr_id="DR03", target_field="UNIT_PRICE", rule_type="ARITHMETIC", inputs="I.NETWR, I.KWMENG",
             expression="I.NETWR / I.KWMENG", result_type="CURR(15,2)", null_handling="INNER 조인 필드라 NULL 없음",
             zero_div_handling="I.KWMENG = 0 이면 0", rounding="ROUND_HALF_UP", conv_params="-",
             tobe_impl="CDS_EXPRESSION", tobe_class="-",
             desc="To-Be: case when OrderQuantity = 0 then 0 else division(NetAmount, OrderQuantity, 2)"),
    ],
    "6-1_분기조건": [
        dict(dr_id="DR01", branch=1, cond_seq=1, field="C.NAME1", operator="IS_NULL", value_type="NONE",
             value1="-", value2="-", result="'(미등록)'"),
        dict(dr_id="DR01", branch=2, cond_seq=1, field="ELSE", operator="-", value_type="-",
             value1="-", value2="-", result="C.NAME1"),
        dict(dr_id="DR02", branch=1, cond_seq=1, field="I.ABGRU", operator="IS_INITIAL", value_type="NONE",
             value1="-", value2="-", result="'OPEN'"),
        dict(dr_id="DR02", branch=2, cond_seq=1, field="ELSE", operator="-", value_type="-",
             value1="-", value2="-", result="'REJECTED'"),
    ],
    "7_업무규칙": [
        dict(br_id="BR01", rule_type="INPUT_CHECK", asis_location="AT SELECTION-SCREEN ON S_ERDAT",
             target="$P.S_ERDAT", trigger="SELECTION_SCREEN", trigger_fields="-",
             condition="$P.S_ERDAT 의 HIGH - LOW > 92", outcome="에러 메시지 후 재입력", message_id="M01",
             dr_ref="-", tobe_impl="REMOVED", tobe_name="-", desc="ISS01 결정으로 제거"),
        dict(br_id="BR02", rule_type="AUTHORIZATION", asis_location="AT SELECTION-SCREEN",
             target="$P.P_VKORG", trigger="SELECTION_SCREEN", trigger_fields="-",
             condition="AUTHORITY-CHECK V_VBAK_VKO VKORG = $P.P_VKORG ACTVT = 03 실패",
             outcome="에러 메시지, 조회 중단", message_id="M02", dr_ref="-", tobe_impl="DCL",
             tobe_name="ZC_CIH_SOITEMLIST", desc="I_SalesOrderItem DCL 상속 (inheriting conditions). 권한 없는 행은 안 보임"),
        dict(br_id="BR03", rule_type="NAVIGATION", asis_location="FORM USER_COMMAND (&IC1)",
             target="VBELN", trigger="USER_ACTION", trigger_fields="-", condition="ALWAYS",
             outcome="SET PARAMETER ID 'AUN' 후 CALL TRANSACTION VA03", message_id="-", dr_ref="-",
             tobe_impl="UI_ANNOTATION", tobe_name="@Consumption.semanticObject: 'SalesOrder'"),
    ],
    "9_메시지": [
        dict(msg_id="M01", msg_class="ZSD", msg_no="001", msg_type="E", text="조회 기간은 &1 일을 넘을 수 없습니다",
             var1="'92'", var2="-", var3="-", var4="-", tobe_handling="NOT_USED", desc="BR01 제거 (ISS01)"),
        dict(msg_id="M02", msg_class="ZSD", msg_no="002", msg_type="E", text="판매조직 &1 의 조회 권한이 없습니다",
             var1="$P.P_VKORG", var2="-", var3="-", var4="-", tobe_handling="NOT_USED",
             desc="DCL 은 메시지 없이 행을 숨김"),
    ],
    "10_테스트케이스": [
        dict(tc_id="TC01", targets="DS02, DR01, DR02, DR03",
             precondition="오더 1000001 (판매처 100 존재), 아이템 10: ABGRU 공백, NETWR 1000, KWMENG 3 / 아이템 20: ABGRU '02'",
             input="S_ERDAT 2026-11-01~2026-11-30, P_VKORG 1010, P_EXREJ 공백",
             expected="2행. 10: ITEM_STATUS OPEN, UNIT_PRICE 333.33 / 20: REJECTED. NAME1 = 고객명",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC02", targets="DS02, DR02", precondition="TC01 과 같음",
             input="TC01 + P_EXREJ 'X'", expected="1행 (아이템 10 만)", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC03", targets="DS03, DR01", precondition="오더 1000002 판매처 999 (KNA1 없음)",
             input="S_VBELN 1000002, 나머지 TC01", expected="1행 유지, NAME1 '(미등록)'",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC04", targets="DS04", precondition="자재 M-01 은 EN 내역만 존재, 로그온 언어 KO",
             input="TC01", expected="행 수 변화 없음, MAKTX 공백", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC05", targets="DR03", precondition="아이템 KWMENG 0, NETWR 0",
             input="TC01", expected="UNIT_PRICE 0, 덤프 없음", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC06", targets="BR01", precondition="TC01", input="S_ERDAT 2026-01-01~2026-11-30 (334일)",
             expected="As-Is: M01 에러 / To-Be: 조회됨, 응답 3초 이내", test_method="ODATA_CALL"),
        dict(tc_id="TC07", targets="BR02", precondition="사용자에게 판매조직 1010 권한 없음",
             input="P_VKORG 1010", expected="As-Is: M02 에러 / To-Be: 0행", test_method="MANUAL_UI"),
        dict(tc_id="TC08", targets="BR03", precondition="TC01", input="판매오더 1000001 클릭",
             expected="판매오더 조회 앱으로 이동, 1000001 표시", test_method="MANUAL_UI"),
    ],
    "11_이슈결정": [
        dict(iss_id="ISS01", kind="DECISION", content="생성일 92일 제한(BR01)을 To-Be 에 유지할지",
             related="BR01, M01", status="CLOSED",
             resolution="제거. 판매조직·생성일 필수 필터로 충분 (TC06 성능 확인)", owner="홍길동"),
        dict(iss_id="ISS02", kind="DECISION", content="고객명: KNA1-NAME1 대신 I_Customer-CustomerName 사용 가능 여부",
             related="DR01", status="CLOSED", resolution="현업 확인 완료. CustomerName(80자) 사용", owner="홍길동"),
    ],
    "12_변경이력": [
        dict(version="1.0", date="2026-12-11", author="홍길동", sheets="전체", content="최초 작성"),
    ],
}


def code_list(name):
    return [c for c, _ in CODES[name]]


def add_dv(ws, rng, values):
    formula = '"' + ",".join(values) + '"'
    if len(formula) > 255:
        raise ValueError(f"dropdown too long: {values}")
    dv = DataValidation(type="list", formula1=formula, allow_blank=True)
    dv.add(rng)
    ws.add_data_validation(dv)


def build_guide(wb):
    ws = wb.active
    ws.title = "0_작성가이드"
    rows = [
        ("Classic ABAP → RAP 전환 설계서 작성 가이드", None),
        ("이 설계서는 tools/spec-check/check_spec.py 로 검사한다. ERROR 가 하나라도 있으면 FAIL → 개발 착수 불가.", None),
        (None, None),
        ("구분", "규칙"),
        ("노란 칸", "입력 영역. 드롭다운 칸은 목록 값만 사용"),
        ("파란 글씨 행", "작성 예시 (ZSD_ORDER_LIST 판매오더 아이템 ALV). 실제 작성 시 삭제"),
        ("5행 (연한 파랑)", "검사기가 읽는 컬럼 키. 수정·삭제 금지. 컬럼 순서는 바꿔도 됨"),
        ("헤더 *", "항상 필수. 해당 없음이 허용되는 칸만 '-' 입력 가능"),
        ("헤더 ◇", "조건부 필수 (헤더 메모 참조). 조건에 해당하지 않으면 '-'"),
        ("빈 칸 vs '-'", "빈 칸 = 안 씀 (필수면 FAIL), '-' = 해당 없음을 명시"),
        ("필드 참조", "항상 별칭.필드 (예: H.VBELN). 별칭은 2_소스객체 에 정의. 테이블명.필드 금지"),
        ("파라미터 참조", "$P.이름 (예: $P.S_ERDAT). 3_선택조건 에 정의"),
        ("시스템 필드", "$SY.DATUM / $SY.UZEIT / $SY.UNAME / $SY.LANGU / $SY.MANDT / $SY.TZONE"),
        ("규칙 참조", "DRxx(파생규칙) BRxx(업무규칙) Mxx(메시지) DSxx(데이터흐름 단계) WRxx(DB변경) ISSxx(이슈)"),
        ("집계 결과 참조", "DSxx.결과필드명 (4-3 의 결과 필드명)"),
        ("리터럴", "작은따옴표: 'X', '(미등록)'. 숫자는 그대로: 0, 92"),
        ("식 작성", "말로 쓰지 말고 참조와 연산자로. 예) I.NETWR / I.KWMENG, $P.P_EXREJ = 'X'"),
        ("금지 표현", ", ".join(BANNED_WORDS) + " → 결정되지 않은 내용은 11_이슈결정 에 OPEN 으로 등록 (OPEN 이 있으면 FAIL)"),
        ("데이터 흐름 작성법", "출력 테이블을 만드는 과정을 READ → JOIN → FILTER → AGGREGATE 단계로 쪼갠다. "
                         "LOOP + READ TABLE, FOR ALL ENTRIES, SELECT SINGLE in LOOP 도 모두 JOIN 한 단계로 표현하고 As-Is 구현에 방식을 적는다. "
                         "LOOP 안 DELETE/CHECK 는 FILTER 단계, COLLECT 는 AGGREGATE 단계"),
        ("grain", "단계 결과 1행이 무엇인지 (유일 키). 1:N 조인은 오른쪽 키가 추가되고 N:1·1:1 조인은 그대로여야 함"),
        ("카디널리티", "왼쪽:오른쪽. 텍스트 테이블은 언어 조건까지 넣어야 N:1"),
        (None, None),
        ("검증 규칙 ID", "내용"),
    ]
    rows += [(k, v) for k, v in RULES.items()]
    rows += [(None, None), ("코드표", "의미")]
    for name, items in CODES.items():
        rows.append((f"[{name}]", None))
        rows += [(f"  {c}", m) for c, m in items]
    for r, (a, b) in enumerate(rows, 1):
        ws.cell(r, 1, a)
        ws.cell(r, 2, b)
        if a in ("구분", "검증 규칙 ID", "코드표"):
            for c in (1, 2):
                ws.cell(r, c).fill = HDR_FILL
                ws.cell(r, c).font = HDR_FONT
        elif a and a.startswith("["):
            ws.cell(r, 1).font = Font(bold=True, color="1F4E78")
        ws.cell(r, 2).alignment = WRAP
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].font = Font(color="C00000", bold=True)
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 110


def build_overview(wb, example):
    ws = wb.create_sheet("1_개요")
    ws["A1"] = "1. 개요"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "프로그램 기본 정보와 To-Be 구현 유형"
    ws["A2"].font = Font(color="666666")
    for c, h in enumerate(["항목", "키", "값", "필수", "설명"], 1):
        x = ws.cell(HEADER_ROW, c, h)
        x.fill, x.font, x.border = HDR_FILL, HDR_FONT, BOX
    for c, h in enumerate(["label", "key", "value", "req", "note"], 1):
        x = ws.cell(KEY_ROW, c, h)
        x.fill, x.font, x.border = KEY_FILL, KEY_FONT, BOX
    for i, (key, label, req, codes, _pat, note) in enumerate(OVERVIEW):
        r = DATA_ROW + i
        ws.cell(r, 1, label)
        ws.cell(r, 2, key).font = KEY_FONT
        v = ws.cell(r, 3, example.get(key) if example else None)
        v.fill = IN_FILL
        if example:
            v.font = EX_FONT
        ws.cell(r, 4, "*" if req == "Y" else "")
        n = note + (f"  [{' / '.join(code_list(codes))}]" if codes else "")
        ws.cell(r, 5, n)
        for c in range(1, 6):
            ws.cell(r, c).border = BOX
            ws.cell(r, c).alignment = WRAP
        if codes:
            add_dv(ws, f"C{r}", code_list(codes))
    for c, w in zip("ABCDE", (18, 16, 50, 6, 60)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "A6"


def build_sheet(wb, spec, rows):
    ws = wb.create_sheet(spec["name"])
    ws["A1"] = spec["title"]
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = spec["desc"]
    ws["A2"].font = Font(color="666666")
    cols = spec["cols"]
    for ci, cdef in enumerate(cols, 1):
        mark = " *" if cdef.req == "Y" else (" ◇" if cdef.req == "C" else "")
        h = ws.cell(HEADER_ROW, ci, cdef.label + mark)
        h.fill, h.font, h.border = HDR_FILL, HDR_FONT, BOX
        h.alignment = Alignment(wrap_text=True, vertical="center")
        tip = []
        if cdef.note:
            tip.append(cdef.note)
        if cdef.codes:
            tip.append("값: " + ", ".join(code_list(cdef.codes)))
        if cdef.req == "Y" and not cdef.dash:
            tip.append("'-' 불가")
        if tip:
            h.comment = Comment("\n".join(tip), "spec")
        k = ws.cell(KEY_ROW, ci, cdef.key)
        k.fill, k.font, k.border = KEY_FILL, KEY_FONT, BOX
        ws.column_dimensions[get_column_letter(ci)].width = cdef.width
    last = DATA_ROW + max(INPUT_ROWS, len(rows) + 20) - 1
    for r in range(DATA_ROW, last + 1):
        for ci in range(1, len(cols) + 1):
            x = ws.cell(r, ci)
            x.fill, x.border, x.alignment = IN_FILL, BOX, WRAP
    for i, row in enumerate(rows):
        for ci, cdef in enumerate(cols, 1):
            v = row.get(cdef.key)
            if v is not None:
                x = ws.cell(DATA_ROW + i, ci, v)
                x.font = EX_FONT
    for ci, cdef in enumerate(cols, 1):
        if cdef.codes:
            vals = code_list(cdef.codes) + ([] if (cdef.req == "Y" and not cdef.dash) else ["-"])
            L = get_column_letter(ci)
            add_dv(ws, f"{L}{DATA_ROW}:{L}{last}", vals)
    ws.row_dimensions[HEADER_ROW].height = 30
    ws.freeze_panes = ws.cell(DATA_ROW, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT)
    ap.add_argument("--blank", action="store_true", help="작성 예시 없이")
    a = ap.parse_args()
    wb = Workbook()
    build_guide(wb)
    build_overview(wb, None if a.blank else EXAMPLE_OVERVIEW)
    for name, spec in SHEETS.items():
        build_sheet(wb, spec, [] if a.blank else EXAMPLE.get(name, []))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    wb.save(a.out)
    print("saved", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
