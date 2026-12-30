/* 앱 템플릿 · 블록 템플릿 · 앱 CSS */
(function () {
  "use strict";
  const UXD = window.UXD;
  const n = (t, p, c) => UXD.P.make(t, p, c);
  // 필드 DSL: 이름|라벨|유형|플래그(k=키 r=필수 o=읽기전용)|옵션
  const F = (s, o) => { const [name, label, type, fl] = s.split("|"); return Object.assign({ name, label, type: type || "string" }, /k/.test(fl) && { key: true }, /r/.test(fl) && { required: true }, /o/.test(fl) && { readonly: true }, o); };
  const E = (name, label, fields, parent) => ({ id: "e_" + name, name, label, parent: parent ? "e_" + parent : "", fields });
  const V = (...a) => ({ values: a.map((s) => { const [key, text, state] = s.split("="); return { key, text, state: state || "None" }; }) });
  const col = (field, p) => n("column", { field, ...p });
  const cols = (s) => s.split(" ").map((x) => { const m = x.match(/^(\w+)(!?)(-?)$/); return col(m[1], m[2] ? { importance: "High" } : m[3] ? { importance: "Low" } : {}); });
  const flt = (s) => s.split(" ").map((x) => n("filterField", { field: x }));
  const flds = (s) => s.split(" ").map((x) => n("field", { field: x }));
  const grp = (title, s) => n("formGroup", { title }, flds(s));
  const btn = (text, action, p) => n("button", { text, action, ...p });
  const sec = (title, ...c) => n("section", { title }, c);
  const page = (id, name, floorplan, entity, root) => ({ id, name, floorplan, entity: entity ? "e_" + entity : "", root });
  const FOOT = () => [btn("저장", "save", { style: "Emphasized" }), btn("취소", "cancel", { style: "Transparent" })];
  const EDIT = () => [btn("편집", "edit", { style: "Emphasized" }), btn("삭제", "del", { style: "Transparent", confirm: "이 건을 삭제하시겠습니까?" })];

  // ---------- 공용 데이터 ----------
  const ORDER = () => [
    E("SalesOrder", "판매오더", [
      F("SalesOrderID|판매오더|string|ko", { length: 10 }), F("CustomerName|고객|string|r", { vh: "I_Customer_VH", length: 80 }), F("Description|내역|string", { length: 60 }), F("OrderDate|주문일|date|r"), F("DeliveryDate|납기일|date"),
      F("OverallStatus|상태|status|o", V("O=신규=Information", "P=진행 중=Warning", "A=승인됨=Success", "X=반려됨=Error")), F("TotalAmount|총금액|amount|o", { unit: "CurrencyCode" }), F("CurrencyCode|통화|string|r", { length: 5, vh: "I_CurrencyStdVH" }), F("SalesPerson|영업 담당|string", { length: 40 }), F("Note|비고|text")]),
    E("SalesOrderItem", "판매오더 품목", [
      F("ItemNo|항목|integer|k"), F("ProductName|제품|string|r", { vh: "I_ProductVH", length: 40 }), F("Quantity|수량|quantity|r", { unit: "QuantityUnit" }), F("QuantityUnit|단위|string", { length: 3 }), F("UnitPrice|단가|amount", { unit: "KRW" }), F("NetAmount|금액|amount|o", { unit: "KRW" })], "SalesOrder")];
  const PR = () => [
    E("PurchaseRequest", "구매요청", [
      F("RequestNo|요청번호|string|ko", { length: 10 }), F("Title|요청 제목|string|r", { length: 80 }), F("Requester|요청자|string|o"), F("Department|부서|string", { length: 40 }), F("RequestDate|요청일|date|r"), F("DueDate|희망 납기|date"),
      F("Amount|요청 금액|amount|r", { unit: "KRW" }), F("Priority|우선순위|status", V("H=높음=Error", "M=보통=Warning", "L=낮음=None")), F("Status|상태|status|o", V("W=승인 대기=Warning", "A=승인=Success", "R=반려=Error")), F("Reason|요청 사유|text|r")]),
    E("RequestItem", "요청 품목", [F("ItemNo|순번|integer|k"), F("MaterialName|품목|string|r", { length: 40 }), F("Quantity|수량|quantity|r", { unit: "EA" }), F("Price|예상 단가|amount", { unit: "KRW" }), F("SupplierName|희망 공급업체|string")], "PurchaseRequest")];
  const MAT = () => [E("Material", "자재", [F("MaterialNo|자재번호|string|k", { length: 18 }), F("MaterialName|자재명|string|r", { length: 40 }), F("MaterialGroup|자재그룹|status", V("RAW=원자재", "HALF=반제품", "FERT=완제품")), F("BaseUnit|기본 단위|string|r", { length: 3 }), F("Plant|플랜트|string", { length: 30 }), F("SafetyStock|안전재고|quantity", { unit: "BaseUnit" }), F("StandardPrice|표준가|amount", { unit: "KRW" }), F("Active|사용 여부|boolean")])];

  const filterBar = (entity, s, p) => n("filterBar", { entity: "e_" + entity, ...p }, flt(s));

  // ---------- 앱 템플릿 ----------
  const A = (UXD.appTemplates = [
    { id: "so", label: "목록 + 상세 (표준)", icon: "list", floors: "리스트 리포트 · 오브젝트 페이지 · 다이얼로그", desc: "조회 조건으로 찾고, 한 건을 눌러 상세를 보고 편집합니다. 대부분의 업무 앱이 이 구조입니다.", make: () => ({
      name: "판매오더 관리", description: "영업 담당자가 판매오더를 조회·등록·수정하고, 관리자가 승인 또는 반려한다.", entities: ORDER(), pages: [
        page("page_list", "판매오더 목록", "listReport", "SalesOrder", n("dynamicPage", { title: "판매오더 관리" }, { header: [filterBar("SalesOrder", "SalesOrderID CustomerName OrderDate OverallStatus")], content: [n("table", { title: "판매오더", entity: "e_SalesOrder", nav: "page_detail", select: "Multi" }, { actions: [btn("승인", "custom", { actionName: "acceptOrder", logic: "선택한 오더의 상태를 '승인됨'으로 변경. 이미 승인·반려된 오더는 오류 메시지", message: "승인되었습니다.", confirm: "선택한 오더를 승인하시겠습니까?" }), btn("생성", "create", { target: "page_detail" }), btn("삭제", "delRow", { confirm: "선택한 오더를 삭제하시겠습니까?" })], columns: [col("SalesOrderID", { importance: "High", field2: "Description" }), ...cols("CustomerName! OrderDate DeliveryDate- OverallStatus! TotalAmount!")] })] })),
        page("page_detail", "판매오더 상세", "objectPage", "SalesOrder", n("objectPage", { title: "판매오더", titleField: "SalesOrderID", subField: "CustomerName", avatar: "sales-order" }, { actions: [btn("반려", "dialog", { target: "page_reject" }), ...EDIT()], header: [n("headerField", { field: "OverallStatus", as: "big" }), n("headerField", { field: "TotalAmount", as: "big" }), n("headerField", { field: "DeliveryDate" }), n("headerField", { field: "SalesPerson" })],
          sections: [sec("기본 정보", n("form", { entity: "e_SalesOrder", columns: "2" }, [grp("오더 정보", "SalesOrderID CustomerName Description SalesPerson"), grp("일정·금액", "OrderDate DeliveryDate CurrencyCode Note")])), sec("품목", n("table", { title: "품목", entity: "e_SalesOrderItem", cells: "toggle", select: "Multi", export: false }, { actions: [btn("행 추가", "addRow"), btn("행 삭제", "delRow")], columns: cols("ItemNo! ProductName! Quantity UnitPrice NetAmount!") }))], footer: FOOT() })),
        page("page_reject", "반려 사유 입력", "dialog", "SalesOrder", n("dialogPage", { title: "오더 반려", size: "28rem" }, { content: [n("messageStrip", { text: "반려하면 영업 담당자에게 알림이 전송됩니다.", kind: "Warning" }), n("input", { label: "반려 사유", control: "textarea", required: true, placeholder: "사유를 입력하세요" })], footer: [btn("반려", "custom", { style: "Reject", actionName: "rejectOrder", logic: "상태를 '반려됨'으로 변경하고 입력한 사유를 비고에 저장", message: "반려되었습니다." }), btn("취소", "close")] }))] }) },
    { id: "approve", label: "승인함", icon: "approvals", floors: "워크리스트 · 오브젝트 페이지", desc: "승인할 건을 모아 보고 승인·반려합니다. 결재선, 첨부, 의견이 포함됩니다.", make: () => ({
      name: "구매요청 승인", description: "팀장이 승인 대기 중인 구매요청을 확인하고 승인하거나 반려한다.", entities: PR(), pages: [
        page("page_inbox", "승인함", "worklist", "PurchaseRequest", n("dynamicPage", { title: "구매요청 승인함", subtitle: "내가 승인할 구매요청" }, { content: [n("tabs", {}, [
          n("tab", { title: "승인 대기", icon: "pending", count: "12" }, [n("table", { title: "승인 대기", entity: "e_PurchaseRequest", nav: "page_req", select: "Multi", search: true }, { actions: [btn("일괄 승인", "custom", { style: "Accept", actionName: "approve", confirm: "선택한 요청을 승인하시겠습니까?", message: "승인되었습니다.", logic: "선택한 요청의 상태를 승인으로 변경하고 요청자에게 알림" })], columns: [col("RequestNo", { field2: "Title", importance: "High" }), ...cols("Requester! Department- DueDate Priority Amount!")] })]),
          n("tab", { title: "처리 완료", icon: "accept" }, [n("table", { title: "처리 완료", entity: "e_PurchaseRequest", nav: "page_req" }, { columns: [col("RequestNo", { field2: "Title", importance: "High" }), ...cols("Requester RequestDate Amount Status!")] })])])] })),
        page("page_req", "구매요청 상세", "objectPage", "PurchaseRequest", n("objectPage", { title: "구매요청", titleField: "Title", subField: "RequestNo", avatar: "cart" }, { header: [n("headerField", { field: "Status", as: "big" }), n("headerField", { field: "Amount", as: "big" }), n("headerField", { field: "Priority" }), n("headerField", { field: "Requester" })],
          sections: [sec("진행 현황", n("approval", {})), sec("요청 내용", n("form", { entity: "e_PurchaseRequest", mode: "display" }, [grp("요청 정보", "Title Requester Department RequestDate"), grp("상세", "DueDate Amount Reason")])), sec("요청 품목", n("table", { title: "품목", entity: "e_RequestItem", settings: false, export: false }, { columns: cols("ItemNo MaterialName! Quantity Price SupplierName-") })), sec("첨부·의견", n("attachment", { upload: false }), n("comments", {}))],
          footer: [btn("승인", "custom", { style: "Accept", actionName: "approve", confirm: "이 요청을 승인하시겠습니까?", message: "승인되었습니다.", logic: "상태를 승인으로 변경. 금액이 1천만원 이상이면 다음 결재자(본부장)에게 전달" }), btn("반려", "dialog", { style: "Reject", target: "page_reason" })] })),
        page("page_reason", "반려 사유", "dialog", "PurchaseRequest", n("dialogPage", { title: "반려 사유", size: "28rem" }, { content: [n("input", { label: "사유 유형", control: "select", options: "예산 초과, 중복 요청, 정보 부족, 기타", required: true }), n("input", { label: "상세 사유", control: "textarea", required: true })], footer: [btn("반려", "custom", { style: "Reject", actionName: "reject", logic: "상태를 반려로 변경하고 사유를 저장, 요청자에게 알림", message: "반려되었습니다." }), btn("취소", "close")] }))] }) },
    { id: "wizard", label: "단계별 등록", icon: "begin", floors: "리스트 리포트 · 마법사", desc: "입력 항목이 많을 때 단계를 나눠 등록하고, 마지막에 확인 후 제출합니다.", make: () => ({
      name: "구매요청 등록", description: "직원이 구매요청을 단계별로 작성해 제출한다.", entities: PR(), pages: [
        page("page_my", "내 요청 목록", "listReport", "PurchaseRequest", n("dynamicPage", { title: "내 구매요청" }, { header: [filterBar("PurchaseRequest", "RequestDate Status Priority")], content: [n("table", { title: "구매요청", entity: "e_PurchaseRequest" }, { actions: [btn("새 요청", "create", { style: "Emphasized", target: "page_wiz" })], columns: cols("RequestNo! Title! RequestDate Priority- Amount Status!") })] })),
        page("page_wiz", "구매요청 작성", "wizard", "PurchaseRequest", n("wizardPage", { title: "구매요청 작성", finishText: "제출", message: "구매요청이 제출되었습니다." }, [
          n("wizardStep", { title: "기본 정보", icon: "hint" }, [n("form", { entity: "e_PurchaseRequest", mode: "edit" }, [grp("", "Title Department DueDate Priority")])]),
          n("wizardStep", { title: "품목", icon: "cart" }, [n("table", { title: "요청 품목", entity: "e_RequestItem", cells: "edit", select: "Multi", settings: false, export: false }, { actions: [btn("행 추가", "addRow"), btn("행 삭제", "delRow")], columns: cols("ItemNo MaterialName! Quantity Price SupplierName-") })]),
          n("wizardStep", { title: "사유·첨부", icon: "attachment" }, [n("form", { entity: "e_PurchaseRequest", mode: "edit", columns: "1" }, [grp("", "Amount Reason")]), n("attachment", {})]),
          n("wizardStep", { title: "확인", icon: "accept" }, [n("messageStrip", { text: "제출하면 팀장에게 승인 요청이 전송됩니다." }), n("form", { entity: "e_PurchaseRequest", mode: "display" }, [grp("요청 내용", "Title Department DueDate Amount Reason")])])]))] }) },
    { id: "dash", label: "대시보드", icon: "business-objects-experience", floors: "대시보드 · 리스트 리포트", desc: "핵심 지표와 차트, 최근 건 목록을 한 화면에서 보고 상세 목록으로 이동합니다.", make: () => ({
      name: "영업 현황 대시보드", description: "영업 관리자가 이번 달 수주 현황을 한눈에 보고 문제가 있는 오더를 찾는다.", entities: ORDER(), pages: [
        page("page_dash", "영업 현황", "overview", "SalesOrder", n("dynamicPage", { title: "영업 현황", subtitle: "이번 달 기준" }, { content: [
          n("grid", { columns: "4" }, [n("kpiTile", { title: "이번 달 수주", subtitle: "건수", number: "128", unit: "건", indicator: "Up", color: "Good", nav: "page_orders" }), n("kpiTile", { title: "수주 금액", subtitle: "전월 대비 +12%", number: "4.2", unit: "억원", indicator: "Up", color: "Good" }), n("kpiTile", { title: "승인 대기", subtitle: "3일 이상 지연 4건", number: "17", unit: "건", color: "Critical", nav: "page_orders" }), n("kpiTile", { title: "납기 지연", subtitle: "", number: "6", unit: "건", indicator: "Down", color: "Error" })]),
          n("grid", { columns: "2" }, [n("card", { title: "고객별 수주 금액", subtitle: "상위 고객" }, [n("chart", { title: "", kind: "bar", entity: "e_SalesOrder", dimension: "CustomerName", measure: "TotalAmount" })]), n("card", { title: "상태별 건수" }, [n("chart", { title: "", kind: "donut", entity: "e_SalesOrder", dimension: "OverallStatus" })]), n("card", { title: "최근 오더", nav: "page_orders" }, [n("list", { title: "", entity: "e_SalesOrder", titleField: "CustomerName", descField: "SalesOrderID", infoField: "OverallStatus", nav: "page_orders" })]), n("card", { title: "월별 추이" }, [n("chart", { title: "", kind: "line" })])])] })),
        page("page_orders", "오더 목록", "listReport", "SalesOrder", n("dynamicPage", { title: "판매오더" }, { header: [filterBar("SalesOrder", "CustomerName OrderDate OverallStatus")], content: [n("table", { title: "판매오더", entity: "e_SalesOrder" }, { columns: cols("SalesOrderID! CustomerName! OrderDate OverallStatus! TotalAmount") })] }))] }) },
    { id: "master", label: "기준정보 관리", icon: "database", floors: "리스트 리포트 · 다이얼로그", desc: "표에서 직접 값을 고치고, 새 항목은 팝업으로 추가합니다. 코드·기준정보 유지보수에 적합합니다.", make: () => ({
      name: "자재 기준정보 관리", description: "기준정보 담당자가 자재 정보를 표에서 바로 수정하고 새 자재를 등록한다.", entities: MAT(), pages: [
        page("page_mat", "자재 목록", "listReport", "Material", n("dynamicPage", { title: "자재 기준정보" }, { actions: [btn("편집", "edit", { style: "Emphasized" })], header: [filterBar("Material", "MaterialNo MaterialGroup Plant Active")], content: [n("table", { title: "자재", entity: "e_Material", cells: "toggle", select: "Multi" }, { actions: [btn("추가", "create", { target: "page_new" }), btn("삭제", "delRow", { confirm: "선택한 자재를 삭제하시겠습니까?" })], columns: cols("MaterialNo! MaterialName! MaterialGroup Plant SafetyStock StandardPrice Active") })], footer: FOOT() })),
        page("page_new", "자재 추가", "dialog", "Material", n("dialogPage", { title: "자재 추가" }, { content: [n("form", { entity: "e_Material", mode: "edit" }, [grp("", "MaterialNo MaterialName MaterialGroup BaseUnit"), grp("", "Plant SafetyStock StandardPrice Active")])], footer: [btn("저장", "save", { style: "Emphasized" }), btn("취소", "close")] }))] }) },
    { id: "report", label: "분석 리포트", icon: "bar-chart", floors: "리스트 리포트(차트 포함)", desc: "조회 조건, 차트, 상세 표가 한 화면에 있는 조회 전용 리포트입니다.", make: () => ({
      name: "판매 실적 리포트", description: "영업 관리자가 기간·고객별 판매 실적을 조회하고 엑셀로 내려받는다.", entities: ORDER().slice(0, 1), pages: [
        page("page_rep", "판매 실적", "listReport", "SalesOrder", n("dynamicPage", { title: "판매 실적 리포트" }, { header: [filterBar("SalesOrder", "OrderDate CustomerName OverallStatus SalesPerson")], content: [n("chart", { title: "고객별 판매 금액", kind: "column", entity: "e_SalesOrder", dimension: "CustomerName", measure: "TotalAmount" }), n("table", { title: "판매 실적", entity: "e_SalesOrder", kind: "grid" }, { columns: cols("SalesOrderID! CustomerName OrderDate SalesPerson OverallStatus TotalAmount CurrencyCode") })] }))] }) },
    { id: "split", label: "목록·상세 나란히", icon: "screen-split-one", floors: "Flexible Column Layout", desc: "왼쪽 목록을 보면서 오른쪽에서 상세를 확인합니다. 여러 건을 빠르게 훑을 때 좋습니다.", make: () => {
      const p = A[0].make(); p.name = "판매오더 조회 (분할 화면)"; p.settings = { layout: "fcl" }; const t = p.pages[0].root.children.content[0]; t.children.columns = t.children.columns.filter((c) => ["SalesOrderID", "CustomerName", "OverallStatus", "TotalAmount"].includes(c.props.field)); return p; } },
    { id: "blank", label: "빈 앱", icon: "document", floors: "빈 페이지", desc: "아무것도 없는 상태에서 직접 그립니다.", make: () => ({ name: "새 앱", description: "", entities: [], pages: [page("page_1", "첫 페이지", "freestyle", "", n("dynamicPage", { title: "새 페이지" }))] }) }
  ]);
  UXD.fromTemplate = (id) => { const p = A.find((t) => t.id === id).make(); p.id = UXD.uid(); p.createdAt = p.updatedAt = new Date().toISOString(); return UXD.migrate(p); };

  // ---------- 새 페이지 ----------
  UXD.newPageRoot = function (fp, e, name, detailId) {
    const eid = e ? e.id : "", key = e && (e.fields.find((f) => f.key) || e.fields[0]);
    const vis = e ? e.fields.filter((f) => f.type !== "text") : [];
    const table = () => n("table", { title: e ? e.label : "목록", entity: eid, nav: detailId || "" }, { columns: vis.slice(0, 7).map((f, i) => col(f.name, { importance: i < 2 ? "High" : "Medium" })) });
    const form = (mode) => { const ed = e ? e.fields : [], h = Math.ceil(ed.length / 2); return n("form", { entity: eid, mode }, ed.length > 4 ? [n("formGroup", { title: "기본 정보" }, ed.slice(0, h).map((f) => n("field", { field: f.name }))), n("formGroup", { title: "추가 정보" }, ed.slice(h).map((f) => n("field", { field: f.name })))] : [n("formGroup", { title: "기본 정보" }, ed.map((f) => n("field", { field: f.name })))]); };
    switch (fp) {
      case "listReport": return n("dynamicPage", { title: name }, { header: [n("filterBar", { entity: eid }, vis.filter((f) => f.key || f.values || f.type === "date" || f.vh).slice(0, 4).map((f) => n("filterField", { field: f.name })))], content: [table()] });
      case "worklist": return n("dynamicPage", { title: name }, { content: [Object.assign(table(), {})] });
      case "objectPage": return n("objectPage", { title: e ? e.label : name, titleField: key ? key.name : "" }, { actions: EDIT(), header: vis.filter((f) => f.values || f.type === "amount" || f.type === "date").slice(0, 3).map((f) => n("headerField", { field: f.name })), sections: [sec("기본 정보", form("toggle"))], footer: FOOT() });
      case "wizard": return n("wizardPage", { title: name }, [n("wizardStep", { title: "정보 입력" }, [form("edit")]), n("wizardStep", { title: "추가 정보" }, [n("attachment", {})]), n("wizardStep", { title: "확인" }, [n("messageStrip", { text: "입력한 내용을 확인하고 제출하세요." }), form("display")])]);
      case "dialog": return n("dialogPage", { title: name }, { content: e ? [form("edit")] : [n("text", { text: "내용을 입력하세요." })], footer: [btn("확인", e ? "save" : "close", { style: "Emphasized" }), btn("취소", "close")] });
      case "overview": return n("dynamicPage", { title: name }, { content: [n("grid", { columns: "4" }, [n("kpiTile", {}), n("kpiTile", { number: "42" }), n("kpiTile", { number: "7", color: "Critical" })]), n("grid", { columns: "2" }, [n("card", { title: "차트 카드" }, [n("chart", { title: "", entity: eid })]), n("card", { title: "목록 카드" }, e ? [n("list", { title: "", entity: eid, titleField: key.name })] : [])])] });
    }
    return n("dynamicPage", { title: name });
  };

  // ---------- 블록 템플릿 ----------
  UXD.blockTemplates = [
    { id: "b-savebar", label: "저장·취소 버튼", icon: "save", desc: "하단 버튼 한 쌍", make: () => FOOT() },
    { id: "b-approve", label: "승인·반려 버튼", icon: "approvals", desc: "결재 버튼 한 쌍", make: () => [btn("승인", "custom", { style: "Accept", actionName: "approve", confirm: "승인하시겠습니까?", message: "승인되었습니다.", logic: "상태를 승인으로 변경" }), btn("반려", "custom", { style: "Reject", actionName: "reject", confirm: "반려하시겠습니까?", message: "반려되었습니다.", logic: "상태를 반려로 변경하고 요청자에게 알림" })] },
    { id: "b-address", label: "주소 입력 폼", icon: "addresses", desc: "우편번호·주소·연락처", make: () => [n("form", { title: "주소", mode: "edit" }, [n("formGroup", { title: "" }, [n("field", { label: "우편번호", control: "vh", required: true }), n("field", { label: "주소", required: true }), n("field", { label: "상세 주소" })]), n("formGroup", { title: "" }, [n("field", { label: "받는 사람", required: true }), n("field", { label: "전화번호" }), n("field", { label: "배송 메모", control: "textarea" })])])] },
    { id: "b-kpi", label: "KPI 4개 묶음", icon: "kpi-managing-my-area", desc: "대시보드 상단 지표", make: () => [n("grid", { columns: "4" }, [n("kpiTile", { title: "전체", number: "240" }), n("kpiTile", { title: "진행 중", number: "38", color: "Critical" }), n("kpiTile", { title: "완료", number: "196", color: "Good" }), n("kpiTile", { title: "지연", number: "6", color: "Error" })])] },
    { id: "b-approval", label: "결재 현황 + 의견", icon: "process", desc: "결재선과 의견 목록", make: () => [n("approval", {}), n("comments", { title: "결재 의견" })] },
    { id: "b-audit", label: "첨부 + 변경 이력", icon: "history", desc: "문서 상세 하단에 자주 쓰는 조합", make: () => [n("attachment", {}), n("history", {})] },
    { id: "b-chart2", label: "차트 2개 나란히", icon: "bar-chart", desc: "막대 + 도넛", make: () => [n("grid", { columns: "2" }, [n("chart", { title: "월별 추이", kind: "column" }), n("chart", { title: "구성비", kind: "donut" })])] }
  ];

  // ---------- 앱 화면 CSS (캔버스·내보내기 공용) ----------
  UXD.appCss = () => `/* 화면 설계기 앱 공용 스타일 */
.uxdContent{gap:1rem}
.uxdHeaderBox{gap:.75rem}
.uxdFilterBar{gap:.75rem 1rem}
.uxdFilter{width:13.5rem;max-width:100%}
.uxdFilterBtns{gap:.25rem;margin-inline-start:auto}
.uxdFacets{gap:1rem 2.5rem}
.uxdFacet{max-width:20rem}
.uxdHBox{gap:.75rem 1rem}
.uxdHBox>.sapMTable,.uxdHBox>.sapUiForm,.uxdHBox>.uxdChartBox{flex:1 1 20rem;min-width:0}
.uxdGrid>*{min-width:0}
.uxdInput{width:100%;max-width:26rem}
.uxdCardBody{padding:0 1rem 1rem;width:100%;box-sizing:border-box}
.uxdCard,.uxdCard.sapFCard{height:100%;box-sizing:border-box}
.sapMGT.uxdTile{width:100%!important;margin:0;box-sizing:border-box}
.uxdChartBox{gap:.5rem;min-width:0}
.uxdChart{color:var(--sapTextColor,#1d2d3e)}
.uxdSteps{gap:.75rem}
.uxdStep{gap:.15rem;flex:1 1 9rem;max-width:16rem;padding:.75rem;border-top:3px solid var(--sapGroup_TitleBorderColor,#a8b3bd);background:var(--sapGroup_ContentBackground,#fff)}
.uxdCustom,.uxdImage{gap:.5rem;box-sizing:border-box;max-width:100%;padding:1rem;border:2px dashed var(--sapField_BorderColor,#8996a5);border-radius:.5rem;color:var(--sapContent_LabelColor,#556b82)}
.uxdDialogBody{padding:1rem}
.uxdDialogBody .sapUiForm,.uxdDialogBody .sapUiFormCL{padding-inline:0}
`;
  UXD.UI5V = "1.148.12";
})();
