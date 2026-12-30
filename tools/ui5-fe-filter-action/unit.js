// FilterAction._toRanges 단위 테스트: 손으로 만든 sap.ui.model.Filter → range 행 / 에러
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage();
  await p.goto('http://127.0.0.1:8767/index.html');
  await p.waitForFunction(() => window.sap && sap.ui.require('sap/ui/core/Element') && sap.ui.require('sap/ui/core/Element').registry.filter(x => x.isA('sap.ui.mdc.Table')).length, null, { timeout: 150000 });
  const out = await p.evaluate(async () => {
    const [FA, F] = await new Promise(r => sap.ui.require(["zlrtest/ext/FilterAction", "sap/ui/model/Filter"], (a, b) => r([a, b])));
    const mm = sap.ui.require("sap/ui/core/Element").registry.filter(x => x.isA('sap.ui.mdc.Table'))[0].getModel().getMetaModel();
    await mm.requestObject("/SalesOrder/");
    const L = (path, op, v1, v2, cs) => new F({ path, operator: op, value1: v1, value2: v2, caseSensitive: cs });
    const OR = (...a) => new F({ filters: a, and: false }), AND = (...a) => new F({ filters: a, and: true });
    const draft = OR(L("IsActiveEntity", "EQ", false), L("SiblingEntity/IsActiveEntity", "EQ", null));
    const cases = {
      "금액 BT + 부정 GE": [AND(AND(L("TotalAmount", "BT", "5000", "7000"), L("TotalAmount", "LT", "6500.5")), draft)],
      "포함 OR + AND 양성 2개": [AND(OR(L("CustomerID", "EQ", "A"), L("CustomerID", "StartsWith", "Z")), L("CustomerID", "Contains", "X"), L("CustomerID", "LE", "M"))],
      "편집상태 = 내 draft": [AND(L("CustomerID", "EQ", "A"), L("IsActiveEntity", "EQ", false))],
      "대소문자 무시": [L("Description", "Contains", "demo", undefined, false)],
      "필드 간 OR": [OR(L("CustomerID", "EQ", "A"), L("Description", "EQ", "B"))],
      "내비게이션 경로": [L("_Item/ProductID", "EQ", "P1")],
      "OR 그룹 2개": [AND(OR(L("CustomerID", "EQ", "A"), L("CustomerID", "EQ", "B")), OR(L("CustomerID", "EQ", "C"), L("CustomerID", "EQ", "D")))],
      "Any 람다": [new F({ path: "_Item", operator: "Any", variable: "i", condition: L("i/ProductID", "EQ", "P") })],
      "timestamp 타입": [L("LocalLastChangedAt", "GT", "2026-01-01T00:00:00Z")],
    };
    const res = {};
    for (const [k, f] of Object.entries(cases)) { try { res[k] = JSON.stringify(FA._toRanges(f, mm).ranges); } catch (e) { res[k] = "ERROR " + e.message; } }
    return res;
  });
  for (const [k, v] of Object.entries(out)) console.log(k.padEnd(22), v);
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
