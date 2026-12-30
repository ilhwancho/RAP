/* 외부 CDN 없이 열리는 배포본 만들기: 설계기 + 실제로 쓰는 OpenUI5 리소스
 * 실행: NODE_PATH=$(npm root -g) node tools/bundle.js <출력 폴더>
 * 리소스 목록은 tools/ui5-resources.txt (UXD_REC=파일 node tests/e2e.js 로 다시 기록할 수 있다).
 * 확인: node tests/lib.js 의 serve 로 띄우거나 UXD_URL=<주소> node tests/e2e.js
 */
const fs = require("fs"), path = require("path"), { execFileSync } = require("child_process");
const root = path.join(__dirname, ".."), out = path.resolve(process.argv[2] || "dist"), V = "1.148.12", CDN = `https://sdk.openui5.org/${V}/`;
fs.mkdirSync(out, { recursive: true });
for (const d of ["css", "js"]) fs.cpSync(path.join(root, d), path.join(out, d), { recursive: true });
const html = fs.readFileSync(path.join(root, "index.html"), "utf8").replace(CDN + "resources/", "resources/");
if (html.includes("sdk.openui5.org")) throw new Error("부트스트랩 주소를 바꾸지 못했습니다");
fs.writeFileSync(path.join(out, "index.html"), html);
const list = fs.readFileSync(path.join(__dirname, "ui5-resources.txt"), "utf8").split("\n").filter(Boolean);
const cfg = list.map((f) => `url = "${CDN}${f}"\noutput = "${path.join(out, f)}"`).join("\n");
execFileSync("curl", ["-sSf", "--create-dirs", "--parallel", "--retry", "3", "-K", "-"], { input: cfg, stdio: ["pipe", "inherit", "inherit"] });
// .properties 를 서비스하지 않는 호스트(claude.ai artifact 등)가 있어 번역을 JS 하나로 묶는다
const tr = {}; for (const f of list.filter((x) => x.endsWith(".properties"))) { tr[f.replace("resources/", "")] = fs.readFileSync(path.join(out, f), "utf8"); fs.rmSync(path.join(out, f)); }
fs.writeFileSync(path.join(out, "resources", "i18n-preload.js"), `sap.ui.require.preload(${JSON.stringify(tr)}, "uxd.i18n");\n`);
fs.writeFileSync(path.join(out, "index.html"), html.replace('<script src="js/core.js">', '<script src="resources/i18n-preload.js"></script>\n<script src="js/core.js">'));
fs.writeFileSync(path.join(out, "resources", "LICENSE.txt"), `OpenUI5 ${V} (https://openui5.org) - Copyright SAP SE or an SAP affiliate company - Apache License 2.0\nhttps://www.apache.org/licenses/LICENSE-2.0\n`);
let n = 0, sz = 0; const w = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => { const f = path.join(d, e.name); if (e.isDirectory()) w(f); else { n++; sz += fs.statSync(f).size; } }); w(out);
console.log(`${out}: 파일 ${n}개, ${(sz / 1048576).toFixed(1)} MB`);
