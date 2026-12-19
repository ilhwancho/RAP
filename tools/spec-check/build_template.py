"""RAP 전환 설계서(컬럼 중심) 엑셀 템플릿 생성.

  python tools/spec-check/build_template.py                   # 작성 예시 포함 (파란 글씨)
  python tools/spec-check/build_template.py --blank out.xlsx  # 빈 양식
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
from schema import (BANNED_WORDS, CODES, DATA_ROW, DERIVATION_REQUIRED, HEADER_ROW, KEY_ROW,  # noqa: E402
                    OVERVIEW, RULES, SHEETS)

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "templates",
                           "rap-migration-spec", "RAP_전환_설계서_템플릿.xlsx")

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

# ================================================================ 작성 예시
# ZSD_ORDER_LIST: 판매오더 아이템 ALV (+ 더블클릭 시 일정라인 팝업) → 조회 전용 CDS, List Report + Object Page
EXAMPLE_OVERVIEW = {
    "program_id": "ZSD_ORDER_LIST", "tcode": "ZSD01", "program_type": "REPORT_ALV", "process_type": "READ_ONLY",
    "summary": "영업 담당자가 판매조직·기간별 판매오더 아이템의 금액·단가·거부 여부·확정수량을 조회하고, 아이템별 일정라인을 확인한다.",
    "tobe_bo_type": "QUERY_ONLY_CDS", "draft": "N", "object_page": "Y", "tobe_package": "ZCIH_SD_ORDER_LIST",
    "tobe_service_def": "ZUI_CIH_SOITEMLIST", "tobe_binding": "ZUI_CIH_SOITEMLIST_O4",
    "data_volume": "1회 최대 5,000행 (판매조직·생성일 필수). VBAK 약 200만, VBAP 약 900만, VBEP 약 1,200만",
    "author": "홍길동", "reviewer": "김검토", "version": "1.0",
}


def C(table, seq, column, label, dtype, length, deriv, **kw):
    d = dict(table_id=table, seq=seq, column=column, label=label, data_type=dtype, length=length,
             derivation=deriv, key_flag=kw.pop("key", "N"), ref_column=kw.pop("ref", "-"),
             placement=kw.pop("placement", "SHOW"))
    d.update(kw)
    return d


EXAMPLE = {
    "2_소스객체": [
        dict(alias="I", object_name="VBAP", object_type="TABLE", usage="READ", key_fields="VBELN, POSNR",
             cloud_status="NOT_RELEASED", tobe_object="I_SalesOrderItem", tobe_status="RELEASED", desc="판매오더 아이템"),
        dict(alias="H", object_name="VBAK", object_type="TABLE", usage="READ", key_fields="VBELN",
             cloud_status="NOT_RELEASED", tobe_object="I_SalesOrder", tobe_status="RELEASED", desc="판매오더 헤더"),
        dict(alias="C", object_name="KNA1", object_type="TABLE", usage="READ", key_fields="KUNNR",
             cloud_status="NOT_RELEASED", tobe_object="I_Customer", tobe_status="RELEASED", desc="고객"),
        dict(alias="T", object_name="MAKT", object_type="TABLE", usage="READ", key_fields="MATNR, SPRAS",
             cloud_status="NOT_RELEASED", tobe_object="I_ProductText", tobe_status="RELEASED", desc="자재 내역"),
        dict(alias="E", object_name="VBEP", object_type="TABLE", usage="READ", key_fields="VBELN, POSNR, ETENR",
             cloud_status="NOT_RELEASED", tobe_object="I_SalesOrderScheduleLine", tobe_status="RELEASED", desc="일정라인"),
    ],
    "2-1_필드매핑": [
        dict(alias=a, asis_field=f, asis_type=t, tobe_field=tb, conversion="NONE", **kw) for a, f, t, tb, kw in [
            ("I", "VBELN", "VBELN_VA", "SalesOrder", {}),
            ("I", "POSNR", "POSNR_VA", "SalesOrderItem", {}),
            ("I", "MATNR", "MATNR", "Product", {"desc": "Material 대신 Product"}),
            ("I", "KWMENG", "KWMENG", "OrderQuantity", {}),
            ("I", "VRKME", "VRKME", "OrderQuantityUnit", {}),
            ("I", "NETWR", "NETWR_AP", "NetAmount", {}),
            ("I", "WAERK", "WAERK", "TransactionCurrency", {}),
            ("I", "ABGRU", "ABGRU_VA", "SalesDocumentRjcnReason", {}),
            ("H", "VBELN", "VBELN_VA", "SalesOrder", {}),
            ("H", "ERDAT", "ERDAT", "CreationDate", {}),
            ("H", "VKORG", "VKORG", "SalesOrganization", {}),
            ("H", "AUART", "AUART", "SalesOrderType", {}),
            ("H", "KUNNR", "KUNAG", "SoldToParty", {}),
            ("C", "KUNNR", "KUNNR", "Customer", {}),
            ("T", "MATNR", "MATNR", "Product", {}),
            ("T", "SPRAS", "SPRAS", "Language", {}),
            ("T", "MAKTX", "MAKTX", "ProductName", {}),
            ("E", "VBELN", "VBELN_VA", "SalesOrder", {}),
            ("E", "POSNR", "POSNR_VA", "SalesOrderItem", {}),
            ("E", "ETENR", "ETENR", "ScheduleLine", {}),
            ("E", "EDATU", "EDATU", "RequestedDeliveryDate", {}),
            ("E", "BMENG", "BMENG", "ConfdOrderQtyByMatlAvailCheck", {}),
            ("E", "VRKME", "VRKME", "OrderQuantityUnit", {}),
        ]
    ] + [
        dict(alias="C", asis_field="NAME1", asis_type="NAME1_GP", tobe_field="CustomerName", conversion="SEMANTIC",
             conversion_rule="CustomerName = KNA1-NAMECOMBINED 앞 80자. NAME1 과 다를 수 있음 (ISS02)"),
        dict(alias="H", asis_field="VBTYP", asis_type="VBTYPL", tobe_field="-", conversion="IMPLIED",
             conversion_rule="I_SalesOrder / I_SalesOrderItem 은 SDDocumentCategory = 'C' 로 이미 제한됨 → To-Be 에서 조건 불필요"),
    ],
    "3_테이블": [
        dict(table_id="T01", role="LR_MAIN", label="판매오더 아이템", base_alias="I", grain="I.VBELN, I.POSNR",
             parent_table="-", parent_link="-", sort="VBELN ASC, POSNR ASC", asis_location="GT_OUT (FORM GET_DATA)",
             tobe_entity="ZC_CIH_SOITEMLIST"),
        dict(table_id="T02", role="OP_SUBTABLE", label="일정라인", base_alias="E", grain="E.VBELN, E.POSNR, E.ETENR",
             parent_table="T01", parent_link="E.VBELN = VBELN, E.POSNR = POSNR", sort="ETENR ASC",
             asis_location="FORM SHOW_SCHEDULE (더블클릭 팝업 ALV)", tobe_entity="ZC_CIH_SOSCHEDLINE"),
    ],
    "3-1_행조건": [
        dict(table_id="T01", group=1, seq=1, field="_Header.VBTYP", operator="EQ", value_type="CONST", value1="'C'",
             value2="-", asis_location="FORM GET_DATA: SELECT ... WHERE vbak~vbtyp = 'C'",
             desc="To-Be 는 I_SalesOrderItem 자체 조건으로 충족 (2-1 참고)"),
    ],
    "4_경로": [
        dict(path_id="_Header", **{"from": "I"}, target_alias="H", cardinality="N:1", multi_match="FULL_KEY",
             pick_order="-", unique_reason="-", asis_method="SELECT_JOIN", fae_empty="-", tobe_impl="CDS_ASSOCIATION",
             desc="I_SalesOrderItem._SalesOrder"),
        dict(path_id="_Customer", **{"from": "_Header"}, target_alias="C", cardinality="N:1", multi_match="FULL_KEY",
             pick_order="-", unique_reason="-", asis_method="FOR_ALL_ENTRIES", fae_empty="SKIP_SELECT",
             tobe_impl="CDS_ASSOCIATION", desc="As-Is: GT_OUT IS NOT INITIAL 체크 후 FAE + READ TABLE"),
        dict(path_id="_ProductText", **{"from": "I"}, target_alias="T", cardinality="N:1", multi_match="FULL_KEY",
             pick_order="-", unique_reason="-", asis_method="LOOP_READ_TABLE", fae_empty="-",
             tobe_impl="CDS_ASSOCIATION", desc="언어 조건으로 1건"),
        dict(path_id="_ScheduleLines", **{"from": "I"}, target_alias="E", cardinality="1:N", multi_match="-",
             pick_order="-", unique_reason="-", asis_method="SELECT_IN_LOOP", fae_empty="-",
             tobe_impl="CDS_ASSOCIATION", desc="확정수량 합계용"),
    ],
    "4-1_경로조건": [
        dict(path_id="_Header", seq=1, target_field="H.VBELN", operator="EQ", source_type="FIELD", source_value="I.VBELN"),
        dict(path_id="_Customer", seq=1, target_field="C.KUNNR", operator="EQ", source_type="FIELD", source_value="_Header.KUNNR"),
        dict(path_id="_ProductText", seq=1, target_field="T.MATNR", operator="EQ", source_type="FIELD", source_value="I.MATNR"),
        dict(path_id="_ProductText", seq=2, target_field="T.SPRAS", operator="EQ", source_type="SYSTEM",
             source_value="$SY.LANGU", desc="빠지면 언어 수만큼 행 중복 (PATH03)"),
        dict(path_id="_ScheduleLines", seq=1, target_field="E.VBELN", operator="EQ", source_type="FIELD", source_value="I.VBELN"),
        dict(path_id="_ScheduleLines", seq=2, target_field="E.POSNR", operator="EQ", source_type="FIELD", source_value="I.POSNR"),
    ],
    "5_컬럼": [
        C("T01", 1, "VBELN", "판매오더", "CHAR", "10", "DIRECT", source="I.VBELN", key="Y", placement="SHOW_AND_OP",
          position="10", op_section="S01", action="BR03", asis_origin="GT_OUT-VBELN (핫스팟)", tobe_element="SalesOrder"),
        C("T01", 2, "POSNR", "품목", "NUMC", "6", "DIRECT", source="I.POSNR", key="Y", placement="SHOW_AND_OP",
          position="20", op_section="S01", asis_origin="GT_OUT-POSNR", tobe_element="SalesOrderItem"),
        C("T01", 3, "ERDAT", "생성일", "DATS", "8", "LOOKUP", source="_Header.ERDAT", no_match="NOT_POSSIBLE",
          position="30", asis_origin="GT_OUT-ERDAT", tobe_element="CreationDate"),
        C("T01", 4, "AUART", "오더유형", "CHAR", "4", "LOOKUP", source="_Header.AUART", no_match="NOT_POSSIBLE",
          position="40", asis_origin="GT_OUT-AUART", tobe_element="SalesOrderType"),
        C("T01", 5, "VKORG", "판매조직", "CHAR", "4", "LOOKUP", source="_Header.VKORG", no_match="NOT_POSSIBLE",
          placement="HIDDEN", asis_origin="P_VKORG 조건용 (출력 안 함)", tobe_element="SalesOrganization"),
        C("T01", 6, "KUNNR", "판매처", "CHAR", "10", "LOOKUP", source="_Header.KUNNR", no_match="NOT_POSSIBLE",
          position="50", asis_origin="GT_OUT-KUNNR", tobe_element="SoldToParty"),
        C("T01", 7, "NAME1", "판매처명", "CHAR", "80", "LOOKUP", source="_Customer.NAME1", no_match="LITERAL",
          no_match_value="'(미등록)'", placement="SHOW_AND_OP", position="60", op_section="S01",
          asis_origin="FORM GET_CUSTOMER: READ TABLE 실패 시 '(미등록)'", tobe_element="CustomerName",
          desc="To-Be: coalesce(_Customer.CustomerName, '(미등록)')"),
        C("T01", 8, "MATNR", "자재", "CHAR", "40", "DIRECT", source="I.MATNR", position="70",
          asis_origin="GT_OUT-MATNR", tobe_element="Product"),
        C("T01", 9, "MAKTX", "자재내역", "CHAR", "40", "TEXT", source="_ProductText.MAKTX", no_match="INITIAL",
          code_column="MATNR", position="80", asis_origin="GT_OUT-MAKTX", tobe_element="ProductName"),
        C("T01", 10, "KWMENG", "수량", "QUAN", "15,3", "DIRECT", source="I.KWMENG", ref="VRKME", position="90",
          asis_origin="GT_OUT-KWMENG", tobe_element="OrderQuantity"),
        C("T01", 11, "VRKME", "단위", "UNIT", "3", "DIRECT", source="I.VRKME", placement="HIDDEN",
          asis_origin="GT_OUT-VRKME", tobe_element="OrderQuantityUnit"),
        C("T01", 12, "NETWR", "순금액", "CURR", "15,2", "DIRECT", source="I.NETWR", ref="WAERK", placement="SHOW_AND_OP",
          position="100", op_section="S02", asis_origin="GT_OUT-NETWR (ALV 합계)", tobe_element="NetAmount"),
        C("T01", 13, "WAERK", "통화", "CUKY", "5", "DIRECT", source="I.WAERK", placement="HIDDEN",
          asis_origin="GT_OUT-WAERK", tobe_element="TransactionCurrency"),
        C("T01", 14, "UNIT_PRICE", "단가", "CURR", "15,2", "CALC", ref="WAERK", expression="NETWR / KWMENG",
          null_handling="입력이 기준 소스 필드라 NULL 없음", zero_div="0", rounding="ROUND_HALF_UP",
          placement="SHOW_AND_OP", position="110", op_section="S02", asis_origin="FORM CALC_PRICE",
          tobe_element="NetPricePerUnit",
          desc="To-Be: case when OrderQuantity = 0 then 0 else division(NetAmount, OrderQuantity, 2)"),
        C("T01", 15, "ABGRU", "거부사유", "CHAR", "2", "DIRECT", source="I.ABGRU", placement="HIDDEN",
          asis_origin="GT_OUT-ABGRU (내부용)", tobe_element="SalesDocumentRjcnReason"),
        C("T01", 16, "ITEM_STATUS", "품목상태", "CHAR", "10", "CASE", null_handling="ABGRU 는 기준 소스 필드라 NULL 없음",
          position="120", asis_origin="FORM SET_STATUS", tobe_element="ItemStatus"),
        C("T01", 17, "STATUS_CRIT", "상태 색상", "INT", "1", "CRITICALITY", crit_target="ITEM_STATUS",
          placement="HIDDEN", asis_origin="GT_OUT-LIGHT (신호등)", tobe_element="ItemStatusCriticality"),
        C("T01", 18, "CONF_QTY", "확정수량", "QUAN", "15,3", "AGGREGATE", source="_ScheduleLines.BMENG", ref="VRKME",
          agg_function="SUM", agg_empty_value="0", agg_uom="SAME_AS_REF_COLUMN", placement="SHOW_AND_OP",
          position="130", op_section="S02", asis_origin="FORM GET_CONF_QTY: SELECT SUM(bmeng)",
          tobe_element="ConfirmedQuantity", desc="일정라인 수량은 판매단위(VRKME) 기준이라 단위가 같음"),
        C("T02", 1, "VBELN", "판매오더", "CHAR", "10", "DIRECT", source="E.VBELN", key="Y", placement="HIDDEN",
          asis_origin="GT_SCHED-VBELN", tobe_element="SalesOrder"),
        C("T02", 2, "POSNR", "품목", "NUMC", "6", "DIRECT", source="E.POSNR", key="Y", placement="HIDDEN",
          asis_origin="GT_SCHED-POSNR", tobe_element="SalesOrderItem"),
        C("T02", 3, "ETENR", "일정라인", "NUMC", "4", "DIRECT", source="E.ETENR", key="Y", position="10",
          asis_origin="GT_SCHED-ETENR", tobe_element="ScheduleLine"),
        C("T02", 4, "EDATU", "납품요청일", "DATS", "8", "DIRECT", source="E.EDATU", position="20",
          asis_origin="GT_SCHED-EDATU", tobe_element="RequestedDeliveryDate"),
        C("T02", 5, "BMENG", "확정수량", "QUAN", "15,3", "DIRECT", source="E.BMENG", ref="VRKME", position="30",
          asis_origin="GT_SCHED-BMENG", tobe_element="ConfdOrderQtyByMatlAvailCheck"),
        C("T02", 6, "VRKME", "단위", "UNIT", "3", "DIRECT", source="E.VRKME", placement="HIDDEN",
          asis_origin="GT_SCHED-VRKME", tobe_element="OrderQuantityUnit"),
    ],
    "5-1_분기": [
        dict(table_id="T01", column="ITEM_STATUS", branch=1, cond_seq=1, cond_column="ABGRU", operator="IS_INITIAL",
             value_type="NONE", value1="-", value2="-", result="'OPEN'"),
        dict(table_id="T01", column="ITEM_STATUS", branch=2, cond_seq=1, cond_column="ELSE", operator="-",
             value_type="-", value1="-", value2="-", result="'REJECTED'"),
        dict(table_id="T01", column="STATUS_CRIT", branch=1, cond_seq=1, cond_column="ITEM_STATUS", operator="EQ",
             value_type="CONST", value1="'OPEN'", value2="-", result="3", desc="녹색"),
        dict(table_id="T01", column="STATUS_CRIT", branch=2, cond_seq=1, cond_column="ELSE", operator="-",
             value_type="-", value1="-", value2="-", result="1", desc="빨강"),
    ],
    "6_선택필드": [
        dict(sf_id="SF01", asis_param="S_VBELN", asis_type="SELECT_OPTIONS", table_id="T01", target_column="VBELN",
             input_kind="RANGE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="I_SalesOrderStdVH", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF02", asis_param="S_ERDAT", asis_type="SELECT_OPTIONS", table_id="T01", target_column="ERDAT",
             input_kind="RANGE", mandatory="Y", default="$SY.DATUM - 30 ~ $SY.DATUM", empty_meaning="-",
             value_mapping="-", value_help="-", check_rule="BR01", tobe_impl="MANDATORY_FILTER", removal_reason="-"),
        dict(sf_id="SF03", asis_param="P_VKORG", asis_type="PARAMETER", table_id="T01", target_column="VKORG",
             input_kind="SINGLE", mandatory="Y", default="-", empty_meaning="-", value_mapping="-",
             value_help="I_SalesOrganizationStdVH", check_rule="BR02", tobe_impl="MANDATORY_FILTER", removal_reason="-"),
        dict(sf_id="SF04", asis_param="S_AUART", asis_type="SELECT_OPTIONS", table_id="T01", target_column="AUART",
             input_kind="MULTI_VALUE", mandatory="N", default="-", empty_meaning="NO_FILTER", value_mapping="-",
             value_help="I_SalesOrderType", check_rule="-", tobe_impl="FILTER_FIELD", removal_reason="-"),
        dict(sf_id="SF05", asis_param="P_EXREJ", asis_type="CHECKBOX", table_id="T01", target_column="ITEM_STATUS",
             input_kind="SINGLE", mandatory="N", default="'OPEN'", empty_meaning="NO_FILTER",
             value_mapping="'X' → ITEM_STATUS EQ 'OPEN' / ' ' → 조건 없음", value_help="-", check_rule="-",
             tobe_impl="FILTER_FIELD", removal_reason="-", desc="As-Is 기본값 'X' → To-Be 기본값 OPEN"),
    ],
    "7_OP레이아웃": [
        dict(section_id="S01", table_id="T01", seq=1, section_type="HEADER_FIELD_GROUP", label="오더 정보", subtable="-"),
        dict(section_id="S02", table_id="T01", seq=2, section_type="FIELD_GROUP", label="금액·수량", subtable="-"),
        dict(section_id="S03", table_id="T01", seq=3, section_type="SUBTABLE", label="일정라인", subtable="T02",
             desc="As-Is 더블클릭 팝업 → Object Page 섹션"),
    ],
    "8_업무규칙": [
        dict(br_id="BR01", rule_type="INPUT_CHECK", asis_location="AT SELECTION-SCREEN ON S_ERDAT", target="SF02",
             trigger="SELECTION_SCREEN", trigger_columns="-", condition="$P.S_ERDAT 의 HIGH - LOW > 92",
             outcome="에러 메시지 후 재입력", message_id="M01", tobe_impl="REMOVED", tobe_name="-", desc="ISS01 결정"),
        dict(br_id="BR02", rule_type="AUTHORIZATION", asis_location="AT SELECTION-SCREEN", target="T01",
             trigger="SELECTION_SCREEN", trigger_columns="-",
             condition="AUTHORITY-CHECK V_VBAK_VKO VKORG = $P.P_VKORG ACTVT = 03 실패",
             outcome="에러 메시지, 조회 중단", message_id="M02", tobe_impl="DCL", tobe_name="ZC_CIH_SOITEMLIST",
             desc="I_SalesOrderItem DCL 상속. 권한 없는 행은 메시지 없이 안 보임"),
        dict(br_id="BR03", rule_type="NAVIGATION", asis_location="FORM USER_COMMAND (&IC1)", target="T01.VBELN",
             trigger="USER_ACTION", trigger_columns="-", condition="ALWAYS",
             outcome="SET PARAMETER ID 'AUN' 후 CALL TRANSACTION VA03", message_id="-", tobe_impl="UI_ANNOTATION",
             tobe_name="@Consumption.semanticObject: 'SalesOrder'"),
    ],
    "10_메시지": [
        dict(msg_id="M01", msg_class="ZSD", msg_no="001", msg_type="E", text="조회 기간은 &1 일을 넘을 수 없습니다",
             var1="92", var2="-", var3="-", var4="-", tobe_handling="NOT_USED", desc="BR01 제거 (ISS01)"),
        dict(msg_id="M02", msg_class="ZSD", msg_no="002", msg_type="E", text="판매조직 &1 의 조회 권한이 없습니다",
             var1="$P.P_VKORG", var2="-", var3="-", var4="-", tobe_handling="NOT_USED", desc="DCL 은 메시지 없이 행을 숨김"),
    ],
    "11_테스트케이스": [
        dict(tc_id="TC01", targets="T01, T01.ITEM_STATUS, T01.STATUS_CRIT, T01.NAME1, T01.MAKTX, T01.UNIT_PRICE, T01.CONF_QTY",
             precondition="오더 1000001 (판매처 100 존재). 아이템 10: ABGRU 공백, NETWR 1000, KWMENG 3, 일정라인 BMENG 2·1 / 아이템 20: ABGRU '02'",
             input="생성일 2026-11-01~2026-11-30, 판매조직 1010, 품목상태 필터 없음",
             expected="2행. 10: OPEN·녹색, 단가 333.33, 확정수량 3 / 20: REJECTED·빨강. 판매처명·자재내역 표시",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC02", targets="SF05, T01.ITEM_STATUS, T01.STATUS_CRIT", precondition="TC01 과 같음",
             input="TC01 + 품목상태 = OPEN (As-Is P_EXREJ 'X')", expected="1행 (아이템 10)",
             test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC03", targets="T01.NAME1", precondition="오더 1000002 판매처 999 (KNA1 없음)",
             input="판매오더 1000002", expected="1행 유지, 판매처명 '(미등록)'", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC04", targets="T01.MAKTX", precondition="자재 M-01 은 EN 내역만, 로그온 언어 KO",
             input="TC01", expected="행 수 변화 없음, 자재내역 공백", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC05", targets="T01.UNIT_PRICE", precondition="아이템 KWMENG 0, NETWR 0", input="TC01",
             expected="단가 0, 오류 없음", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC06", targets="T01.CONF_QTY", precondition="아이템 30 일정라인 없음", input="TC01",
             expected="확정수량 0, 행 유지", test_method="ABAP_UNIT_CDS_TEST_ENV"),
        dict(tc_id="TC07", targets="T02", precondition="TC01", input="아이템 10 Object Page 열기",
             expected="일정라인 2행 (ETENR 오름차순), 확정수량 합 = 리스트 확정수량", test_method="MANUAL_UI"),
        dict(tc_id="TC08", targets="BR01", precondition="TC01", input="생성일 2026-01-01~2026-11-30 (334일)",
             expected="As-Is: M01 에러 / To-Be: 조회됨, 응답 3초 이내", test_method="ODATA_CALL"),
        dict(tc_id="TC09", targets="BR02", precondition="사용자에게 판매조직 1010 권한 없음",
             input="판매조직 1010", expected="As-Is: M02 에러 / To-Be: 0행", test_method="MANUAL_UI"),
        dict(tc_id="TC10", targets="BR03", precondition="TC01", input="판매오더 1000001 클릭",
             expected="판매오더 조회 앱으로 이동, 1000001 표시", test_method="MANUAL_UI"),
    ],
    "12_이슈결정": [
        dict(iss_id="ISS01", kind="DECISION", content="생성일 92일 제한(BR01)을 To-Be 에 유지할지",
             related="BR01, M01", status="CLOSED", resolution="제거. 판매조직·생성일 필수 필터로 충분 (TC08 성능 확인)",
             owner="홍길동"),
        dict(iss_id="ISS02", kind="DECISION", content="판매처명: KNA1-NAME1 대신 I_Customer-CustomerName 사용 가능 여부",
             related="T01.NAME1", status="CLOSED", resolution="현업 확인 완료. CustomerName(80자) 사용", owner="홍길동"),
    ],
    "13_변경이력": [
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


GUIDE = [
    ("구조", "화면 = 테이블 × 컬럼. ① 테이블마다 행 정의(3) → ② 다른 소스로 가는 경로(4) → ③ 컬럼마다 도출 유형과 필수 요소(5) → ④ 선택필드(6)·Object Page(7) → ⑤ 이벤트 로직(8)·DB 변경(9) → ⑥ 테스트(11)"),
    ("노란 칸", "입력 영역. 드롭다운 칸은 목록 값만"),
    ("파란 글씨 행", "작성 예시. 실제 작성 시 삭제"),
    ("5행 (연한 파랑)", "검사기가 읽는 컬럼 키. 수정·삭제 금지 (컬럼 순서·헤더 문구는 바꿔도 됨)"),
    ("헤더 * / ◇", "* 항상 필수 (해당 없음이 허용된 칸만 '-'). ◇ 조건부 필수: 도출 유형·연산자 등 조건에 해당하면 반드시 채우고, 해당 없으면 비워 둠 (조건은 헤더 메모)"),
    ("소스 필드", "별칭.필드 (예: I.VBELN). 별칭은 2_소스객체"),
    ("경로 필드", "_경로.필드 (예: _Customer.NAME1). 경로는 4_경로. 조인은 컬럼마다 쓰지 말고 경로로 한 번만"),
    ("컬럼", "같은 테이블 컬럼은 이름만 (예: NETWR / KWMENG). 다른 테이블은 T01.VBELN"),
    ("파라미터·시스템", "$P.S_ERDAT (As-Is 선택화면, 업무규칙 조건에서만) / $SY.DATUM, $SY.LANGU, $SY.UNAME ..."),
    ("리터럴", "작은따옴표 'X', '(미등록)'. 숫자는 그대로"),
    ("행 정의", "기준 소스 1행 = 테이블 1행. grain = 그 행의 키. 키=Y 컬럼은 grain 필드를 DIRECT 로 가져와야 함"),
    ("경로 카디널리티", "N:1·1:1 (to-one) 은 컬럼에 바로 쓸 수 있고 '여러 건 일치 방지' 필수. "
                  "FULL_KEY 면 대상 소스의 키 필드를 전부 조건으로 걸어야 함 (텍스트 테이블 언어, 유효기간 등). "
                  "1:N (to-many) 은 AGGREGATE 컬럼에서만"),
    ("테이블 기준 경로 (2층)", "경로 '출발'에 테이블 ID(T01)를 쓰면 그 테이블의 도출 컬럼으로 조건을 걸 수 있음 (조건 유형 COLUMN). "
                       "예: 도출한 PRODUCT·PLANT 로 SAP BOM 찾기 → To-Be 는 1층 CDS(도출) 위 2층 CDS(association). "
                       "'대상'에 테이블 ID 를 쓰면 그 테이블 결과 행(키=Y 컬럼이 키)으로 감"),
    ("비교·체크 (5-2)", "COMPARE_STATUS 컬럼 = 5-2_비교규칙을 순번대로 평가, 처음 실패한 규칙의 오류코드. 모두 통과하면 정상값. "
                     "규칙마다 테스트 케이스 1개 이상. 반대 방향(대상에만 있는 행)은 대상 소스를 기준으로 한 하위 테이블로 정의"),
    ("계산·분기에 필요한 값", "숨김 컬럼(HIDDEN)으로 정의해서 이름으로 참조. 필드를 산식에 직접 쓰지 않음"),
    ("선택필드", "대상은 반드시 컬럼. 출력 안 하는 필드로 거르면 HIDDEN 컬럼을 만든다. PARAMETERS 는 비면 초기값 비교가 기본"),
    ("금지 표현", ", ".join(BANNED_WORDS) + " → 정해지지 않은 건 12_이슈결정 에 OPEN (OPEN 있으면 FAIL)"),
]


def build_guide(wb):
    ws = wb.active
    ws.title = "0_작성가이드"
    rows = [("Classic ABAP → RAP (Fiori Elements List Report) 전환 설계서", None),
            ("tools/spec-check/check_spec.py 로 검사. ERROR 가 하나라도 있으면 FAIL → 개발 착수 불가.", None),
            (None, None), ("구분", "규칙")] + GUIDE
    rows += [(None, None), ("도출 유형", "필수 칸 (5_컬럼)")]
    labels = {c.key: c.label for c in SHEETS["5_컬럼"]["cols"]}
    for d, meaning in CODES["DERIVATION"]:
        rows.append((d, meaning + "  →  필수: " + ", ".join(labels[k] for k in DERIVATION_REQUIRED[d])))
    rows += [(None, None), ("검증 규칙 ID", "내용")] + list(RULES.items())
    rows += [(None, None), ("코드표", "의미")]
    for name, items in CODES.items():
        rows.append((f"[{name}]", None))
        rows += [(f"  {c}", m) for c, m in items]
    for r, (a, b) in enumerate(rows, 1):
        ws.cell(r, 1, a)
        ws.cell(r, 2, b).alignment = WRAP
        if a in ("구분", "도출 유형", "검증 규칙 ID", "코드표"):
            for c in (1, 2):
                ws.cell(r, c).fill, ws.cell(r, c).font = HDR_FILL, HDR_FONT
        elif a and a.startswith("["):
            ws.cell(r, 1).font = Font(bold=True, color="1F4E78")
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].font = Font(color="C00000", bold=True)
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 120


def build_overview(wb, example):
    ws = wb.create_sheet("1_개요")
    ws["A1"], ws["A2"] = "1. 개요", "프로그램 기본 정보와 To-Be 구현 유형"
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=14), Font(color="666666")
    for c, (h, k) in enumerate(zip(["항목", "키", "값", "필수", "설명"], ["label", "key", "value", "req", "note"]), 1):
        x = ws.cell(HEADER_ROW, c, h)
        x.fill, x.font, x.border = HDR_FILL, HDR_FONT, BOX
        y = ws.cell(KEY_ROW, c, k)
        y.fill, y.font, y.border = KEY_FILL, KEY_FONT, BOX
    for i, (key, label, req, codes, _pat, note) in enumerate(OVERVIEW):
        r = DATA_ROW + i
        ws.cell(r, 1, label)
        ws.cell(r, 2, key).font = KEY_FONT
        v = ws.cell(r, 3, example.get(key) if example else None)
        v.fill = IN_FILL
        if example:
            v.font = EX_FONT
        ws.cell(r, 4, "*" if req == "Y" else "")
        ws.cell(r, 5, note + (f"  [{' / '.join(code_list(codes))}]" if codes else ""))
        for c in range(1, 6):
            ws.cell(r, c).border, ws.cell(r, c).alignment = BOX, WRAP
        if codes:
            add_dv(ws, f"C{r}", code_list(codes))
    for c, w in zip("ABCDE", (18, 16, 54, 6, 60)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "A6"


def build_sheet(wb, spec, rows):
    ws = wb.create_sheet(spec["name"])
    ws["A1"], ws["A2"] = spec["title"], spec["desc"]
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=14), Font(color="666666")
    cols = spec["cols"]
    for ci, cdef in enumerate(cols, 1):
        mark = " *" if cdef.req == "Y" else (" ◇" if cdef.req == "C" else "")
        h = ws.cell(HEADER_ROW, ci, cdef.label + mark)
        h.fill, h.font, h.border = HDR_FILL, HDR_FONT, BOX
        h.alignment = Alignment(wrap_text=True, vertical="center")
        tip = [t for t in (cdef.note, ("값: " + ", ".join(code_list(cdef.codes))) if cdef.codes else "",
                           "'-' 불가" if (cdef.req == "Y" and not cdef.dash) else "") if t]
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
                ws.cell(DATA_ROW + i, ci, v).font = EX_FONT
    for ci, cdef in enumerate(cols, 1):
        if cdef.codes:
            vals = code_list(cdef.codes) + ([] if (cdef.req == "Y" and not cdef.dash) else ["-"])
            L = get_column_letter(ci)
            add_dv(ws, f"{L}{DATA_ROW}:{L}{last}", vals)
    ws.row_dimensions[HEADER_ROW].height = 32
    ws.freeze_panes = ws.cell(DATA_ROW, 4 if spec["name"] == "5_컬럼" else 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT)
    ap.add_argument("--blank", action="store_true", help="작성 예시 없이")
    ap.add_argument("--example", choices=["order", "gscm", "bom", "bom01"], default="order",
                    help="order: 판매오더 리스트 전환 / gscm: GSCM BOM 체크 (신규) / "
                         "bom: BOM 부품 기준정보 점검 전환 v1.0 (H5) / bom01: 그 초안 v0.1 (검사 FAIL 재현용)")
    a = ap.parse_args()
    overview, example = EXAMPLE_OVERVIEW, EXAMPLE
    if a.example == "gscm":
        import example_gscm_bom as g
        overview, example = g.OVERVIEW, g.DATA
    if a.example in ("bom", "bom01"):
        import example_bom_master as b
        overview, example = (b.OVERVIEW, b.DATA) if a.example == "bom" else b.draft_v01()
    wb = Workbook()
    build_guide(wb)
    build_overview(wb, None if a.blank else overview)
    for name, spec in SHEETS.items():
        build_sheet(wb, spec, [] if a.blank else example.get(name, []))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    wb.save(a.out)
    print("saved", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
