/* 앱 본체: 상단바, 명령, 단축키, 미리보기, 부팅 */
(function () {
  "use strict";
  const UXD = window.UXD, h = UXD.h, T = UXD.tree, S = UXD.state, P = UXD.P, C = UXD.canvas;
  const $ = (id) => document.getElementById(id);
  let clip = null, app = null;

  const A = (UXD.actions = {
    select(id, o) {
      if (S.sel === id && !(o && o.force)) { UXD.emit("select", o); return; }
      S.sel = id;
      const re = id ? A.openTabs(id) : false;
      if (re) C.render();
      UXD.emit("select", o || {});
    },
    /** 선택 요소가 보이도록 조상 탭을 활성화. 바뀌었으면 true */
    openTabs(id) {
      const path = T.path(P.page().root, id); let ch = false;
      path.forEach((n, i) => { if (n.type === "tab") { const t = path[i - 1]; if ((S.tab[t.id] || t.children.tabs[0].id) !== n.id) ch = true; S.tab[t.id] = n.id; } });
      return ch;
    },
    cur() { return S.sel && P.page() ? T.find(P.page().root, S.sel) : null; },
    selectParent() { const f = A.cur(); if (f && f.parent) A.select(f.parent.id); else A.select(null); },
    setProp(id, k, v, typing) {
      P.commit("속성 변경", () => { const f = T.find(P.page().root, id); if (!f || f.node.props[k] === v) return false; f.node.props[k] = v; }, typing ? id + k : null);
    },
    remove() {
      const f = A.cur(); if (!f || !f.parent) return;
      const nm = UXD.nodeName(S.project, P.page(), f.node), lb = UXD.types[f.node.type].label;
      P.commit("삭제", () => { const l = f.parent.children[f.slot]; l.splice(f.index, 1); S.sel = (l[f.index] || l[f.index - 1] || f.parent).id; });
      UXD.emit("select");
      UXD.toast(`${lb} '${nm}' 삭제됨`, "", { label: "실행취소", fn: () => P.undo() });
    },
    duplicate() { const f = A.cur(); if (!f || !f.parent) return; P.commit("복제", () => { const c = P.reId(UXD.clone(f.node)); f.parent.children[f.slot].splice(f.index + 1, 0, c); S.sel = c.id; }); UXD.emit("select"); },
    nudge(d) { const f = A.cur(); if (!f || !f.parent) return; P.commit("순서 변경", () => { const l = f.parent.children[f.slot], j = f.index + d; if (j < 0 || j >= l.length) return false; l.splice(f.index, 1); l.splice(j, 0, f.node); }); },
    copy() { const f = A.cur(); if (!f || !f.parent) return; const e = UXD.gen(S.project, P.page(), true).entityOf(f.node); clip = { n: UXD.clone(f.node), ent: e && e.id }; if (e && UXD.types[f.node.type].props.some((q) => q.k === "entity") && !clip.n.props.entity) clip.n.props.entity = e.id; UXD.toast(`${UXD.types[f.node.type].label} 복사됨`); },
    paste() {
      if (!clip) { UXD.toast("복사한 요소가 없습니다.", "warn"); return; }
      const c = clip.n;
      if (UXD.types[c.type].bound && c.props.field && clip.ent) { UXD.dnd.add({ kind: "fields", entity: clip.ent, names: [c.props.field], label: UXD.types[c.type].label }); return; }
      UXD.dnd.add({ kind: "block", label: UXD.types[c.type].label, make: () => [UXD.clone(c)] });
    },
    wrap(type) { const f = A.cur(); if (!f || !f.parent) return; P.commit("감싸기", () => { const w = P.make(type, {}, [f.node]); w.id = P.newId(type); f.parent.children[f.slot].splice(f.index, 1, w); S.sel = w.id; }); UXD.emit("select"); },
    focusNote() { document.body.classList.add("right-open"); setTimeout(() => { const n = $("p-note"); if (n) { n.scrollIntoView({ block: "center" }); n.focus(); } }, 0); },
    async saveTemplate() {
      const f = A.cur(), page = !f || !f.parent, pg = P.page(), n = page ? pg.root : f.node;
      const name = await UXD.ask("템플릿으로 저장", "템플릿 이름", page ? pg.name : UXD.nodeName(S.project, pg, n), "저장");
      if (!name) return;
      UXD.userTpl.capture(name, [n], page, pg);
      UXD.panels.show("tpl"); UXD.toast(`'${name}' 템플릿을 저장했습니다. 다른 설계에서도 쓸 수 있습니다.`);
    },
    goPage(id) { if (id === S.pageId || !P.page(id)) return; S.pageId = id; S.sel = null; if (S.mode === "preview") A.setMode("design"); UXD.emit("page"); },
    async renamePage(id) { const p = P.page(id), v = await UXD.ask("페이지 이름", "이름", p.name); if (v) P.commit("페이지 이름", () => { P.page(id).name = v; }); },
    dupPage(id) { P.commit("페이지 복제", (p) => { const s = P.page(id), c = UXD.clone(s); c.id = P.newId("page"); c.name = UXD.uniqueName(s.name + " 복사본", p.pages.map((q) => q.name)); P.reId(c.root); p.pages.splice(p.pages.indexOf(s) + 1, 0, c); S.pageId = c.id; S.sel = null; }); },
    delPage(id) {
      const pg = P.page(id); let used = 0;
      P.commit("페이지 삭제", (p) => { p.pages = p.pages.filter((q) => q.id !== id); p.pages.forEach((q) => T.walk(q.root, (n) => { for (const k of ["nav", "target"]) if (n.props[k] === id) { n.props[k] = ""; used++; } })); if (S.pageId === id) { S.pageId = p.pages[0].id; S.sel = null; } });
      UXD.toast(`'${pg.name}' 페이지 삭제됨` + (used ? ` · 연결 ${used}곳이 해제되었습니다` : ""), "", { label: "실행취소", fn: () => P.undo() });
    },
    zoom(d) { const st = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.25, 1.5]; if (d === 0) C.zoom = "fit"; else { const c = C.scale; C.zoom = d > 0 ? st.find((z) => z > c + 0.01) || 1.5 : [...st].reverse().find((z) => z < c - 0.01) || 0.3; } C.fit(); if (app) previewFit(); },
    device(k) { C.device = k; C.zoom = "fit"; C.fit(); C.render(); if (app) previewFit(); topbar(); },
    theme() { const t = S.project.settings.theme; document.documentElement.dataset.dark = t.endsWith("dark") ? "1" : ""; if (UXD.ui5.Theming.getTheme() !== t) UXD.ui5.Theming.setTheme(t); setTimeout(() => { C.dirty(); C.paint(); }, 600); },
    async setMode(m) { const ts = $("toasts"); if (ts) ts.replaceChildren();
      if (S.mode === m) return;
      S.mode = m; document.body.dataset.mode = m;
      if (app) { UXD.ui5.InstanceManager.closeAllDialogs(); UXD.ui5.InstanceManager.closeAllPopovers(); app.destroy(); app = null; }
      UXD.fill($("pvHost"));
      topbar();
      if (m === "preview") {
        C.clear();
        await startPreview();
      } else { document.body.classList.remove("left-open", "right-open"); UXD.emit("page"); }
    }
  });

  // ---------- 미리보기 ----------
  async function startPreview() {
    const cfg = UXD.appConfig(S.project), my = S.project, ui = UXD.ui5;
    const pg = P.page();
    // 현재 페이지부터 보여주되, 다이얼로그면 시작 화면 위에 연다
    if (pg.floorplan !== "dialog") cfg.start = pg.id;
    cfg.data = UXD.mockData(my);
    cfg.xml = (p) => UXD.pageXml(my, my.pages.find((q) => q.id === p.id));
    const host = $("pvHost"), box = h("div", { class: "pv-app", id: "pvApp" });
    UXD.put(host, box); previewFit();
    try {
      app = ui.Runtime.start(cfg, box);
      UXD.preview = app;
      await app.ready;
      if (pg.floorplan === "dialog" && app) await app.openDialog(pg.id);
    } catch (e) { console.error("[UXD preview]", e); UXD.toast("미리보기를 열지 못했습니다: " + e.message, "error"); }
  }
  function previewFit() {
    const d = UXD.devices[C.device], b = $("pvApp"), host = $("pvHost"); if (!b) return;
    const H = host.clientHeight - 32, W = host.clientWidth - 32, desk = C.device === "desktop", hh = desk ? Math.max(H, 560) : d.h, w = desk ? Math.max(W, 1000) : d.w, k = Math.min(1, W / w, H / hh);
    Object.assign(b.style, { width: w + "px", height: hh + "px", transform: `scale(${k})`, marginInline: `${(w * k - w) / 2}px` });
    b.classList.toggle("dev", !desk);
  }

  // ---------- 상단바 ----------
  function topbar() {
    if (!S.project) return;
    const b = (id, ic, title, fn, o) => h("button", { type: "button", class: "tbtn", id, title, "aria-label": title, onclick: fn, ...o }, UXD.icon(ic));
    const pv = S.mode === "preview", iss = UXD.validate(S.project).filter((i) => i.sev !== "info").length;
    UXD.fill($("top"), ...[
      h("button", { type: "button", class: "home", id: "btnHome", title: "설계 열기 / 새로 만들기", onclick: () => UXD.dialogs.start() }, UXD.icon("menu2"), h("span", {}, "열기")),
      h("button", { type: "button", class: "pname", id: "btnName", title: "앱 설정", onclick: () => UXD.dialogs.settings() }, h("b", {}, S.project.name), h("small", { id: "saved" }, savedTxt)),
      h("div", { class: "tg" }, b("btnUndo", "undo", "실행취소 (Ctrl+Z)" + (S.undo.length ? " — " + S.undo[S.undo.length - 1].label : ""), () => doUndo(1), { disabled: !S.undo.length || pv }), b("btnRedo", "redo", "다시 실행 (Ctrl+Y)", () => doUndo(0), { disabled: !S.redo.length || pv })),
      h("div", { class: "seg dark", role: "radiogroup", "aria-label": "화면 크기" }, Object.entries(UXD.devices).map(([k, d]) => h("button", { type: "button", role: "radio", "aria-checked": String(C.device === k), title: d.label, "aria-label": d.label, "data-dev": k, onclick: () => A.device(k) }, UXD.icon({ desktop: "sys-monitor", tablet: "ipad", phone: "iphone" }[k])))),
      pv ? null : h("div", { class: "tg zoom" }, b("btnZo", "zoom-out", "축소", () => A.zoom(-1)), h("button", { type: "button", class: "tbtn zt", id: "zt", title: "화면에 맞춤", onclick: () => A.zoom(0) }, Math.round(C.scale * 100) + "%"), b("btnZi", "zoom-in", "확대", () => A.zoom(1))),
      h("span", { class: "gap" }),
      h("button", { type: "button", class: "tbtn wide", id: "btnCheck", onclick: () => UXD.dialogs.check(), title: "설계 점검" }, UXD.icon("inspection"), h("span", {}, "점검"), iss ? h("i", { class: "cnt" }, String(iss)) : null),
      b("btnHelp", "sys-help", "사용 방법 (?)", () => UXD.dialogs.help()),
      h("button", { type: "button", class: "tbtn wide pv" + (pv ? " on" : ""), id: "btnPreview", "aria-pressed": String(pv), onclick: () => A.setMode(pv ? "design" : "preview") }, UXD.icon(pv ? "edit" : "media-play"), h("span", {}, pv ? "편집으로 돌아가기" : "미리보기")),
      h("button", { type: "button", class: "cta", id: "btnExport", onclick: () => UXD.dialogs.export() }, "AI로 앱 만들기")].filter(Boolean));
  }
  const doUndo = (u) => { const l = u ? P.undo() : P.redo(); if (l) UXD.toast((u ? "실행취소: " : "다시 실행: ") + l); };
  let savedTxt = "자동 저장됨";
  UXD.on("saved", (ok) => { savedTxt = ok ? "자동 저장됨" : "이 브라우저에 저장할 수 없음"; const s = $("saved"); if (s) { s.textContent = savedTxt; s.classList.toggle("bad", !ok); } if (!ok && !A._w) { A._w = 1; UXD.toast("브라우저 저장소를 쓸 수 없습니다. 창을 닫기 전에 'AI로 앱 만들기 > 설계 원본'을 저장하세요.", "error"); } });
  UXD.on("zoom", () => { const z = $("zt"); if (z) z.textContent = Math.round(C.scale * 100) + "%"; });

  // ---------- 화면 갱신 ----------
  const renderSoon = UXD.debounce(() => C.render(), 60);
  const slow = UXD.debounce(() => { topbar(); if (UXD.panels.left === "tree") UXD.panels.renderLeft(); }, 200);
  UXD.on("change", () => {
    renderSoon();
    // 입력 중인 오른쪽 패널은 다시 그리지 않는다 (한글 조합·커서 보호)
    const ae = document.activeElement, typing = ae && $("right").contains(ae) && (ae.tagName === "TEXTAREA" || (ae.tagName === "INPUT" && !["checkbox", "radio"].includes(ae.type)));
    if (!typing) UXD.panels.renderRight();
    UXD.panels.renderPages($("pages"));
    if (["data", "tpl"].includes(UXD.panels.left)) UXD.panels.renderLeft();
    slow();
  });
  UXD.on("select", (o) => {
    UXD.panels.renderRight(); C.paint();
    if (UXD.panels.left === "tree") { UXD.panels.renderLeft(); const r = document.querySelector(".tr.on"); if (r && !(o && o.from === "tree")) r.scrollIntoView({ block: "nearest" }); }
    if (o && o.from === "tree" && S.sel) C.reveal(S.sel);
  });
  UXD.on("page", () => { UXD.panels.renderPages($("pages")); UXD.panels.renderRight(); if (UXD.panels.left !== "add") UXD.panels.renderLeft(); C.el.scroll.scrollTop = 0; C.render(); topbar(); });
  UXD.on("open", () => { document.body.classList.add("ready"); if (S.mode === "preview") A.setMode("design"); A.theme(); topbar(); UXD.panels.renderLeft(); UXD.emit("page"); });
  UXD.on("closed", () => { document.body.classList.remove("ready"); C.clear(); });
  UXD.on("created", () => { if (!UXD.storage.get("uxd.seen")) { UXD.storage.set("uxd.seen", 1); UXD.toast("왼쪽에서 요소를 끌어다 놓거나, 화면을 클릭해 오른쪽에서 바꿔보세요.", "", { label: "사용 방법", fn: () => UXD.dialogs.help() }); } });
  window.addEventListener("storage", (e) => { if (S.project && e.key === "uxd.p." + S.project.id && e.newValue) UXD.toast("다른 탭에서 같은 설계가 수정되었습니다.", "warn", { label: "최신으로 불러오기", fn: () => P.open(JSON.parse(e.newValue)) }); });

  // ---------- 단축키 ----------
  window.addEventListener("keydown", (e) => {
    if (!S.project || document.querySelector("dialog[open]") || UXD.dnd.active) return;
    const t = e.target, typing = t.matches && t.matches("input:not([type=checkbox]),textarea,select,[contenteditable]");
    const mod = e.ctrlKey || e.metaKey, k = e.key.toLowerCase(), code = e.code;
    const go = (fn) => { e.preventDefault(); fn(); };
    if (mod && code === "KeyP") return go(() => A.setMode(S.mode === "preview" ? "design" : "preview"));
    if (S.mode === "preview") return;
    if (mod && code === "KeyS") return go(() => { P.saveNow(); UXD.toast("저장되었습니다. (변경할 때마다 자동 저장됩니다)"); });
    if (typing) return;
    if (mod && code === "KeyZ") return go(() => doUndo(!e.shiftKey));
    if (mod && code === "KeyY") return go(() => doUndo(0));
    if (mod && code === "KeyC" && !String(getSelection())) return go(A.copy);
    if (mod && code === "KeyX") return go(() => { A.copy(); A.remove(); });
    if (mod && code === "KeyV") return go(A.paste);
    if (mod && code === "KeyD") return go(A.duplicate);
    if (mod) return;
    if (k === "delete" || k === "backspace") return go(A.remove);
    if (k === "escape") return go(A.selectParent);
    if (e.altKey && (k === "arrowup" || k === "arrowleft")) return go(() => A.nudge(-1));
    if (e.altKey && (k === "arrowdown" || k === "arrowright")) return go(() => A.nudge(1));
    if (k === "?" || k === "f1") return go(() => UXD.dialogs.help());
    if (k === "enter" && S.sel && C.el.scroll.contains(t)) { const o = C.rects().get(S.sel); if (o) go(() => C.inline(o)); }
  });

  // ---------- 부팅 ----------
  UXD.boot = function (ui5) {
    UXD.ui5 = ui5;
    UXD.put(document.head, h("style", {}, UXD.appCss()));
    UXD.panels.init($("left"), $("right"));
    C.init($("canvas"));
    new ResizeObserver(previewFit).observe($("pvHost"));
    $("mLeft").addEventListener("click", () => { document.body.classList.remove("right-open"); document.body.classList.toggle("left-open"); });
    $("mRight").addEventListener("click", () => { document.body.classList.remove("left-open"); document.body.classList.toggle("right-open"); });
    document.body.dataset.mode = "design";
    $("boot").remove();
    const last = UXD.storage.get("uxd.last"), p = last && P.load(last);
    if (p) { try { P.open(p); return; } catch (e) { console.error(e); } }
    UXD.dialogs.start();
  };
})();
