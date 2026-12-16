// 초기 화면 버튼 동작 (SelectionAction): Go 전 / 조건 없음 / 필터바만 바꾸고 Go 안 누름 / Go 후 / 0건
// 사용: MAN=manifest.json|manifest_noload.json 로 fwd.py 를 띄운 뒤 NODE_PATH=$(npm root -g) node run_initial.js
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
  const sent = []; p.on('request', r => { const d = r.postData(); if (d && /selectByFilter/.test(d)) sent.push((d.match(/\{"ExpectedCount".*\}/) || [d.slice(0, 200)])[0]); });
  await p.goto('http://127.0.0.1:8767/index.html');
  await p.locator('button:has-text("필터 행 전송")').first().waitFor({ timeout: 150000 });
  await p.waitForTimeout(6000);
  const show = async (label, answer) => {
    const st = await p.evaluate(() => { const E = sap.ui.require("sap/ui/core/Element"); const t = E.registry.filter(x => x.isA("sap.ui.mdc.Table"))[0];
      const bd = t.getRowBinding(); return { binding: !!bd, rows: bd ? bd.getLength() : null, filter: bd ? decodeURIComponent(bd.getDownloadUrl()).replace(/.*\$filter=/, '').replace(/&.*/, '') : null }; });
    const btn = p.locator('button:has-text("필터 행 전송")').first();
    const en = await btn.isEnabled();
    sent.length = 0;
    let txt = '(no UI)';
    if (en) { await btn.click(); const ui = p.locator('.sapMMessageToast, .sapMDialog').last();
      try { await ui.waitFor({ timeout: 30000 }); await p.waitForTimeout(400); txt = (await ui.innerText()).replace(/\s+/g, ' ').trim();
        if (answer === 'OK' && await ui.locator('button:has-text("OK")').count()) { await ui.locator('button:has-text("OK")').first().click(); txt += ' → OK'; await p.waitForTimeout(3000);
          const t2 = p.locator('.sapMMessageToast, .sapMDialog').last(); try { await t2.waitFor({ timeout: 20000 }); txt += ' → ' + (await t2.innerText()).replace(/\s+/g, ' ').trim(); } catch (e) {} }
        else { await p.keyboard.press('Escape'); } } catch (e) {} await p.waitForTimeout(3500); }
    console.log('===', label); console.log('  table   :', JSON.stringify(st), 'button enabled:', en); sent.forEach(s => console.log('  sent    :', s)); console.log('  result  :', txt);
  };
  await show('초기 화면 (조건 없음)');
  await p.evaluate(() => { const fb = sap.ui.require("sap/ui/core/Element").registry.filter(x => x.isA("sap.ui.mdc.FilterBar"))[0];
    const c = fb.getFilterConditions(); c.CustomerID = [{ operator: "EQ", values: ["ZCIHNOLIM"], validated: "NotValidated" }]; fb.setFilterConditions(c); });
  await p.waitForTimeout(1500);
  await show('필터바 CustomerID=ZCIHNOLIM 입력, Go 안 누름');
  await p.evaluate(async () => { await sap.ui.require("sap/ui/core/Element").registry.filter(x => x.isA("sap.ui.mdc.FilterBar"))[0].triggerSearch(); });
  await p.waitForTimeout(4000);
  await show('Go 누른 뒤');
  await p.evaluate(async () => { const fb = sap.ui.require("sap/ui/core/Element").registry.filter(x => x.isA("sap.ui.mdc.FilterBar"))[0];
    const c = fb.getFilterConditions(); c.CustomerID = [{ operator: "EQ", values: ["NOPE"], validated: "NotValidated" }]; fb.setFilterConditions(c); await fb.triggerSearch(); });
  await p.waitForTimeout(4000);
  await show('조회 결과 0건');
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
