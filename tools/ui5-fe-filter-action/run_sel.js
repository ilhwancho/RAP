// SelectionAction(selectByFilter) E2E: 필터 케이스별로 조건 적용 → "필터 행 전송" 클릭 → 보낸 바디(ExpectedCount/_Selection)와 결과 출력
// 사용: NODE_PATH=$(npm root -g) node run_sel.js '<cases JSON>'   (케이스: {conds:{필드:[{operator,values}]}, search:"..."})
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
  const sent = []; p.on('request', r => { const d = r.postData(); if (d && /selectByFilter/.test(d)) sent.push(d); });
  // $batch 응답 안의 액션 결과: HTTP 상태 + sap-messages 헤더 / 에러 메시지
  const resp = []; p.on('response', async r => { if (!/\$batch/.test(r.url())) return; try { const b = await r.text();
    if (!/ZD_CIH_SOFilterResult|SABP_BEHV|selectByFilter/.test(b)) return;
    const st = (b.match(/HTTP\/1\.1 (\d{3})/) || [])[1]; const sm = (b.match(/sap-messages: (.*)/i) || [])[1]; const em = (b.match(/"message":"([^"]*)"/) || [])[1];
    resp.push(`status=${st}` + (sm ? ` sap-messages=${sm.trim()}` : '') + (em && st !== '200' ? ` error="${em}"` : '')); } catch (e) {} });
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
    resp.length = 0;
    await p.locator('button:has-text("필터 행 전송")').first().click();
    // 결과 표시: FE 토스트(성공 메시지) / FE 메시지 다이얼로그(백엔드 오류) / MessageBox(프론트 사전 검사)
    const ui = p.locator('.sapMMessageToast, .sapMDialog').last();
    await ui.waitFor({ timeout: 60000 }); await p.waitForTimeout(500);
    const kind = await ui.evaluate(e => e.classList.contains('sapMMessageToast') ? 'TOAST' : e.classList.contains('sapMMessageBox') ? 'MESSAGEBOX' : 'FE-DIALOG');
    const txt = kind + ': ' + (await ui.innerText()).replace(/\s+/g, ' ').trim();
    await p.screenshot({ path: `${__dirname}/shot-sel-${++i}.png` });
    if (kind !== 'TOAST') { await p.keyboard.press('Escape'); }
    await p.waitForTimeout(3500);   // 토스트 사라질 때까지
    console.log('=== CASE', i, JSON.stringify(c));
    console.log('  $filter  :', info.url, '| 화면 $count(draft 포함):', info.shown);
    sent.forEach(d => { const m = d.match(/\{"ExpectedCount".*\}/); console.log('  sent     :', m ? m[0] : d.slice(0, 300)); });
    resp.forEach(x => console.log('  response :', x));
    console.log('  result   :', txt);
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
