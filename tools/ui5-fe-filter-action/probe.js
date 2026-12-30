// 연산자별로 필터바 조건을 넣고, FilterBar.getConditions() 와 테이블 row binding 필터를 덤프
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage({ viewport: { width: 1400, height: 900 } });
  p.on('console', m => { if (m.type()==='error') console.log('  CONSOLE', m.text().slice(0,200)); });
  const reqs = []; p.on('request', r => { if (/SalesOrder\?/.test(r.url()) || /\$batch/.test(r.url())) reqs.push(r.postData() || r.url()); });
  await p.goto('http://127.0.0.1:8767/index.html');
  await p.waitForFunction(() => window.sap && sap.ui.require('sap/ui/core/Element') && sap.ui.require('sap/ui/core/Element').registry.filter(x => x.isA('sap.ui.mdc.Table')).length, null, { timeout: 150000 });
  await p.waitForTimeout(6000);
  const cases = JSON.parse(process.argv[2]);
  for (const c of cases) {
    reqs.length = 0;
    const r = await p.evaluate(async (c) => {
      const E = sap.ui.require("sap/ui/core/Element");
      const all = E.registry.filter(x => true);
      const fb = all.find(x => x.isA("sap.ui.mdc.FilterBar"));
      const tbl = all.find(x => x.isA("sap.ui.mdc.Table"));
      const cur = fb.getFilterConditions(); const next = {};
      Object.keys(cur).forEach(k => { if (k.startsWith("$")) next[k] = cur[k]; });
      for (const [f, conds] of Object.entries(c)) next[f] = conds.map(x => Object.assign({ validated: "NotValidated" }, x));
      fb.setFilterConditions(next);
      await fb.triggerSearch();
      await new Promise(r => setTimeout(r, 4000));
      const bd = tbl.getRowBinding();
      const dump = f => f.aFilters ? { and: f.bAnd, f: f.aFilters.map(dump) } : { p: f.sPath, op: f.sOperator, v1: f.oValue1, v2: f.oValue2, cs: f.bCaseSensitive };
      return { ids: { fb: fb.getId(), tbl: tbl.getId() }, cond: fb.getFilterConditions(),
        app: bd.getFilters("Application").map(dump), ctl: bd.getFilters("Control").map(dump),
        url: decodeURIComponent(bd.getDownloadUrl()), count: bd.getHeaderContext().getProperty("$count") };
    }, c);
    console.log('=== CASE', JSON.stringify(c)); console.log(JSON.stringify(r, null, 1));
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
