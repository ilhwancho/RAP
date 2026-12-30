/* 휴대폰(터치) 점검: 탭으로 추가, 길게 눌러 끌기, 속성 편집, 미리보기, 내보내기 */
const L = require("./lib.js"), assert = require("assert");
(async () => {
  const s = await L.serve(L.root), { b, p, log } = await L.open({ w: 390, h: 844, touch: true }); p.setDefaultTimeout(8000);
  const ev = (f, a) => p.evaluate(f, a), cnt = (t) => ev((t) => { let n = 0; UXD.tree.walk(UXD.P.page().root, (x) => { if (x.type === t) n++; }); return n; }, t);
  let bad = 0; const step = async (n, f) => { try { await f(); console.log("통과  " + n); } catch (e) { bad++; console.log("실패  " + n + " — " + e.message.slice(0, 300)); await p.screenshot({ path: require("os").tmpdir() + "/uxd-touch-" + bad + ".png" }); } };
  await p.goto(s.url); await p.waitForSelector(".tpl", { timeout: 60000 }); await p.waitForTimeout(1200);
  await step("시작 화면에서 템플릿 열기", async () => { await p.tap(".tpl"); await p.waitForTimeout(1800); assert.equal(await cnt("table"), 1); });
  await step("요소를 탭해서 추가", async () => { await p.tap("#mob button:nth-child(1)"); await p.waitForTimeout(400); await p.tap('[data-pal="messageStrip"]'); await p.waitForTimeout(700); assert.equal(await cnt("messageStrip"), 1); });
  await step("요소를 길게 눌러 캔버스로 끌기", async () => {
    if (!(await p.locator("#left").isVisible()) || !(await ev(() => document.body.className.includes("left") || document.querySelector("#left").getBoundingClientRect().top < innerHeight - 60))) { await p.tap("#mob button:nth-child(1)"); await p.waitForTimeout(400); }
    const el = p.locator('[data-pal="button"]'); await el.scrollIntoViewIfNeeded(); const r = await el.boundingBox(), c = await p.context().newCDPSession(p), x = r.x + 30, y = r.y + 15, n0 = await cnt("button");
    const t = (type, x, y) => c.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
    await t("touchStart", x, y); await p.waitForTimeout(600); await t("touchMove", x + 5, y - 20); await p.waitForTimeout(100);
    const q = await ev(() => { let id; UXD.tree.walk(UXD.P.page().root, (n) => { if (n.type === "table") id = n.id; }); UXD.canvas.dirty(); const o = UXD.canvas.rects().get(id).rect; return [o.left + o.width * 0.5, o.top + 8]; });
    for (let i = 1; i <= 6; i++) { await t("touchMove", x + ((q[0] - x) * i) / 6, y + ((q[1] - y) * i) / 6); await p.waitForTimeout(40); }
    await t("touchEnd"); await p.waitForTimeout(700); assert.equal(await cnt("button"), n0 + 1);
  });
  await step("속성 편집", async () => { await p.tap("#mob button:nth-child(2)"); await p.waitForTimeout(400); await p.fill("#p-text", "확인"); await p.waitForTimeout(400); });
  await step("미리보기에서 행 눌러 상세", async () => { await p.tap("#btnPreview"); await p.waitForTimeout(2000); await p.locator("#pvApp tbody .sapMListTblRow").first().tap(); await p.waitForTimeout(1500); assert.ok((await p.locator("#pvApp").innerText()).includes("4500000132")); await p.screenshot({ path: require("os").tmpdir() + "/uxd-touch-pv.png" }); });
  await step("AI 내보내기", async () => { await p.tap("#btnExport"); await p.waitForTimeout(500); assert.ok((await p.locator("dialog[open] pre").innerText()).length > 500); assert.ok(await ev(() => document.documentElement.scrollWidth <= innerWidth)); });
  await step("콘솔 오류 없음", async () => assert.deepEqual([...new Set(log)].filter((l) => !/unload|favicon/.test(l)), []));
  await b.close(); s.close(); process.exit(bad ? 1 : 0);
})();
