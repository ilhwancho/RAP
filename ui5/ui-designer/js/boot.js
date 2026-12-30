/* UI5 모듈 로드 후 설계기 시작 */
sap.ui.require(["sap/ui/core/Lib"], async function (Lib) {
  "use strict";
  const msg = document.getElementById("bootMsg"), fail = (e) => { console.error(e); msg.textContent = "UI5 라이브러리를 불러오지 못했습니다. 네트워크를 확인하고 새로고침하세요. (" + (e && e.message ? e.message.split("\n")[0] : e) + ")"; };
  const libs = ["sap.m", "sap.f", "sap.uxap", "sap.ui.layout", "sap.ui.table", "sap.ui.unified"];
  const req = (d) => new Promise((ok, no) => sap.ui.require(d, (...a) => ok(a), no));
  try {
    let n = 0;
    await Promise.all(libs.map((l) => Lib.load({ name: l }).then(() => { msg.textContent = `UI5 라이브러리를 불러오는 중… ${++n}/${libs.length}`; })));
    const [XMLView, JSONModel, IconPool, Theming, InstanceManager] = await req(["sap/ui/core/mvc/XMLView", "sap/ui/model/json/JSONModel", "sap/ui/core/IconPool", "sap/ui/core/Theming", "sap/m/InstanceManager"]);
    // 첫 렌더링이 끊기지 않도록 자주 쓰는 모듈을 미리 로드
    await req(["sap/ui/model/type/Date", "sap/ui/model/type/Time", "sap/ui/model/type/DateTime", "sap/ui/model/type/Float", "sap/ui/model/type/Currency", "sap/f/cards/Header", "sap/f/cards/NumericHeader", "sap/ui/layout/cssgrid/CSSGrid", "sap/ui/table/rowmodes/Fixed", "sap/ui/layout/form/ColumnLayout"]);
    const Runtime = UXD.runtimeFactory(...(await req(UXD.runtimeDeps)));
    UXD.boot({ XMLView, JSONModel, IconPool, Theming, InstanceManager, Runtime });
  } catch (e) { fail(e); }
}, function (e) { document.getElementById("bootMsg").textContent = "UI5를 불러오지 못했습니다: " + e.message; });
