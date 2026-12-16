// SelectionAction(selectByFilter) E2E: 필터 케이스별로 조건 적용 → "필터 행 전송" 클릭 → 보낸 바디(ExpectedCount/_Selection)와 결과 출력
// 사용: NODE_PATH=$(npm root -g) node run_sel.js '<cases JSON>'   (케이스: {conds:{필드:[{operator,values}]}, search:"..."})
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
  const sent = []; p.on('request', r => { const d = r.postData(); if (d && /selectByFilter/.test(d)) sent.push(d); });
  await p.goto('http://127.0.0.1:8767/index.html');
  await p.waitForFunction(() => window.sap && sap.ui.require('sap/ui/core/Element') && sap.ui.require('sap/ui/core/Element').registry.filter(x => x.isA('sap.ui.mdc.Table')).length, null, { timeout: 150000 });
  await p.waitForTimeout(5000);
  const cases = JSON.parse(process.argv[2]);
  let i = 0;
  for (const c of cases) {
    sent.length = 0;
    await p.evaluate(async (c) => {
      const E = sap.ui.require("sap/ui/core/Element");
      const fb = E.registry.filter(x => x.isA("sap.ui.mdc.FilterBar"))[0];
      const tbl = E.registry.filter(x => x.isA("sap.ui.mdc.Table"))[0];
      const cur = fb.getFilterConditions(); const next = {};
      Object.keys(cur).forEach(k => { if (k.startsWith("$") && k !== "$search") next[k] = cur[k]; });
      for (const [f, conds] of Object.entries(c.conds || {})) next[f] = conds.map(x => Object.assign({ validated: "NotValidated" }, x));
      fb.setFilterConditions(next);
    }, c);
    const si = p.locator('.sapMSF input').first();          // 필터바 검색창
    if (await si.count()) { await si.fill(c.search || ''); await si.press('Enter'); await p.waitForTimeout(1500); }
    const info = await p.evaluate(async () => {
      const E = sap.ui.require("sap/ui/core/Element");
      const fb = E.registry.filter(x => x.isA("sap.ui.mdc.FilterBar"))[0];
      const tbl = E.registry.filter(x => x.isA("sap.ui.mdc.Table"))[0];
      await fb.triggerSearch();
      await new Promise(r => setTimeout(r, 4000));
      const bd = tbl.getRowBinding();
      const u = decodeURIComponent(bd.getDownloadUrl());
      return { url: (u.match(/\$search=[^&]*/) || [''])[0] + ' ' + u.replace(/.*\$filter=/, ''), shown: bd.getHeaderContext().getProperty("$count") };
    });
    await p.locator('button:has-text("필터 행 전송")').first().click();
    const dlg = p.locator('.sapMMessageBox').last(); await dlg.waitFor({ timeout: 60000 });
    const txt = (await dlg.innerText()).replace(/\s+/g, ' ').trim();
    await p.screenshot({ path: `${__dirname}/shot-sel-${++i}.png` });
    await dlg.locator('button').first().click(); await p.waitForTimeout(800);
    console.log('=== CASE', i, JSON.stringify(c));
    console.log('  $filter  :', info.url, '| 화면 $count(draft 포함):', info.shown);
    sent.forEach(d => { const m = d.match(/\{"ExpectedCount".*\}/); console.log('  sent     :', m ? m[0] : d.slice(0, 300)); });
    console.log('  result   :', txt);
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
