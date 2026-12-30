/* 테스트 공용: 정적 서버 + 브라우저 + 로그 수집 */
const http = require("http"), fs = require("fs"), path = require("path"), { chromium } = require("playwright");
const T = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".xml": "application/xml", ".woff2": "font/woff2", ".properties": "text/plain" };
exports.serve = (dir) => new Promise((r) => { const s = http.createServer((q, a) => { const f = path.join(dir, decodeURIComponent(q.url.split("?")[0]).replace(/\/$/, "/index.html")); fs.readFile(f, (e, b) => { if (e) { a.writeHead(404); a.end(); } else { a.writeHead(200, { ...(process.env.UXD_CSP && f.endsWith("index.html") && dir === process.env.UXD_ROOT ? { "content-security-policy": process.env.UXD_CSP } : {}), "content-type": T[path.extname(f)] || "application/octet-stream" }); a.end(b); } }); }).listen(0, "127.0.0.1", () => r({ url: `http://127.0.0.1:${s.address().port}/`, close: () => s.close() })); });
/** 콘솔 오류/경고와 실패한 요청을 모은다 */
exports.open = async (o) => {
  o = o || {};
  const b = await chromium.launch(), c = await b.newContext({ viewport: { width: o.w || 1440, height: o.h || 900 }, acceptDownloads: true, hasTouch: !!o.touch, permissions: ["clipboard-read", "clipboard-write"], ...o.ctx });
  const p = await c.newPage(), log = [];
  p.on("console", (m) => { if (["error", "warning"].includes(m.type())) log.push(m.type() + ": " + m.text()); });
  p.on("pageerror", (e) => log.push("pageerror: " + e.message));
  // UXD_REC=파일: 요청한 UI5 리소스 주소를 기록 (tools/bundle.js 가 사용)
  if (process.env.UXD_REC) c.on("response", (q) => { const m = /sdk\.openui5\.org\/[^/]+\/(resources\/[^?]+)/.exec(q.url()); if (m && q.ok()) fs.appendFileSync(process.env.UXD_REC, m[1] + "\n"); });
  p.on("requestfailed", (q) => log.push("failed: " + q.url()));
  p.on("response", (q) => { if (q.status() >= 400) log.push(q.status() + ": " + q.url()); });
  return { b, c, p, log };
};
/** UXD_ROOT=배포본 폴더, UXD_CSP=보안 정책 으로 배포본을 같은 테스트로 검증 */
exports.root = process.env.UXD_ROOT || path.join(__dirname, "..");
