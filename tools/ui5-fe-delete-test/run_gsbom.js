// GSCM BOM 체크 앱 (ZUI_CIH_GSBOMCHK_O4) LR → OP 스크린샷. 사용: MAN=gsbom.json 로 fwd.py 띄운 뒤 node run_gsbom.js <출력폴더>
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch({ proxy: { server: process.env.HTTPS_PROXY, bypass: '127.0.0.1' } });
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 } });
  p.on('console', m => { if (m.type() === 'error') console.log('CONSOLE', m.text().slice(0, 300)); });
  await p.goto('http://127.0.0.1:8766/index.html');
  await p.getByText('GSCM BOM Checks').first().waitFor({ timeout: 90000 }).catch(async e => { await p.screenshot({ path: out + '/gsbom_fail.png' }); throw e; });
  await p.waitForTimeout(8000);
  await p.screenshot({ path: out + '/gsbom_lr.png' });
  await p.goto("http://127.0.0.1:8766/index.html#/GsBomCheck('GS0011')");
  await p.waitForTimeout(12000);
  await p.screenshot({ path: out + '/gsbom_op.png', fullPage: true });
  const txt = await p.evaluate(() => document.body.innerText);
  console.log(txt.slice(0, 3000));
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
