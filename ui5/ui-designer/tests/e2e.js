/* 설계기 E2E: 실제 마우스 조작으로 드래그앤드롭·속성·미리보기·내보내기를 확인한다.
 * 실행: NODE_PATH=$(npm root -g) node ui5/ui-designer/tests/e2e.js [이름 일부]
 *   인자가 없으면 테스트를 JOBS(기본 6)개 묶음으로 나눠 동시에 실행한다. 테스트마다 새 설계를 열어 서로 의존하지 않는다.
 */
const L = require("./lib.js"), fs = require("fs"), os = require("os"), path = require("path"), { execSync } = require("child_process");
const assert = require("assert"), only = process.argv[2], URL_ = process.env.UXD_URL;
const tests = [], test = (n, f) => tests.push([n, f]);
let p, log, base;
const ev = (f, a) => p.evaluate(f, a);
const settle = async () => { await p.waitForTimeout(160); await p.waitForFunction(() => !document.querySelector(".cv-layer.pending") && UXD.canvas.view, null, { timeout: 15000 }); await p.waitForTimeout(250); };
const open = async (t) => { await ev((t) => { document.querySelectorAll("dialog").forEach((d) => d.closeWith()); if (UXD.state.mode === "preview") UXD.actions.setMode("design"); UXD.panels.q = ""; UXD.panels.left = "add"; UXD.canvas.device = "desktop"; UXD.canvas.zoom = "fit"; UXD.P.open(UXD.fromTemplate(t)); }, t); await settle(); };
const page = async (i) => { await ev((i) => UXD.actions.goPage(UXD.state.project.pages[i].id), i); await settle(); };
const ids = (type) => ev((t) => { const o = []; UXD.tree.walk(UXD.P.page().root, (n) => { if (n.type === t) o.push(n.id); }); return o; }, type);
const node = (id) => ev((id) => UXD.clone(UXD.tree.find(UXD.P.page().root, id).node), id);
const rect = async (id) => { await ev((id) => { UXD.canvas.dirty(); UXD.canvas.reveal(id); UXD.canvas.dirty(); }, id); await p.waitForTimeout(80); return ev((id) => { const o = UXD.canvas.rects().get(id); if (!o || !o.rect) return null; const { left, top, width, height } = o.rect; return { x: left, y: top, w: width, h: height }; }, id); };
/** 실제 포인터로 끌기 */
const drag = async (from, x, y, o) => {
  if (typeof from === "string") { const el = p.locator(from).first(); await el.scrollIntoViewIfNeeded(); const b = await el.boundingBox(); from = { x: b.x + Math.min(40, b.width / 2), y: b.y + b.height / 2 }; }
  await p.mouse.move(from.x, from.y); await p.mouse.down(); await p.mouse.move(from.x + 8, from.y + 8, { steps: 2 }); await p.mouse.move(x, y, { steps: 6 }); await p.waitForTimeout(60);
  const r = await ev(() => { const t = UXD.dnd.target; return t && { parent: t.parent.type, slot: t.slot, index: t.index, verb: t.verb }; });
  if (o && o.shot) await p.screenshot({ path: o.shot });
  if (o && o.esc) await p.keyboard.press("Escape");
  await p.mouse.up(); await settle(); return r;
};
const at = (r, fx, fy) => [r.x + r.w * fx, r.y + r.h * fy];

for (const t of ["so", "approve", "wizard", "dash", "master", "report", "split", "blank"]) test("템플릿 " + t + " — 모든 요소가 캔버스에 보이고 선택된다", async () => {
  await open(t);
  const n = await ev(() => UXD.state.project.pages.length);
  for (let i = 0; i < n; i++) {
    await page(i);
    const miss = await ev(() => { const m = UXD.canvas.rects(), o = []; m.forEach((v, k) => { let q = v, hid = false; while (q) { if (q.node.type === "tab" && q.node.id !== v.node.id) { const par = q.parent; if ((UXD.state.tab[par.id] || par.children.tabs[0].id) !== q.node.id) hid = true; } q = q.parent && m.get(q.parent.id); } if (!v.rect && !hid) o.push(k); }); return o; });
    assert.deepEqual(miss.filter((k) => !(t === "report" && /^column/.test(k))), [], "영역 없는 노드 (페이지 " + i + ")");
    const over = await ev(() => { const f = UXD.canvas.el.frame.getBoundingClientRect(), o = []; UXD.canvas.rects().forEach((v, k) => { if (v.rect && (v.rect.bottom > f.bottom + 2 || v.rect.right > f.right + 2)) o.push(k); }); return o; });
    assert.deepEqual(over, [], "화면 밖으로 넘친 노드 (페이지 " + i + ")");
  }
});

test("팔레트 버튼 → 테이블 툴바", async () => {
  await open("so"); const [t] = await ids("table"), r = await rect(t);
  const d = await drag('[data-pal="button"]', r.x + r.w * 0.6, r.y + 14);
  assert.equal(d.parent + "." + d.slot, "table.actions");
  assert.equal((await node(t)).children.actions.length, 4);
});
test("데이터 필드 → 테이블 컬럼 사이에 삽입", async () => {
  await open("so"); await p.click("#lt-data"); const cols = await ids("column"), r = await rect(cols[2]);
  const d = await drag('[data-field="SalesOrder.SalesPerson"]', ...at(r, 0.15, 0.4));
  assert.deepEqual([d.parent, d.slot, d.index], ["table", "columns", 2]);
  const t = await node((await ids("table"))[0]);
  assert.equal(t.children.columns[2].props.field, "SalesPerson");
});
test("다른 데이터의 필드는 테이블에 넣지 않고 이유를 알려준다", async () => {
  await open("so"); await p.click("#lt-data"); const cols = await ids("column"), r = await rect(cols[2]);
  await drag('[data-field="SalesOrderItem.Quantity"]', ...at(r, 0.15, 0.4));
  const t = await node((await ids("table"))[0]);
  assert.equal(t.children.columns.length, 6);
});
test("필드 → 필터바", async () => {
  await open("so"); await p.click("#lt-data"); const f = await ids("filterField"), r = await rect(f[1]);
  const d = await drag('[data-field="SalesOrder.DeliveryDate"]', ...at(r, 0.9, 0.7));
  assert.equal(d.parent, "filterBar"); assert.equal((await node((await ids("filterBar"))[0])).children.fields[2].props.field, "DeliveryDate");
});
test("여러 필드 체크 후 폼 그룹으로", async () => {
  await open("so"); await page(1); await p.click("#lt-data"); const g = await ids("formGroup"), r = await rect(g[0]);
  await p.locator('[data-field="SalesOrder.TotalAmount"] input').check(); await p.locator('[data-field="SalesOrder.OverallStatus"] input').check();
  const d = await drag('[data-field="SalesOrder.TotalAmount"] .fl', ...at(r, 0.3, 0.95));
  assert.equal(d.parent, "formGroup"); assert.equal((await node(g[0])).children.fields.length, 6);
});
test("데이터 전체 → 빈 페이지: 형태 선택 메뉴 → 폼", async () => {
  await open("so"); await ev(() => { UXD.P.commit("x", (q) => { q.pages.push({ id: "page_x", name: "빈", floorplan: "freestyle", entity: "", root: UXD.P.reId(UXD.newPageRoot("freestyle", null, "빈")) }); UXD.state.pageId = "page_x"; }); UXD.emit("page"); }); await settle();
  await p.click("#lt-data"); const r = await rect((await ids("dynamicPage"))[0]);
  await drag('[data-pal="ent-SalesOrder"]', ...at(r, 0.5, 0.5));
  await p.waitForSelector(".menu"); await p.click('.menu button:has-text("폼")'); await settle();
  const f = await ids("form"); assert.equal(f.length, 1); assert.equal((await ids("field")).length, 10);
});
test("오브젝트 페이지에 차트를 놓으면 섹션이 자동 생성", async () => {
  await open("so"); await page(1); const s = await ids("section"), r = await rect(s[1]);
  const before = s.length;
  const root = (await ids("objectPage"))[0];
  const d = await ev(([root, s]) => { const o = UXD.canvas.rects().get(s).rect; const t = UXD.dnd.resolve({ kind: "new", type: "filterBar", props: {} }, o.left - 8, o.top + 4); return t && t.parent.type; }, [root, s[1]]);
  assert.equal(d, "objectPage");
  await drag('[data-pal="chart"]', r.x - 8, r.y + 4);
  const now = await ids("section"); assert.equal(now.length, before + 1);
});
test("입력 요소 → 폼: 폼 필드로 변환", async () => {
  await open("so"); await page(1); const f = await ids("field"), r = await rect(f[1]);
  await drag('[data-pal="i-switch"]', r.x + 20, r.y + 4);
  const g = await node((await ids("formGroup"))[0]); assert.equal(g.children.fields.length, 5); assert.ok(g.children.fields.some((q) => q.props.control === "switch"));
});
test("캔버스에서 컬럼 순서 바꾸기", async () => {
  await open("so"); const c = await ids("column"), a = await rect(c[5]), b = await rect(c[1]);
  await drag({ x: a.x + a.w / 2, y: a.y + 10 }, b.x + 4, b.y + 10);
  assert.deepEqual((await ids("column")).slice(0, 3), [c[0], c[5], c[1]]);
});
test("컬럼 → 필터바: 원본은 두고 필터로 복사", async () => {
  await open("so"); const c = await ids("column"), a = await rect(c[3]), f = await rect((await ids("filterField"))[0]);
  await drag({ x: a.x + a.w / 2, y: a.y + 10 }, ...at(f, 0.9, 0.6));
  assert.equal((await ids("column")).length, 6); assert.equal((await ids("filterField")).length, 5);
});
test("구조 탭에서 끌어 섹션 순서 변경", async () => {
  await open("so"); await page(1); await p.click("#lt-tree"); const s = await ids("section");
  const b = await p.locator(`[data-tree="${s[0]}"]`).boundingBox();
  const el = p.locator(`[data-tree="${s[1]}"]`); await el.scrollIntoViewIfNeeded(); const b1 = await p.locator(`[data-tree="${s[0]}"]`).boundingBox(), a = await el.boundingBox();
  await drag({ x: a.x + 90, y: a.y + a.height / 2 }, b1.x + 90, b1.y + 3);
  assert.deepEqual(await ids("section"), [s[1], s[0]]);
});
test("Esc 로 드래그 취소", async () => {
  await open("so"); const [t] = await ids("table"), r = await rect(t);
  await drag('[data-pal="button"]', ...at(r, 0.5, 0.5), { esc: 1 }); assert.equal((await node(t)).children.actions.length, 3);
});
test("탭 안에 놓기 + 비활성 탭 전환", async () => {
  await open("approve"); const tb = await ids("tab"), r = await rect(tb[1]);
  await p.mouse.click(r.x + r.w / 2, r.y + r.h / 2); await settle();
  assert.equal(await ev(() => UXD.state.sel), tb[1]);
  const t2 = (await ids("table"))[1], rt = await rect(t2); assert.ok(rt, "두 번째 탭 내용 표시");
  const d = await drag('[data-pal="messageStrip"]', rt.x + rt.w * 0.4, rt.y + 3);
  assert.equal(d.parent, "tab"); assert.equal((await node(tb[1])).children.content.length, 2);
});
test("클릭으로 추가 (선택 위치 다음)", async () => {
  await open("blank"); await p.click('[data-pal="title"]'); await settle(); await p.click('[data-pal="messageStrip"]'); await settle(); await p.click('[data-pal="grid"]'); await settle(); await p.click('[data-pal="card"]'); await settle();
  const r = await node((await ids("dynamicPage"))[0]); assert.deepEqual(r.children.content.map((c) => c.type), ["title", "messageStrip", "grid"]); assert.equal(r.children.content[2].children.content[0].type, "card");
});
test("모든 팔레트 요소를 빈 페이지에 놓아도 렌더링 오류 없음", async () => {
  await open("blank"); const all = await ev(() => UXD.palette.flatMap((g) => g.items.map((i) => i.id)));
  const bad = [];
  for (const id of all) { await ev(() => UXD.actions.select(null)); const ok = await ev((id) => { const i = UXD.palette.flatMap((g) => g.items).find((x) => x.id === id); return !!UXD.dnd.add({ kind: "new", type: i.type, props: UXD.clone(i.props), label: i.label }); }, id); if (!ok) bad.push(id); await settle(); assert.ok(await ev(() => UXD.canvas.el.err.hidden), id + " 렌더링 실패"); }
  assert.deepEqual(bad, ["headerField", "wizardStep"], "이 페이지에 못 놓는 요소 (섹션은 패널로 바뀜): " + bad);
});
test("속성: 한글 입력 중 포커스 유지 + 캔버스 반영 + 실행취소 한 번", async () => {
  await open("so"); const [t] = await ids("table"); await ev((t) => UXD.actions.select(t), t);
  await p.fill("#p-title", ""); await p.focus("#p-title"); await p.keyboard.type("주문 현황판", { delay: 20 }); await settle();
  assert.equal(await ev(() => document.activeElement.id), "p-title");
  assert.ok((await p.locator(".design .sapMTitle").allTextContents()).some((x) => x.includes("주문 현황판")));
  await ev(() => document.activeElement.blur()); await p.keyboard.press("Control+z"); await settle(); assert.equal((await node(t)).props.title, "판매오더");
});
test("더블클릭 인라인 편집", async () => {
  await open("so"); const b = (await ids("button"))[1], r = await rect(b); await p.mouse.dblclick(...at(r, 0.5, 0.5)); await p.waitForSelector(".cv-inline"); await p.keyboard.type("신규 등록"); await p.keyboard.press("Enter"); await settle(); assert.equal((await node(b)).props.text, "신규 등록");
});
test("단축키: 복제·삭제·실행취소·다시실행·복사/붙여넣기", async () => {
  await open("dash"); const k = await ids("kpiTile"), r = await rect(k[0]); await p.mouse.click(...at(r, 0.5, 0.5)); await settle();
  await p.keyboard.press("Control+d"); await settle(); assert.equal((await ids("kpiTile")).length, 5);
  await p.keyboard.press("Delete"); await settle(); assert.equal((await ids("kpiTile")).length, 4);
  await p.keyboard.press("Control+z"); await settle(); assert.equal((await ids("kpiTile")).length, 5);
  await p.keyboard.press("Control+y"); await settle(); assert.equal((await ids("kpiTile")).length, 4);
  await p.keyboard.press("Control+c"); await page(1); await p.keyboard.press("Control+v"); await settle(); assert.equal((await ids("kpiTile")).length, 1);
});
test("필드 체크 목록으로 컬럼 추가/제거", async () => {
  await open("so"); await ev((t) => UXD.actions.select(t), (await ids("table"))[0]); await p.check("#pk-SalesPerson"); await settle(); await p.uncheck("#pk-DeliveryDate"); await settle();
  const c = (await node((await ids("table"))[0])).children.columns.map((q) => q.props.field); assert.ok(c.includes("SalesPerson") && !c.includes("DeliveryDate"));
});
test("데이터 추가 → 필드 이름 변경 시 화면 연결 유지", async () => {
  await open("so"); await ev(() => UXD.dialogs.entity("e_SalesOrder")); await p.fill("#fn1", "CustomerTitle"); await p.click("#enSave"); await settle();
  const c = (await node((await ids("table"))[0])).children.columns.map((q) => q.props.field); assert.ok(c.includes("CustomerTitle")); assert.deepEqual((await ev(() => UXD.validate(UXD.state.project))).filter((i) => i.sev === "error"), []);
});
test("새 데이터 만들기 + 입력 검증", async () => {
  await open("blank"); await p.click("#lt-data"); await p.click('#left button:has-text("데이터 추가")'); await p.click("#enSave"); assert.ok(await p.locator(".errline").innerText());
  await p.fill("#enLabel", "휴가 신청"); await p.click("#enSave"); assert.match(await p.locator(".errline").innerText(), /영문/);
  await p.fill("#enName", "LeaveRequest"); await p.click("#enAdd"); await p.keyboard.type("시작일"); await p.selectOption("#ft2", "date"); await p.click("#enSave"); await settle();
  const e = await ev(() => UXD.state.project.entities[0]); assert.equal(e.fields.length, 3); assert.equal(e.fields[2].type, "date");
});
test("엑셀 붙여넣기 해석", async () => {
  const r = await ev(() => [UXD.dialogs.parseTable("필드명\t기술명\t유형\t길이\t키\n요청번호\tREQ_NO\tCHAR\t10\tX\n요청일\tREQ_DATE\tDATS\n금액\tAMOUNT\tCURR(15,2)"), UXD.dialogs.parseTable("고객명\n주문일\n주문금액"), UXD.dialogs.parseTable("VBELN\t판매문서\tCHAR10\nERDAT\t생성일\tDATS")]);
  assert.deepEqual(r[0].map((f) => [f.name, f.label, f.type, !!f.key]), [["ReqNo", "요청번호", "string", true], ["ReqDate", "요청일", "date", false], ["Amount", "금액", "amount", false]]);
  assert.deepEqual(r[1].map((f) => [f.label, f.type]), [["고객명", "string"], ["주문일", "date"], ["주문금액", "amount"]]);
  assert.deepEqual(r[2].map((f) => [f.name, f.label, f.type]), [["Vbeln", "판매문서", "string"], ["Erdat", "생성일", "date"]]);
});
test("OData V4 $metadata 해석", async () => {
  const x = '<edmx:Edmx xmlns:edmx="http://docs.oasis-open.org/odata/ns/edmx" Version="4.0"><edmx:DataServices><Schema xmlns="http://docs.oasis-open.org/odata/ns/edm" Namespace="z"><EntityType Name="SalesOrderType"><Key><PropertyRef Name="ID"/></Key><Property Name="ID" Type="Edm.String" MaxLength="10" Nullable="false"/><Property Name="TotalAmount" Type="Edm.Decimal"/><Property Name="OrderDate" Type="Edm.Date"/><NavigationProperty Name="_Item" Type="Collection(z.ItemType)"/></EntityType><EntityType Name="ItemType"><Key><PropertyRef Name="No"/></Key><Property Name="No" Type="Edm.Int32"/><NavigationProperty Name="_Order" Type="z.SalesOrderType"/></EntityType><Annotations Target="z.SalesOrderType/ID"><Annotation Term="com.sap.vocabularies.Common.v1.Label" String="오더"/></Annotations></Schema></edmx:DataServices></edmx:Edmx>';
  const r = await ev((x) => UXD.dialogs.parseEdmx(x), x); assert.deepEqual(r.map((e) => [e.name, e._parent || "", e.fields.map((f) => f.type).join()]), [["SalesOrder", "", "string,amount,date"], ["Item", "SalesOrder", "integer"]]); assert.equal(r[0].fields[0].label, "오더");
});
test("새 페이지 7종 추가 + 렌더링", async () => {
  await open("so");
  for (const fp of ["listReport", "objectPage", "worklist", "overview", "wizard", "dialog", "freestyle"]) { await p.click("#btnAddPage"); await p.click(`[data-fp=${fp}]`); await p.click("#npAdd"); await settle(); assert.ok(await ev(() => UXD.canvas.el.err.hidden), fp); assert.equal(await ev(() => UXD.P.page().floorplan), fp); }
});
test("사용자 템플릿 저장 → 다른 앱에서 사용 (데이터도 함께)", async () => {
  await open("so"); await ev(() => UXD.storage.del("uxd.templates")); await ev((t) => UXD.actions.select(t), (await ids("table"))[0]); await p.click('#right button:has-text("템플릿으로 저장")'); await p.fill("#askv", "내 오더표"); await p.keyboard.press("Enter"); await settle();
  await open("blank"); await p.click("#lt-tpl"); await p.click('.myt .card:has-text("내 오더표")'); await settle();
  assert.equal((await ids("column")).length, 6); assert.deepEqual(await ev(() => UXD.state.project.entities.map((e) => e.name)), ["SalesOrder"]);
  await open("so"); await page(1); await ev(() => UXD.actions.select(null)); await p.click('#right button:has-text("템플릿으로 저장")'); await p.keyboard.press("Enter"); await open("blank"); await p.click("#lt-tpl"); await p.click('.myt .card:has-text("페이지 템플릿")'); await settle();
  assert.equal(await ev(() => UXD.state.project.pages.length), 2); assert.equal(await ev(() => UXD.P.page().floorplan), "objectPage");
});
test("블록 템플릿 전부 추가", async () => {
  await open("dash"); const n = await ev(() => UXD.blockTemplates.length);
  for (let i = 0; i < n; i++) { await ev(() => UXD.actions.select(null)); assert.ok(await ev((i) => { const t = UXD.blockTemplates[i]; return !!UXD.dnd.add({ kind: "block", make: t.make, label: t.label }); }, i)); await settle(); assert.ok(await ev(() => UXD.canvas.el.err.hidden)); }
});

const junkFn = () => { const o = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) { const t = w.currentNode; if (/^(null|undefined|NaN|false)$|\[object|undefined/.test(t.data.trim()) && !t.parentElement.closest("script,style,pre")) o.push(t.data.trim().slice(0, 60)); } return o; };
test("셸 화면 문구 점검: 모든 다이얼로그·탭·내보내기 탭에 찌꺼기 문구가 없고 내용이 있다", async () => {
  for (const t of ["so", "blank"]) {
    await open(t);
    for (const k of ["add", "data", "tree", "tpl"]) { await p.click("#lt-" + k); assert.deepEqual(await ev(junkFn), [], k); }
    for (const id of await ev(() => { const o = []; UXD.tree.walk(UXD.P.page().root, (n) => o.push(n.id)); return o; })) { await ev((id) => UXD.actions.select(id), id); assert.deepEqual(await ev(junkFn), [], id); }
    for (const b of ["#btnHome", "#btnName", "#btnHelp", "#btnCheck", "#btnAddPage"]) { await p.click(b); await p.waitForSelector("dialog[open]"); assert.deepEqual(await ev(junkFn), [], b); await ev(() => document.querySelectorAll("dialog").forEach((d) => d.closeWith())); }
    await p.click("#btnExport"); const n = await p.locator("dialog[open] [role=tab]").count(); assert.equal(n, t === "so" ? 5 : 4);
    for (let i = 0; i < n; i++) { const tab = p.locator("dialog[open] [role=tab]").nth(i); await tab.click(); assert.deepEqual(await ev(junkFn), [], "내보내기 탭 " + i); if (i < 4 && t === "so") assert.ok((await p.locator("dialog[open] pre").innerText()).length > 200, "내보내기 탭 내용 " + i); }
    await ev(() => document.querySelectorAll("dialog").forEach((d) => d.closeWith()));
  }
});

for (const seed of [1, 2, 3, 4]) test("무작위 조작 60회 (씨앗 " + seed + "): 렌더링·명세·왕복·실행취소가 깨지지 않음", async () => {
  await open(["so", "approve", "wizard", "dash"][seed - 1]);
  const start = await ev(() => JSON.stringify(UXD.state.project.pages)); let r = seed * 7919; const rnd = (n) => { r = (r * 1103515245 + 12345) % 2147483648; return Math.floor((r / 2147483648) * n); };
  for (let i = 0; i < 60; i++) {
    const did = await ev(([a, b, c, k]) => {
      const S = UXD.state, pgs = S.project.pages, nodes = []; if (k === 0) { UXD.actions.goPage(pgs[a % pgs.length].id); return "페이지 이동"; }
      UXD.tree.walk(UXD.P.page().root, (n) => nodes.push(n)); const n = nodes[a % nodes.length], m = nodes[b % nodes.length];
      if (k <= 4) { UXD.actions.select(n.id); const all = UXD.palette.flatMap((g) => g.items), it = all[c % all.length]; UXD.dnd.add({ kind: "new", type: it.type, props: UXD.clone(it.props), label: it.label }); return "추가 " + it.id; }
      if (k === 5) { UXD.actions.select(n.id); const bt = UXD.blockTemplates[c % UXD.blockTemplates.length]; UXD.dnd.add({ kind: "block", make: bt.make, label: bt.label }); return "블록 " + bt.id; }
      if (k === 6) { const o = UXD.canvas.rects().get(m.id); if (o && o.rect && n !== UXD.P.page().root) { const pl = { kind: "move", id: n.id, type: n.type }, t = UXD.dnd.resolve(pl, o.rect.left + o.rect.width * 0.4, o.rect.top + o.rect.height * 0.6); if (t) UXD.dnd.commit(pl, t); } return "이동 " + n.type + "→" + m.type; }
      if (k === 7 && n !== UXD.P.page().root) { UXD.actions.select(n.id); UXD.actions.remove(); return "삭제 " + n.type; }
      if (k === 8) { UXD.P.undo(); return "취소"; }
      if (k === 9) { UXD.actions.select(n.id); UXD.actions.duplicate(); return "복제 " + n.type; }
      return "-";
    }, [rnd(1000), rnd(1000), rnd(1000), rnd(10)]);
    await p.waitForTimeout(110); assert.ok(await ev(() => UXD.canvas.el.err.hidden), i + " " + did + ": " + (await ev(() => UXD.canvas.el.err.textContent)));
  }
  await settle();
  assert.equal(await ev(() => { const q = UXD.state.project, a = JSON.stringify(q); const ids = []; q.pages.forEach((g) => UXD.tree.walk(g.root, (n) => ids.push(n.id))); if (new Set(ids).size !== ids.length) return "ID 중복"; if (JSON.stringify(UXD.migrate(JSON.parse(a))) !== a) return "왕복 불일치"; const sp = UXD.spec(q); if (/undefined|\[object|NaN/.test(sp)) return "명세 찌꺼기 " + /.{30}(undefined|\[object|NaN).{20}/.exec(sp)[0]; UXD.package(q); return ""; }), "");
  await pv(); await p.click("#btnPreview"); await settle();
  await ev(() => { while (UXD.state.undo.length) UXD.P.undo(); }); assert.ok((await ev(() => JSON.stringify(UXD.state.project.pages))) === start, "실행취소로 처음 상태 복구");
});
test("키보드만으로 요소 추가·순서 변경", async () => {
  await open("dash"); await p.focus('[data-pal="messageStrip"]'); await p.keyboard.press("Enter"); await settle(); assert.equal((await ids("messageStrip")).length, 1);
  const k = await ids("kpiTile"); await ev((k) => { UXD.actions.select(k); document.activeElement.blur(); }, k[0]); await p.keyboard.press("Alt+ArrowDown"); await settle(); assert.equal((await ids("kpiTile"))[1], k[0]);
});

// ---------- 미리보기 ----------
const pv = async () => { await p.click("#btnPreview"); await p.waitForSelector("#pvApp .sapUiView", { timeout: 15000 }); await p.waitForTimeout(900); };
const vis = (t) => p.locator("#pvApp").getByRole("button", { name: t, exact: true }).locator("visible=true").first();
const okBox = async (c) => { await p.locator(c + ' button:visible').last().click(); await p.waitForSelector(c, { state: 'hidden' }); };
const toast = async (re) => { await p.waitForFunction((s) => [...document.querySelectorAll(".sapMMessageToast")].some((e) => new RegExp(s).test(e.textContent)), re, { timeout: 5000 }); };
test("미리보기: 조회 → 상세 → 편집 → 저장", async () => {
  await open("so"); await pv();
  await p.locator("#pvApp .sapMSF input").first().fill("한빛"); await vis("시작").click(); await p.waitForTimeout(400);
  assert.equal(await p.locator("#pvApp .sapMLIB:not(.sapMListTblHeader):visible").count(), 2);
  assert.ok((await p.locator("#pvApp").innerText()).includes("판매오더 (2)"));
  await vis("초기화").click(); await p.waitForTimeout(300);
  await p.locator("#pvApp tbody .sapMListTblRow:visible").nth(1).click(); await p.waitForTimeout(900);
  assert.ok((await p.locator("#pvApp").innerText()).includes("4500000135"));
  await vis("편집").click(); await p.waitForTimeout(500);
  const inp = p.locator("#pvApp .sapMInputBaseInner:visible").nth(0); await inp.fill("테스트고객"); await inp.press("Tab");
  await vis("저장").click(); await toast("저장"); await p.waitForTimeout(400);
  assert.ok((await p.locator("#pvApp").innerText()).includes("테스트고객"));
});
test("미리보기: 필수값 누락 저장 → 오류, 취소 → 원복", async () => {
  await open("so"); await page(1); await pv(); await vis("편집").click(); await p.waitForTimeout(400);
  const inp = p.locator("#pvApp .sapMInputBaseInner:visible").nth(0), old = await inp.inputValue(); await inp.fill(""); await inp.press("Tab"); await vis("저장").click();
  await p.waitForSelector(".sapMMessageBoxError"); await okBox(".sapMMessageBoxError"); await p.waitForTimeout(400);
  await vis("취소").click(); await p.waitForTimeout(400); assert.ok((await p.locator("#pvApp").innerText()).includes(old));
});
test("미리보기: 생성 → 취소하면 행이 남지 않음, 생성 → 저장하면 추가됨", async () => {
  await open("so"); await pv(); const cnt = () => ev(() => UXD.preview.model.getProperty("/SalesOrder").length), n0 = await cnt();
  await vis("생성").click(); await p.waitForTimeout(900); assert.equal(await cnt(), n0 + 1); await vis("취소").click(); await p.waitForTimeout(700); assert.equal(await cnt(), n0);
  await vis("생성").click(); await p.waitForTimeout(900); const i = p.locator("#pvApp .sapMInputBaseInner:visible").nth(0); await i.fill("신규고객"); await i.press("Tab");
  await vis("행 추가").click(); await p.waitForTimeout(400); const q = p.locator("#pvApp tbody .sapMListTblRow:visible .sapMInputBaseInner"); await q.nth(1).fill("펌프"); await q.nth(2).fill("5"); await q.nth(2).press("Tab");
  await vis("저장").click(); await toast("저장"); assert.equal(await cnt(), n0 + 1);
});
test("미리보기: 다이얼로그 필수 입력 → 액션", async () => {
  await open("so"); await page(1); await pv(); await vis("반려").click(); await p.waitForSelector(".sapMDialog"); await p.waitForTimeout(500);
  await p.locator(".sapMDialog button:has-text('반려')").click(); await p.waitForSelector(".sapMMessageBoxError"); await okBox(".sapMMessageBoxError"); await p.waitForTimeout(400);
  await p.locator(".sapMDialog textarea").fill("예산 초과"); await p.locator(".sapMDialog button:has-text('반려')").click(); await toast("반려되었습니다");
});
test("미리보기: 마법사 끝까지 진행", async () => {
  await open("wizard"); await pv(); await vis("새 요청").click(); await p.waitForTimeout(1200);
  const t = p.locator("#pvApp .sapMWizard .sapMInputBaseInner:visible").first(); await t.fill("노트북 구매"); await t.press("Tab");
  for (let i = 0; i < 3; i++) { await p.locator("#pvApp .sapMWizardNextButton:visible").last().click(); await p.waitForTimeout(700); }
  const amt = p.locator("#pvApp .sapMWizardStep").nth(2).locator("input.sapMInputBaseInner").first(); await amt.fill("500000"); await amt.press("Tab");
  await p.locator("#pvApp .sapMWizardStep textarea").first().fill("노후 교체"); await p.locator("#pvApp .sapMWizardStep textarea").first().press("Tab");
  await p.locator("#pvApp button:has-text('제출'):visible").click(); await p.waitForSelector(".sapMMessageBoxSuccess"); assert.match(await p.locator(".sapMMessageBoxSuccess").innerText(), /제출되었습니다/); await okBox(".sapMMessageBoxSuccess"); await p.waitForTimeout(500);
});
test("미리보기: 기준정보 표 편집 + 팝업 추가", async () => {
  await open("master"); await pv(); await vis("편집").click(); await p.waitForTimeout(500); assert.ok(await p.locator("#pvApp .sapMLIB.sapMListTblRow .sapMInputBaseInner:visible").count() > 20); await vis("저장").click(); await toast("저장"); await p.waitForTimeout(300);
  const n = await ev(() => UXD.preview.model.getProperty("/Material").length); await vis("추가").click(); await p.waitForSelector(".sapMDialog"); await p.waitForTimeout(600);
  await p.locator(".sapMDialog button:has-text('취소')").click(); await p.waitForTimeout(700); assert.equal(await ev(() => UXD.preview.model.getProperty("/Material").length), n, "취소하면 빈 행이 없어야 함");
});
test("미리보기: 분할 화면(FCL)", async () => {
  await open("split"); await pv(); await p.locator("#pvApp tbody .sapMListTblRow:visible").nth(2).click(); await p.waitForTimeout(1500);
  assert.equal(await ev(() => UXD.preview.nav.getLayout()), "TwoColumnsMidExpanded"); assert.ok(await p.locator("#pvApp .sapUxAPObjectPageLayout:visible").count());
});
test("미리보기: 승인함·대시보드·리포트 이동 + 값 도움말", async () => {
  await open("approve"); await pv(); await p.locator("#pvApp tbody .sapMListTblRow:visible").first().click(); await p.waitForTimeout(900); await vis("승인").click(); await p.waitForSelector(".sapMMessageBox"); await p.keyboard.press("Escape"); await p.waitForTimeout(400);
  await open("dash"); await pv(); await p.locator("#pvApp .sapMGT").first().click(); await p.waitForTimeout(900); assert.ok(await p.locator("#pvApp tbody .sapMListTblRow:visible").count());
  await p.locator("#pvApp .sapMInputBaseIcon:visible").first().click(); await p.waitForSelector(".sapMSelectDialog, .sapMDialog"); await p.waitForTimeout(500); await p.locator(".sapMDialog .sapMSLI").first().click(); await p.waitForTimeout(500); await vis("시작").click(); await p.waitForTimeout(400); assert.equal(await p.locator("#pvApp tbody .sapMListTblRow:visible").count(), 2);
  await open("report"); await pv(); assert.ok(await p.locator("#pvApp .sapUiTable").count());
});

// ---------- 내보내기 ----------
test("AI 전달: 명세 복사 + ZIP 받기 → 압축 해제 → 프로토타입 단독 실행", async () => {
  await open("so"); await p.click("#btnExport"); await p.click("#xCopy"); await p.waitForTimeout(200);
  const clip = await ev(() => navigator.clipboard.readText()); assert.match(clip, /^아래 UI 설계 명세/); assert.match(clip, /acceptOrder/);
  const [dl] = await Promise.all([p.waitForEvent("download"), p.click("#xZip")]); const dir = fs.mkdtempSync(path.join(os.tmpdir(), "uxd-")), z = path.join(dir, "a.zip"); await dl.saveAs(z);
  execSync(`python3 -I -c "import zipfile,sys;z=zipfile.ZipFile(sys.argv[1]);assert z.testzip() is None;z.extractall(sys.argv[2])" ${z} ${dir}/x`);
  const s = await L.serve(dir + "/x/prototype/webapp"), o = await L.open(); try {
    await o.p.goto(s.url); await o.p.waitForSelector(".sapMListTblRow", { timeout: 60000 }); await o.p.waitForTimeout(500); await o.p.locator(".sapMLIB.sapMListTblRow:not(.sapMListTblHeader)").first().click(); await o.p.waitForSelector(".sapUxAPObjectPageLayout"); await o.p.waitForTimeout(500); assert.ok((await o.p.locator("body").innerText()).includes("4500000132"));
    assert.deepEqual(o.log.filter((l) => !/unload|favicon/.test(l)), []);
  } finally { await o.b.close(); s.close(); fs.rmSync(dir, { recursive: true }); }
});
test("design.json 왕복 (내보내기 → 가져오기 동일)", async () => {
  for (const t of ["so", "approve", "wizard", "dash"]) { await open(t); const r = await ev(() => { const a = JSON.stringify(UXD.state.project); const b = JSON.stringify(UXD.migrate(JSON.parse(a))); return a === b; }); assert.ok(r, t); }
});
test("AI 가 만든 최소 JSON 가져오기 + 잘못된 JSON 안내", async () => {
  await open("blank");
  const min = { name: "휴가", entities: [{ name: "Leave", label: "휴가", fields: [{ name: "ID", label: "번호", key: true }, { name: "Start", label: "시작", type: "date" }] }], pages: [{ id: "list", name: "목록", floorplan: "listReport", entity: "Leave", root: { type: "dynamicPage", props: { title: "휴가" }, children: { content: [{ type: "table", props: { entity: "Leave", nav: "상세" }, children: { columns: [{ type: "column", props: { field: "ID" } }] } }] } } }, { id: "d", name: "상세", floorplan: "objectPage", entity: "Leave", root: { type: "objectPage", props: { titleField: "ID" } } }] };
  assert.ok(await ev((t) => UXD.dialogs.importJson(t), "설명입니다\n```json\n" + JSON.stringify(min) + "\n```")); await settle();
  assert.equal(await ev(() => UXD.state.project.pages[0].root.children.content[0].props.nav), "d"); assert.ok(await ev(() => UXD.canvas.el.err.hidden));
  for (const bad of ["{", "[]", '{"pages":[]}', '{"pages":[{"name":"a","root":{"type":"nope"}}]}', '{"pages":[{"name":"a","root":{"type":"dynamicPage","children":{"content":[{"type":"zzz"}]}}}]}']) assert.equal(await ev((t) => UXD.dialogs.importJson(t), bad), false);
});
test("특수문자·중괄호·HTML 문구가 화면과 XML 을 깨지 않음", async () => {
  await open("so"); const s = `{/x} <b>"굵게"</b> & \\ '따옴표' {= 1+1 }`;
  await ev(([t, b, s]) => { UXD.actions.setProp(t, "title", s); UXD.actions.setProp(b, "text", s); UXD.actions.setProp(b, "message", s); }, [(await ids("table"))[0], (await ids("button"))[0], s]); await settle();
  assert.ok(await ev(() => UXD.canvas.el.err.hidden)); assert.ok((await p.locator(".design .sapMTitle").allTextContents()).some((x) => x.includes(s)));
  await pv(); assert.ok((await p.locator("#pvApp").innerText()).includes(s));
});
test("새로고침 후 자동 저장된 설계 복원", async () => {
  await open("so"); await ev(() => UXD.P.commit("n", (q) => { q.name = "복원 확인"; })); await p.reload(); await p.waitForFunction(() => window.UXD && UXD.state.project, null, { timeout: 60000 }); await settle(); assert.equal(await ev(() => UXD.state.project.name), "복원 확인");
});
test("페이지 삭제 → 연결 해제 → 실행취소로 복구", async () => {
  await open("so"); await ev(() => UXD.actions.delPage("page_detail")); await settle(); assert.ok((await ev(() => UXD.validate(UXD.state.project))).some((i) => /대상 페이지/.test(i.msg))); await p.keyboard.press("Control+z"); await settle(); assert.equal(await ev(() => UXD.state.project.pages.length), 3); assert.equal(await ev(() => UXD.state.project.pages[0].root.children.content[0].props.nav), "page_detail");
});
test("태블릿·휴대폰 크기 렌더링", async () => {
  await open("so"); for (const d of ["phone", "tablet", "desktop"]) { await p.click(`[data-dev=${d}]`); await settle(); for (let i = 0; i < 3; i++) { await page(i); const over = await ev(() => { const f = UXD.canvas.el.frame.getBoundingClientRect(), o = []; UXD.canvas.rects().forEach((v, k) => { if (v.rect && v.rect.right > f.right + 3) o.push(k); }); return o; }); assert.deepEqual(over, [], d + " 페이지 " + i); } }
});
test("어두운 테마 전환", async () => { await open("so"); await ev(() => { UXD.P.commit("t", (q) => { q.settings.theme = "sap_horizon_dark"; }); UXD.actions.theme(); }); await p.waitForTimeout(1500); assert.equal(await ev(() => UXD.ui5.Theming.getTheme()), "sap_horizon_dark"); await open("so"); await p.waitForTimeout(800); });

const SH = process.env.UXD_SHARD, JOBS = +process.env.JOBS || 6;
if (!only && !SH) {
  const { spawn } = require("child_process"); let bad = 0, left = JOBS;
  for (let i = 0; i < JOBS; i++) { let out = ""; const c = spawn(process.execPath, [__filename], { env: { ...process.env, UXD_SHARD: i + "/" + JOBS } }); c.stdout.on("data", (d) => { out += d; }); c.stderr.on("data", (d) => { out += d; }); c.on("close", (code) => { if (code) bad++; process.stdout.write(out.replace(/\n+(실패 \d+건|전체 통과)\n$/, "\n")); if (!--left) { console.log(bad ? "\n실패 있음" : `\n전체 통과 (${tests.length}건)`); process.exit(bad ? 1 : 0); } }); }
} else (async () => {
  const s = URL_ ? { url: URL_, close() {} } : await L.serve(L.root); base = s.url;
  const o = await L.open(); p = o.p; log = o.log; p.setDefaultTimeout(8000); let fail = 0;
  await p.goto(base); await p.waitForSelector(".tpl", { timeout: 90000 });
  for (const [ix, [n, f]] of tests.entries()) {
    if (only ? !n.includes(only) : ix % +SH.split("/")[1] !== +SH.split("/")[0]) continue;
    const l0 = log.length;
    try { await f(); const junk = await ev(junkFn); assert.deepEqual(junk, [], "화면에 코드 찌꺼기가 보임"); const nl = [...new Set(log.slice(l0))].filter((x) => !/unload is not allowed|favicon/.test(x)); if (nl.length) { console.log("경고  " + n + "\n      " + nl.slice(0, 4).join("\n      ").slice(0, 900)); fail += nl.some((x) => /^(error|pageerror|failed|[45]\d\d)/.test(x)) ? 1 : 0; } else console.log("통과  " + n); }
    catch (e) { fail++; console.log("실패  " + n + "\n      " + String(e.message).split("\n").slice(0, 12).join("\n      ")); await p.screenshot({ path: path.join(os.tmpdir(), "uxd-fail-" + ix + ".png") }).catch(() => {}); await ev(() => { document.querySelectorAll(".menu").forEach((m) => m.remove()); document.querySelectorAll("dialog").forEach((d) => d.closeWith()); }).catch(() => {}); if (!(await ev(() => !!UXD.state).catch(() => 0))) { await p.goto(base); await p.waitForTimeout(3000); } }
  }
  console.log(fail ? `\n실패 ${fail}건` : "\n전체 통과"); await o.b.close(); s.close(); process.exit(fail ? 1 : 0);
})();
