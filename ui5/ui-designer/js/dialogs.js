/* 다이얼로그 · 메뉴 · 토스트 · 파일 입출력 */
(function () {
  "use strict";
  const UXD = window.UXD, h = UXD.h, T = UXD.tree, S = UXD.state, P = UXD.P;
  const D = (UXD.dialogs = {});

  // ---------- 공통 ----------
  UXD.toast = function (msg, kind, act) {
    let box = document.getElementById("toasts");
    if (!box) UXD.put(document.body, (box = h("div", { id: "toasts", role: "status", "aria-live": "polite" })));
    while (box.children.length > 2) box.firstChild.remove();
    const t = h("div", { class: "toast " + (kind || "") }, h("span", {}, msg), act ? h("button", { type: "button", onclick: () => { t.remove(); act.fn(); } }, act.label) : null);
    UXD.put(box, t);
    setTimeout(() => t.remove(), kind === "error" ? 8000 : 4200);
  };
  function modal(title, body, foot, o) {
    o = o || {};
    const prev = document.activeElement;
    const d = h("dialog", { class: "dlg " + (o.cls || ""), "aria-label": title });
    const close = (v) => { if (!d.isConnected) return; d.close(); d.remove(); if (o.onClose) o.onClose(v); if (prev && prev.isConnected) prev.focus({ preventScroll: true }); };
    UXD.put(d, ...[h("header", {}, h("h2", {}, title), o.sticky ? null : h("button", { type: "button", class: "ibtn", "aria-label": "닫기", onclick: () => close() }, UXD.icon("decline"))), h("div", { class: "db" }, body), foot && foot.length ? h("footer", {}, foot) : null].filter(Boolean));
    d.addEventListener("cancel", (e) => { e.preventDefault(); if (!o.sticky) close(); });
    d.addEventListener("keydown", (e) => e.stopPropagation());
    let downOn = null;
    d.addEventListener("pointerdown", (e) => { downOn = e.target; });
    d.addEventListener("click", (e) => { if (e.target === d && downOn === d && !o.sticky && !o.keep) close(); });
    UXD.put(document.body, d); d.showModal();
    d.closeWith = close;
    return d;
  }
  UXD.modal = modal;
  UXD.confirm = (msg, ok) => new Promise((r) => { let v = false; const d = modal("확인", h("p", {}, msg), [h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", id: "dlgOk", onclick: () => { v = true; d.closeWith(); } }, ok || "확인")], { cls: "sm", onClose: () => r(v) }); d.querySelector("#dlgOk").focus(); });
  UXD.ask = (title, label, val, ok) => new Promise((r) => { let v = null; const i = h("input", { class: "in", id: "askv", value: val || "" }); const go = () => { if (!i.value.trim()) { i.classList.add("bad"); i.focus(); return; } v = i.value.trim(); d.closeWith(); }; i.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) go(); }); const d = modal(title, h("div", { class: "f" }, h("label", { for: "askv" }, label), i), [h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", onclick: go }, ok || "확인")], { cls: "sm", onClose: () => r(v) }); i.focus(); i.select(); });

  UXD.menu = function (x, y, title, items) {
    document.querySelectorAll(".menu").forEach((m) => m.remove());
    const prev = document.activeElement;
    const m = h("div", { class: "menu", role: "menu", "aria-label": title }, title ? h("p", {}, title) : null, items.map((i) => h("button", { type: "button", role: "menuitem", class: i.dng ? "dng" : "", onclick: () => { close(); i.fn(); } }, UXD.icon(i.icon || "circle-task"), h("span", {}, i.label, i.desc ? h("small", {}, i.desc) : null), i.key ? h("kbd", {}, i.key) : null)));
    const close = () => { m.remove(); window.removeEventListener("pointerdown", out, true); window.removeEventListener("keydown", key, true); if (prev && prev.isConnected) prev.focus({ preventScroll: true }); };
    const out = (e) => { if (!m.contains(e.target)) close(); };
    const key = (e) => { const b = [...m.querySelectorAll("button")], i = b.indexOf(document.activeElement); if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); e.stopPropagation(); b[(i + (e.key === "ArrowDown" ? 1 : b.length - 1)) % b.length].focus(); } };
    UXD.put(document.body, m);
    const r = m.getBoundingClientRect();
    m.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + "px"; m.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + "px";
    window.addEventListener("pointerdown", out, true); window.addEventListener("keydown", key, true);
    const f = m.querySelector("button"); if (f) f.focus({ preventScroll: true });
  };
  UXD.menuFor = function (n, x, y) {
    const A = UXD.actions, d = UXD.types[n.type];
    if (d.root) return UXD.menu(x, y, d.label, [{ label: "붙여넣기", icon: "paste", key: "Ctrl+V", fn: () => A.paste() }, { label: "AI 메모", icon: "notes", fn: () => A.focusNote() }, { label: "페이지를 템플릿으로 저장", icon: "copy", fn: () => A.saveTemplate() }]);
    UXD.menu(x, y, d.label, [{ label: "복사", icon: "copy", key: "Ctrl+C", fn: () => A.copy() }, { label: "붙여넣기", icon: "paste", key: "Ctrl+V", fn: () => A.paste() }, { label: "복제", icon: "duplicate", key: "Ctrl+D", fn: () => A.duplicate() }, { label: "상위 요소 선택", icon: "arrow-top", key: "Esc", fn: () => A.selectParent() }, ["table", "chart", "form", "list", "kpiTile", "card", "panel"].includes(n.type) && { label: "그리드로 감싸기", icon: "grid", fn: () => A.wrap("grid") }, { label: "AI 메모", icon: "notes", fn: () => A.focusNote() }, { label: "템플릿으로 저장", icon: "puzzle", fn: () => A.saveTemplate() }, { label: "삭제", icon: "delete", key: "Del", dng: 1, fn: () => A.remove() }].filter(Boolean));
  };

  // ---------- 파일/클립보드 ----------
  UXD.download = async function (name, data) {
    const blob = data instanceof Blob ? data : new Blob([data], { type: "text/plain;charset=utf-8" });
    try {
      if (window.claude && window.claude.use) {
        const dl = await Promise.race([window.claude.use("downloads"), new Promise((r) => setTimeout(() => r(null), 5000))]);
        if (dl) { await dl.save({ filename: name, data: blob }); UXD.toast(`'${name}' 저장을 요청했습니다.`); return true; }
        UXD.toast("이 화면에서는 파일로 저장할 수 없습니다. '복사' 버튼을 사용하세요.", "warn"); return false;
      }
      const u = URL.createObjectURL(blob), a = h("a", { href: u, download: name });
      UXD.put(document.body, a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 5000);
      UXD.toast(`'${name}' 파일을 내려받았습니다.`);
      return true;
    } catch (e) { if (e && e.code === "declined") { UXD.toast("저장을 취소했습니다."); return false; } UXD.toast("파일을 저장하지 못했습니다. '복사' 버튼을 사용하세요.", "error"); return false; }
  };
  UXD.copyText = async function (txt, msg) {
    try { await navigator.clipboard.writeText(txt); UXD.toast(msg || "복사했습니다."); return true; } catch (e) {
      const t = h("textarea", { style: { position: "fixed", opacity: "0" }, value: txt }), host = document.querySelector("dialog[open]") || document.body;
      UXD.put(host, t); t.select(); let ok = false; try { ok = document.execCommand("copy"); } catch (x) { /* */ } t.remove();
      UXD.toast(ok ? msg || "복사했습니다." : "복사가 차단되었습니다. 내용을 직접 선택해 복사하세요.", ok ? "" : "error"); return ok;
    }
  };
  UXD.pickFile = function (accept, fn) {
    const i = h("input", { type: "file", accept, style: { display: "none" } });
    i.addEventListener("change", async () => { if (i.files[0]) fn(await i.files[0].text(), i.files[0].name); i.remove(); });
    UXD.put(document.body, i); i.click();
  };

  // ---------- 시작 화면 ----------
  D.start = function () {
    const list = P.index(), sticky = !S.project;
    const open = (id) => { const p = P.load(id); if (!p) { UXD.toast("설계를 불러오지 못했습니다.", "error"); P.remove(id); return; } P.saveNow(); try { P.open(p); d.closeWith(); } catch (e) { UXD.toast(e.message, "error"); } };
    const recent = h("div", { class: "recent" });
    const draw = () => { const l = P.index(); UXD.fill(recent, ...(l.length ? [h("h3", {}, "내 설계"), h("ul", {}, l.map((p) => h("li", {}, h("button", { type: "button", class: "rec", onclick: () => open(p.id) }, h("b", {}, p.name), h("small", {}, `페이지 ${p.pages}개 · ${ago(p.updatedAt)}`)), h("button", { type: "button", class: "ibtn", title: "삭제", "aria-label": p.name + " 삭제", onclick: async () => { if (!(await UXD.confirm(`'${p.name}' 설계를 삭제할까요? 되돌릴 수 없습니다.`, "삭제"))) return; P.remove(p.id); if (S.project && S.project.id === p.id) { S.project = null; UXD.emit("closed"); d.closeWith(); D.start(); } else draw(); } }, UXD.icon("delete")))))] : [])); };
    draw();
    const body = h("div", { class: "start" }, h("div", {}, h("h3", {}, list.length ? "새로 만들기" : "어떤 화면부터 시작할까요?"), h("p", { class: "tip" }, "가장 비슷한 것을 고르면 완성된 예시가 열립니다. 이름과 필드를 바꿔 쓰면 됩니다."), h("div", { class: "tpls" }, UXD.appTemplates.map((t) => h("button", { type: "button", class: "tpl", "data-tpl": t.id, onclick: () => { P.saveNow(); const p = UXD.fromTemplate(t.id); p.name = UXD.uniqueName(p.name, P.index().map((q) => q.name)); P.open(p); d.closeWith(); UXD.emit("created"); } }, thumb(t.id), h("b", {}, t.label), h("small", {}, t.desc))))),
      h("aside", {}, recent, h("h3", {}, "가져오기"), h("div", { class: "prow col" }, h("button", { type: "button", class: "btn", onclick: () => UXD.pickFile(".json", (t) => { if (D.importJson(t)) d.closeWith(); }) }, "설계 파일 열기 (design.json)"), h("button", { type: "button", class: "btn", onclick: () => D.pasteJson(() => d.closeWith()) }, "AI가 만든 JSON 붙여넣기"))));
    const d = modal(sticky ? "UI5 화면 설계기" : "설계 열기 / 새로 만들기", body, [], { cls: "xl", sticky });
  };
  const ago = (t) => { if (!t) return ""; const m = Math.round((Date.now() - new Date(t)) / 60000); return m < 1 ? "방금 전" : m < 60 ? m + "분 전" : m < 1440 ? Math.floor(m / 60) + "시간 전" : new Date(t).toLocaleDateString("ko"); };
  /** 템플릿 미니어처 */
  function thumb(id) {
    const r = (x, y, w, hh, c, rx) => `<rect x="${x}" y="${y}" width="${w}" height="${hh}" rx="${rx || 1.5}" class="${c}"/>`;
    const lines = (y, n) => Array.from({ length: n }, (_, i) => r(8, y + i * 9, 104, 6, "a")).join("");
    const G = {
      so: r(8, 8, 40, 5, "t") + r(8, 18, 22, 6, "a") + r(34, 18, 22, 6, "a") + r(60, 18, 22, 6, "a") + r(96, 18, 16, 6, "p") + r(8, 30, 104, 5, "b") + lines(38, 4),
      approve: r(8, 8, 46, 5, "t") + r(8, 18, 24, 5, "p") + r(36, 18, 24, 5, "a") + lines(28, 4) + r(74, 66, 18, 6, "g") + r(95, 66, 17, 6, "r"),
      wizard: r(8, 8, 40, 5, "t") + [0, 1, 2, 3].map((i) => `<circle cx="${18 + i * 28}" cy="24" r="4.5" class="${i < 2 ? "p" : "a"}"/>`).join("") + r(8, 36, 50, 7, "a") + r(62, 36, 50, 7, "a") + r(8, 48, 50, 7, "a") + r(62, 48, 50, 7, "a") + r(8, 64, 22, 7, "p"),
      dash: [0, 1, 2, 3].map((i) => r(8 + i * 27, 8, 23, 17, "a", 3)).join("") + r(8, 30, 50, 42, "a", 3) + r(62, 30, 50, 42, "a", 3) + r(14, 52, 7, 15, "p") + r(25, 44, 7, 23, "p") + r(36, 48, 7, 19, "p") + r(47, 40, 7, 27, "p") + '<circle cx="87" cy="51" r="12" class="ring"/>',
      master: r(8, 8, 40, 5, "t") + r(92, 8, 20, 6, "p") + r(8, 20, 104, 5, "b") + [0, 1, 2, 3, 4].map((i) => r(8, 29 + i * 9, 30, 6, "o") + r(42, 29 + i * 9, 34, 6, "o") + r(80, 29 + i * 9, 32, 6, "o")).join(""),
      report: r(8, 8, 40, 5, "t") + [18, 30, 22, 34, 26, 14].map((v, i) => r(12 + i * 17, 46 - v * 0.8, 10, v * 0.8, "p")).join("") + r(8, 50, 104, 5, "b") + lines(58, 2),
      split: r(8, 8, 38, 64, "a", 3) + r(12, 13, 30, 5, "p") + r(12, 22, 30, 5, "o") + r(12, 31, 30, 5, "o") + r(12, 40, 30, 5, "o") + r(50, 8, 62, 64, "a", 3) + r(55, 13, 30, 5, "t") + r(55, 26, 24, 6, "o") + r(83, 26, 24, 6, "o") + r(55, 38, 24, 6, "o") + r(83, 38, 24, 6, "o"),
      blank: '<path d="M60 28v24M48 40h24" class="plus"/>'
    };
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 120 80"); s.setAttribute("aria-hidden", "true"); s.innerHTML = G[id] || G.blank;
    return s;
  }
  UXD.uniqueName = (n, names) => { if (!names.includes(n)) return n; let i = 2; while (names.includes(n + " " + i)) i++; return n + " " + i; };
  D.importJson = function (txt) {
    try {
      const m = /```(?:json)?\s*([\s\S]*?)```/.exec(txt);
      const p = UXD.migrate(JSON.parse(m ? m[1] : txt));
      if (P.load(p.id)) { p.id = UXD.uid(); p.name = UXD.uniqueName(p.name, P.index().map((q) => q.name)); }
      p.updatedAt = new Date().toISOString();
      if (S.project) P.saveNow();
      P.open(p); UXD.toast(`'${p.name}' 설계를 열었습니다.`); return true;
    } catch (e) { UXD.toast("가져오지 못했습니다: " + (e instanceof SyntaxError ? "JSON 형식이 올바르지 않습니다 — " + e.message : e.message), "error"); return false; }
  };
  D.pasteJson = function (done) {
    const t = h("textarea", { class: "in code", id: "pjson", rows: 12, placeholder: '{ "name": "...", "entities": [...], "pages": [...] }' });
    const d = modal("JSON 붙여넣기", h("div", {}, h("p", {}, "다른 AI 대화에서 초안을 만들고 싶다면, 아래 '요청문 복사'를 눌러 원하는 앱 설명과 함께 보내세요. 받은 JSON을 여기에 붙여넣으면 화면으로 열립니다."), h("button", { type: "button", class: "btn sm", onclick: () => UXD.copyText(UXD.schemaPrompt(), "요청문을 복사했습니다. AI 대화에 붙여넣고 맨 아래에 원하는 앱을 적으세요.") }, "AI 요청문 복사"), t), [h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", onclick: () => { if (D.importJson(t.value)) { d.closeWith(); if (done) done(); } } }, "열기")], { keep: 1 });
    t.focus();
  };
  /** AI 가 design.json 을 만들 수 있게 하는 스키마 설명 (요소 정의에서 자동 생성) */
  UXD.schemaPrompt = function () {
    const ty = Object.values(UXD.types).map((d) => `- ${d.type} (${d.label})${d.slots ? " slots: " + Object.entries(d.slots).map(([k, s]) => `${k}=[${Object.values(UXD.types).filter((q) => !q.root && UXD.accepts(s, q.type)).map((q) => q.type).join("|")}]`).join(", ") : ""}; props: ${d.props.map((q) => q.k + (q.opts ? "(" + (q.only || Object.keys(q.opts)).join("|") + ")" : ":" + q.kind)).join(", ") || "-"}`).join("\n");
    return `너는 SAP Fiori 화면 설계자다. 아래 스키마에 맞는 JSON 하나만 코드 블록으로 출력해라. 설명은 쓰지 마라.

최상위: { "name", "description", "settings": {"target":"fe-v4|fpm|freestyle","layout":"full|fcl","prefix":"Z"}, "entities": [], "pages": [] }
entity: { "name": 영문PascalCase, "label": 한글, "parent": 상위 entity name 또는 "", "fields": [] }
field: { "name": 영문PascalCase, "label", "type": ${Object.keys(UXD.fieldTypes).join("|")}, "key"?, "required"?, "readonly"?, "length"?, "unit"? (통화/단위 필드명 또는 "KRW"), "vh"? (값 도움말 CDS), "values"? [{ "key", "text", "state": None|Success|Warning|Error|Information }] }
page: { "id", "name", "floorplan": ${Object.keys(UXD.floorplans).join("|")}, "entity": entity name, "root": node }  — 첫 페이지가 시작 화면
floorplan 별 root.type: listReport/worklist/overview/freestyle=dynamicPage, objectPage=objectPage, wizard=wizardPage, dialog=dialogPage
node: { "type", "props": {}, "children": { slot이름: [node] }, "note"? 요구사항 메모 }  — id 는 생략 가능
props 의 target/nav 는 page id, entity 는 entity name, field 는 필드 name. 하위 엔티티 테이블은 상위 엔티티의 objectPage 안에 둔다.

요소 유형:
${ty}

만들 앱: `;
  };

  // ---------- 새 페이지 ----------
  D.newPage = function (o) {
    let fp = o.floorplan || "listReport", ent = o.entity || (P.page() && P.page().entity) || (S.project.entities[0] || {}).id || "", touched = false;
    const name = h("input", { class: "in", id: "npName" });
    const sug = () => { const e = P.entity(ent), l = e ? e.label : ""; return UXD.uniqueName(({ listReport: (l || "새") + " 목록", objectPage: (l || "새") + " 상세", worklist: (l || "새") + " 할 일", overview: "대시보드", wizard: (l || "새") + " 등록", dialog: (l || "새") + " 입력", freestyle: "새 페이지" })[fp], S.project.pages.map((p) => p.name)); };
    name.addEventListener("input", () => { touched = true; });
    const grid = h("div", { class: "fps", role: "radiogroup", "aria-label": "페이지 유형" });
    const draw = () => { UXD.fill(grid, ...Object.entries(UXD.floorplans).map(([k, f]) => h("button", { type: "button", class: "fp", role: "radio", "aria-checked": String(k === fp), "data-fp": k, onclick: () => { fp = k; draw(); } }, UXD.icon(f.icon), h("b", {}, f.label), h("small", {}, f.desc)))); if (!touched) name.value = sug(); };
    const es = h("select", { class: "in", id: "npEnt", onchange: () => { ent = es.value; draw(); } }, h("option", { value: "" }, "(데이터 없음)"), S.project.entities.map((e) => h("option", { value: e.id, selected: e.id === ent }, e.label)));
    const add = () => {
      const nm = name.value.trim() || sug();
      P.commit("페이지 추가", (p) => { const root = P.reId(UXD.newPageRoot(fp, P.entity(ent), nm, "")); const pg = { id: P.newId("page"), name: nm, floorplan: fp, entity: ent, root }; p.pages.push(pg); if (o.link) o.link(pg.id); S.pageId = pg.id; S.sel = null; });
      d.closeWith(); UXD.toast(`'${nm}' 페이지를 추가했습니다.`);
    };
    draw();
    const d = modal("페이지 추가", h("div", {}, grid, h("div", { class: "two" }, UXD.panels.row("데이터", es, "선택하면 필드가 채워진 상태로 만들어집니다."), UXD.panels.row("페이지 이름", name))), [h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", id: "npAdd", onclick: add }, "추가")], { cls: "lg", keep: 1 });
  };

  // ---------- 데이터(엔티티) 편집 ----------
  D.entity = function (id, done) {
    const src = id ? P.entity(id) : null;
    const e = src ? UXD.clone(src) : { id: "", name: "", label: "", parent: "", fields: [{ name: "ID", label: "번호", type: "string", key: true, length: 10 }, { name: "Name", label: "이름", type: "string", required: true, length: 40 }] };
    e.fields.forEach((f) => { f._o = f.name; });
    let tab = "f", sel = 0, autoName = !src;
    const body = h("div", { class: "ented" }), err = h("p", { class: "errline", role: "alert" });
    const nameOf = (l) => { const m = UXD.ident(l); return m ? m[0].toUpperCase() + m.slice(1) : ""; };
    const inp = (v, fn, o) => h("input", { class: "in", value: v === undefined ? "" : v, oninput: (ev) => fn(ev.target.value, ev.target), ...o });
    function draw(focus) {
      const st = body.querySelector(".ftw") ? body.querySelector(".ftw").scrollTop : 0;
      const f = e.fields[sel];
      UXD.fill(body, 
        h("div", { class: "three" }, UXD.panels.row("이름 (한글)", inp(e.label, (v) => { e.label = v; if (autoName && nameOf(v)) { e.name = nameOf(v); document.getElementById("enName").value = e.name; } }, { id: "enLabel", placeholder: "예: 구매요청" }), null, 1), UXD.panels.row("기술 이름 (영문)", inp(e.name, (v) => { e.name = v; autoName = false; }, { id: "enName", placeholder: "예: PurchaseRequest" }), null, 1),
          UXD.panels.row("상위 데이터", h("select", { class: "in", id: "enPar", onchange: (ev) => { e.parent = ev.target.value; } }, h("option", { value: "" }, "없음 (최상위)"), S.project.entities.filter((q) => q.id !== e.id && !isDesc(q, e)).map((q) => h("option", { value: q.id, selected: q.id === e.parent }, q.label + "의 하위 항목"))), "품목처럼 다른 데이터에 딸린 목록이면 선택")),
        h("div", { class: "seg wide", role: "tablist" }, [["f", "필드 " + e.fields.length], ["s", "샘플 데이터" + (e.rows ? " (직접 입력)" : "")], ["n", "메모" + (e.note ? " •" : "")]].map(([k, l]) => h("button", { type: "button", role: "tab", "aria-checked": String(tab === k), "aria-selected": String(tab === k), onclick: () => { tab = k; draw(); } }, l))),
        tab === "f" ? fields(f) : tab === "s" ? sample() : h("textarea", { class: "in", rows: 8, id: "enNote", placeholder: "예: 상태가 '승인'이면 수정할 수 없음. 요청 금액은 품목 합계로 자동 계산", value: e.note || "", oninput: (ev) => { e.note = ev.target.value; } }));
      const w = body.querySelector(".ftw"); if (w) w.scrollTop = st;
      if (focus) { const q = document.getElementById(focus); if (q) { q.focus(); if (q.select) q.select(); } }
    }
    const isDesc = (q, anc) => { let k = q, i = 0; while (k && k.parent && i++ < 20) { if (k.parent === anc.id) return true; k = P.entity(k.parent); } return false; };
    function fields(f) {
      const tb = h("tbody", {}, e.fields.map((q, i) => h("tr", { class: i === sel ? "on" : "", onfocusin: () => { if (sel !== i) { sel = i; body.querySelectorAll(".ftw tbody tr").forEach((r, j) => r.classList.toggle("on", j === i)); body.querySelector(".fdet").replaceWith(det(e.fields[i])); } } },
        h("td", {}, inp(q.label, (v) => { q.label = v; if (q._auto && nameOf(v)) { q.name = nameOf(v); document.getElementById("fn" + i).value = q.name; } }, { id: "fl" + i, "aria-label": "라벨" })), h("td", {}, inp(q.name, (v) => { q.name = v; q._auto = false; }, { id: "fn" + i, "aria-label": "기술 이름" })),
        h("td", {}, h("select", { class: "in", id: "ft" + i, "aria-label": "유형", onchange: (ev) => { q.type = ev.target.value; if (q.type === "status" && !q.values) q.values = [{ key: "1", text: "신규", state: "Information" }, { key: "2", text: "완료", state: "Success" }]; if (q.type === "amount" && !q.unit) q.unit = "KRW"; sel = i; draw("ft" + i); } }, Object.entries(UXD.fieldTypes).map(([k, t]) => h("option", { value: k, selected: k === q.type }, t.label)))),
        ["key", "required", "readonly"].map((k) => h("td", { class: "c" }, h("input", { type: "checkbox", "aria-label": { key: "키", required: "필수", readonly: "읽기 전용" }[k], checked: q[k], onchange: (ev) => { q[k] = ev.target.checked; } }))),
        h("td", { class: "c" }, h("button", { type: "button", class: "ibtn", "aria-label": q.label + " 위로", title: "위로", onclick: () => { if (i) { e.fields.splice(i - 1, 0, e.fields.splice(i, 1)[0]); sel = i - 1; draw(); } } }, UXD.icon("navigation-up-arrow")), h("button", { type: "button", class: "ibtn", "aria-label": q.label + " 삭제", title: "삭제", onclick: () => { e.fields.splice(i, 1); sel = Math.max(0, Math.min(sel, e.fields.length - 1)); draw(); } }, UXD.icon("delete"))))));
      return h("div", { class: "fwrap" }, h("div", {}, h("div", { class: "ftw" }, h("table", {}, h("thead", {}, h("tr", {}, ["라벨 (화면 표시)", "기술 이름", "유형", "키", "필수", "읽기전용", ""].map((t) => h("th", {}, t)))), tb)), h("button", { type: "button", class: "btn sm", id: "enAdd", onclick: () => { let k = e.fields.length + 1; while (e.fields.some((q) => q.name === "Field" + k)) k++; e.fields.push({ name: "Field" + k, label: "", type: "string", _auto: true, length: 40 }); sel = e.fields.length - 1; draw("fl" + sel); } }, "필드 추가")), det(f));
    }
    function det(f) {
      const b = h("div", { class: "fdet" });
      if (!f) return b;
      UXD.put(b, h("h3", {}, "'" + (f.label || f.name) + "' 세부"));
      if (["string", "status", "decimal", "text"].includes(f.type)) UXD.put(b, UXD.panels.row("길이", inp(f.length, (v) => { f.length = +v || undefined; }, { type: "number", min: 1, id: "fdLen" })));
      if (["amount", "quantity", "integer", "decimal"].includes(f.type)) UXD.put(b, UXD.panels.row(f.type === "amount" ? "통화" : "단위", inp(f.unit, (v) => { f.unit = v.trim() || undefined; }, { id: "fdUnit", list: "unitl", placeholder: f.type === "amount" ? "KRW 또는 통화 필드 이름" : "EA 또는 단위 필드 이름" }), "고정값이나, 단위를 담은 필드의 기술 이름"), h("datalist", { id: "unitl" }, [...(f.type === "amount" ? ["KRW", "USD", "EUR"] : ["EA", "KG", "BOX"]), ...e.fields.filter((q) => q.type === "string").map((q) => q.name)].map((v) => h("option", { value: v }))));
      if (["string", "status"].includes(f.type)) {
        const v = f.values || [];
        UXD.put(b, h("div", { class: "f" }, h("label", {}, "코드값 (드롭다운 선택지)"), v.map((q, i) => h("div", { class: "vrow" }, inp(q.key, (x) => { q.key = x; }, { "aria-label": "코드", placeholder: "코드" }), inp(q.text, (x) => { q.text = x; }, { "aria-label": "의미", placeholder: "의미" }), h("select", { class: "in", "aria-label": "색상", onchange: (ev) => { q.state = ev.target.value; } }, Object.entries(UXD.states).map(([k, l]) => h("option", { value: k, selected: k === (q.state || "None") }, l.replace(/\(.*/, "")))), h("button", { type: "button", class: "ibtn", "aria-label": "코드값 삭제", onclick: () => { v.splice(i, 1); if (!v.length) delete f.values; b.replaceWith(det(f)); } }, UXD.icon("decline")))), h("button", { type: "button", class: "btn sm", onclick: () => { f.values = v.concat({ key: String(v.length + 1), text: "", state: "None" }); b.replaceWith(det(f)); } }, "코드값 추가")));
        if (!v.length) UXD.put(b, UXD.panels.row("값 도움말 (CDS 뷰)", inp(f.vh, (x) => { f.vh = x.trim() || undefined; }, { id: "fdVh", placeholder: "예: I_Customer_VH", list: "vhl" }), "검색 팝업으로 고르게 하려면 입력. 모르면 '필요'라고만 적어도 됩니다."), h("datalist", { id: "vhl" }, ["I_Customer_VH", "I_Supplier_VH", "I_ProductVH", "I_PlantStdVH", "I_CompanyCodeStdVH", "I_CurrencyStdVH", "I_UnitOfMeasureStdVH", "I_BusinessUserVH", "I_CostCenterVH", "필요"].map((x) => h("option", { value: x }))));
      }
      UXD.put(b, UXD.panels.row("메모", h("textarea", { class: "in", rows: 2, id: "fdNote", placeholder: "예: 품목 금액 합계로 자동 계산", value: f.note || "", oninput: (ev) => { f.note = ev.target.value || undefined; } })));
      return b;
    }
    function sample() {
      const rows = e.rows || UXD.sampleRows(clean(), 5, 0), fs = e.fields;
      const edit = () => { if (!e.rows) { e.rows = rows.map((r) => Object.fromEntries(fs.map((f) => [f.name, r[f.name]]))); } };
      const conv = (f, v) => (f.type === "boolean" ? /^(true|예|y|1|x)$/i.test(v) : UXD.fieldTypes[f.type].num ? Number(String(v).replace(/,/g, "")) || 0 : v);
      return h("div", {}, h("p", { class: "tip" }, "실제와 비슷한 값을 넣으면 화면 검토가 쉬워지고 AI도 데이터 형식을 이해합니다. 엑셀에서 복사한 표를 첫 칸에 붙여넣을 수 있습니다."), h("div", { class: "ftw smp" }, h("table", {}, h("thead", {}, h("tr", {}, fs.map((f) => h("th", {}, f.label)), h("th", {}, ""))), h("tbody", {}, rows.map((r, i) => h("tr", {}, fs.map((f, c) => h("td", {}, h("input", { class: "in", "aria-label": f.label + " " + (i + 1) + "행", value: r[f.name] === undefined ? "" : f.type === "boolean" ? (r[f.name] ? "예" : "아니요") : r[f.name], onchange: (ev) => { edit(); e.rows[i][f.name] = conv(f, ev.target.value); }, onpaste: (ev) => { const t = ev.clipboardData.getData("text/plain"); if (!/[\t\n]/.test(t.trim())) return; ev.preventDefault(); edit(); t.replace(/\r/g, "").replace(/\n$/, "").split("\n").forEach((ln, di) => { const k = i + di; if (!e.rows[k]) e.rows[k] = Object.fromEntries(fs.map((q) => [q.name, conv(q, "")])); ln.split("\t").forEach((v, dc) => { const q = fs[c + dc]; if (q) e.rows[k][q.name] = conv(q, v.trim()); }); }); draw(); } }))), h("td", {}, h("button", { type: "button", class: "ibtn", "aria-label": i + 1 + "행 삭제", onclick: () => { edit(); e.rows.splice(i, 1); if (!e.rows.length) delete e.rows; draw(); } }, UXD.icon("delete")))))))), h("div", { class: "prow" }, h("button", { type: "button", class: "btn sm", onclick: () => { edit(); e.rows.push(Object.fromEntries(fs.map((q) => [q.name, conv(q, "")]))); draw(); } }, "행 추가"), e.rows ? h("button", { type: "button", class: "btn sm", onclick: () => { delete e.rows; draw(); } }, "자동 생성으로 되돌리기") : null));
    }
    const clean = () => { const c = UXD.clone(e); c.fields.forEach((f) => { delete f._o; delete f._auto; }); return c; };
    const save = () => {
      e.label = e.label.trim(); e.name = UXD.ident(e.name);
      const bad = (m, fid) => { err.textContent = m; if (tab !== "f" && fid && fid[0] === "f") { tab = "f"; draw(); } const q = document.getElementById(fid); if (q) { q.classList.add("bad"); q.focus(); } };
      if (!e.label) return bad("이름을 입력하세요.", "enLabel");
      if (!e.name) return bad("기술 이름은 영문으로 시작해야 합니다. 예: PurchaseRequest", "enName");
      if (S.project.entities.some((q) => q.id !== e.id && q.name.toLowerCase() === e.name.toLowerCase())) return bad("같은 기술 이름의 데이터가 이미 있습니다.", "enName");
      const seen = {};
      for (let i = 0; i < e.fields.length; i++) { const f = e.fields[i]; f.name = UXD.ident(f.name); if (!f.name) return bad(`${i + 1}번째 필드의 기술 이름을 영문으로 입력하세요.`, "fn" + i); if (!f.label) f.label = f.name; if (seen[f.name.toLowerCase()]) return bad(`기술 이름 '${f.name}' 이 중복됩니다.`, "fn" + i); seen[f.name.toLowerCase()] = 1; if (f.values) { f.values = f.values.filter((v) => v.key !== "" || v.text); if (!f.values.length) delete f.values; } }
      const ren = {}; e.fields.forEach((f) => { if (f._o && f._o !== f.name) ren[f._o] = f.name; });
      if (e.rows) e.rows = e.rows.map((r) => { const o = {}; Object.keys(r).forEach((k) => { o[ren[k] || k] = r[k]; }); return o; });
      const c = clean();
      Object.keys(ren).forEach((o) => c.fields.forEach((f) => { if (f.unit === o) f.unit = ren[o]; }));
      P.commit(src ? "데이터 편집" : "데이터 추가", (p) => {
        if (!src) { c.id = P.newId("ent"); p.entities.push(c); e.id = c.id; } else p.entities[p.entities.findIndex((q) => q.id === c.id)] = c;
        // 필드 이름이 바뀌면 화면의 연결도 함께 바꾼다
        if (Object.keys(ren).length) for (const pg of p.pages) { const g = UXD.gen(p, pg, true); T.walk(pg.root, (n) => { const ent = g.entityOf(n); if (!ent || ent.id !== c.id) return; for (const pr of UXD.types[n.type].props) if (pr.kind === "field" && ren[n.props[pr.k]]) n.props[pr.k] = ren[n.props[pr.k]]; }); }
        if (done) done(c.id);
      });
      d.closeWith(); UXD.toast(src ? "데이터를 저장했습니다." : `'${c.label}' 데이터를 추가했습니다. 왼쪽에서 화면으로 끌어다 놓으세요.`);
      if (!src) UXD.panels.show("data");
    };
    const used = () => { let c = 0; S.project.pages.forEach((pg) => { if (pg.entity === id) c++; T.walk(pg.root, (n) => { if (n.props.entity === id) c++; }); }); return c; };
    draw();
    const d = modal(src ? `데이터 편집 — ${src.label}` : "데이터 추가", h("div", {}, body, err), [src ? h("button", { type: "button", class: "btn dng left", onclick: async () => { const c = used(); if (!(await UXD.confirm(`'${src.label}' 데이터를 삭제할까요?` + (c ? ` 화면 ${c}곳에서 사용 중이며 연결이 끊어집니다.` : ""), "삭제"))) return; P.commit("데이터 삭제", (p) => { p.entities = p.entities.filter((q) => q.id !== id); p.entities.forEach((q) => { if (q.parent === id) q.parent = ""; }); p.pages.forEach((pg) => { if (pg.entity === id) pg.entity = ""; T.walk(pg.root, (n) => { if (n.props.entity === id) n.props.entity = ""; }); }); }); d.closeWith(); } }, "데이터 삭제") : null, h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", id: "enSave", onclick: save }, "저장")], { cls: "xl", keep: 1 });
    if (!src) document.getElementById("enLabel").focus();
  };

  // ---------- 데이터 가져오기 ----------
  const TYPEMAP = [[/^(date|dats|날짜|일자)/i, "date"], [/^(time|tims|시간)/i, "time"], [/(timestamp|datetime|utclong|일시)/i, "datetime"], [/^(curr|amount|금액)/i, "amount"], [/^(quan|quantity|수량)/i, "quantity"], [/^(int|정수|numc.*int)/i, "integer"], [/^(dec|float|fltp|double|number|숫자|소수)/i, "decimal"], [/(bool|flag|여부|체크)/i, "boolean"], [/(status|상태|코드값|code)/i, "status"], [/(percent|퍼센트|율)/i, "percent"], [/(mail|메일)/i, "email"], [/(phone|전화)/i, "phone"], [/(url|link|링크)/i, "url"], [/(긴|long|text|sstring|메모)/i, "text"]];
  const guess = (t, name, label) => { for (const [r, k] of TYPEMAP) if (t && r.test(t.trim())) return k; if (t && /char|string|텍스트|문자|numc/i.test(t)) return "string"; if (t) return "string"; const s = name + " " + label; return /date|일자|날짜|[가-힣]일$/i.test(s) ? "date" : /amount|price|금액|단가/i.test(s) ? "amount" : /qty|quantity|수량/i.test(s) ? "quantity" : /status|상태/i.test(s) ? "status" : "string"; };
  /** 엑셀 붙여넣기: 열 = 라벨, 기술이름, 유형, 길이, 키/필수  (순서는 머리글로 인식, 없으면 추정) */
  D.parseTable = function (txt) {
    const rows = txt.replace(/\r/g, "").split("\n").map((l) => (l.includes("\t") ? l.split("\t") : l.split(/\s*[,|]\s*/)).map((c) => c.trim())).filter((r) => r.some(Boolean));
    if (!rows.length) return [];
    const H = { label: /^(라벨|필드명|항목|항목명|이름|설명|내역|label|description)$/i, name: /^(기술\s*이름|기술명|영문|영문명|필드|field|name|field\s*name|id)$/i, type: /^(유형|타입|type|데이터\s*유형|데이터\s*타입)$/i, length: /^(길이|length|len)$/i, key: /^(키|key|pk)$/i, req: /^(필수|required|mandatory|필수여부)$/i };
    let map = {}, start = 0;
    rows[0].forEach((c, i) => { for (const k in H) if (H[k].test(c) && map[k] === undefined) map[k] = i; });
    if (Object.keys(map).length >= 2 || (Object.keys(map).length === 1 && rows[0].length === 1)) start = 1;
    else {
      map = {}; const c0 = rows.map((r) => r[0] || ""), latin = c0.every((c) => /^[A-Za-z_][\w]*$/.test(c));
      if (latin) { map.name = 0; if (rows[0].length > 1) map.label = 1; } else { map.label = 0; if (rows.some((r) => /^[A-Za-z_]\w*$/.test(r[1] || "")) && !rows.every((r) => !r[1] || TYPEMAP.some(([q]) => q.test(r[1])) || /char|string/i.test(r[1]))) map.name = 1; }
      const n = Math.max(map.name === undefined ? -1 : map.name, map.label === undefined ? -1 : map.label) + 1; map.type = n; map.length = n + 1; map.key = n + 2; map.req = n + 3;
    }
    const yes = (v) => /^(x|y|yes|true|1|o|예|✓|v|키|필수)$/i.test(v || ""), names = {}, out = [];
    rows.slice(start).forEach((r, i) => {
      const g = (k) => (map[k] === undefined ? "" : r[map[k]] || "");
      let label = g("label") || g("name"), name = UXD.ident(/_/.test(g("name")) || /^[A-Z0-9]+$/.test(g("name")) ? g("name").toLowerCase().replace(/(^|_)([a-z0-9])/g, (_, a, b) => b.toUpperCase()) : g("name")) || UXD.ident(label);
      if (!label) return;
      if (!name) name = "Field" + (i + 1);
      while (names[name.toLowerCase()]) name += "2";
      names[name.toLowerCase()] = 1;
      const type = guess(g("type"), name, label), len = parseInt(g("length") || (/\((\d+)/.exec(g("type")) || [])[1], 10);
      const f = { name, label, type }; if (len) f.length = len; if (yes(g("key"))) f.key = true; if (yes(g("req"))) f.required = true; if (type === "amount") f.unit = "KRW"; if (type === "status") f.values = [{ key: "1", text: "신규", state: "Information" }, { key: "2", text: "완료", state: "Success" }];
      out.push(f);
    });
    if (out.length && !out.some((f) => f.key)) out[0].key = true;
    return out;
  };
  /** OData $metadata(EDMX V2/V4) → 엔티티 목록 */
  D.parseEdmx = function (txt) {
    const doc = new DOMParser().parseFromString(txt, "application/xml");
    if (doc.querySelector("parsererror")) throw new Error("XML 형식이 올바르지 않습니다.");
    const all = (n, t) => [...n.getElementsByTagNameNS("*", t)], ets = all(doc, "EntityType");
    if (!ets.length) throw new Error("EntityType 을 찾지 못했습니다. OData $metadata 내용이 맞는지 확인하세요.");
    const labels = {};
    all(doc, "Annotations").forEach((a) => { const l = all(a, "Annotation").find((q) => /Common\.(v1\.)?Label$/.test(q.getAttribute("Term"))); if (l) labels[(a.getAttribute("Target") || "").split(".").pop()] = l.getAttribute("String"); });
    const map = { "Edm.Date": "date", "Edm.DateTime": "date", "Edm.DateTimeOffset": "datetime", "Edm.Time": "time", "Edm.TimeOfDay": "time", "Edm.Boolean": "boolean", "Edm.Decimal": "decimal", "Edm.Double": "decimal", "Edm.Int16": "integer", "Edm.Int32": "integer", "Edm.Int64": "integer", "Edm.Byte": "integer" };
    const out = ets.map((t) => {
      const raw = t.getAttribute("Name"), name = UXD.ident(raw.replace(/Type$/, "")), keys = all(t, "PropertyRef").map((k) => k.getAttribute("Name"));
      const fields = [...t.children].filter((c) => c.localName === "Property" && !/^__|^SAP__|_ac$|_oc$|_mc$/.test(c.getAttribute("Name"))).map((c) => {
        const n = c.getAttribute("Name"), sl = [...c.attributes].find((a) => a.localName === "label"), un = [...c.attributes].find((a) => a.localName === "unit"), ml = +c.getAttribute("MaxLength");
        const f = { name: UXD.ident(n), label: (sl && sl.value) || labels[raw + "/" + n] || n, type: map[c.getAttribute("Type")] || "string" };
        if (f.type === "decimal") { if (/amount|price/i.test(n)) f.type = "amount"; else if (/quantity|qty/i.test(n)) f.type = "quantity"; }
        if (un) f.unit = un.value; if (ml) f.length = ml; if (keys.includes(n)) f.key = true; if (c.getAttribute("Nullable") === "false" && !f.key) f.required = true;
        return f;
      });
      return { name, label: labels[raw] || name, fields, _navs: [...t.children].filter((c) => c.localName === "NavigationProperty" && /^Collection\(/.test(c.getAttribute("Type") || "")).map((c) => UXD.ident(c.getAttribute("Type").replace(/^Collection\(|\)$/g, "").split(".").pop().replace(/Type$/, ""))) };
    }).filter((e) => e.fields.length && !/^(SAP__|DraftAdministrativeData)/.test(e.name));
    // V4 1:n 네비게이션 → 상하위 (서로 가리키지 않는 경우만)
    out.forEach((e) => e._navs.forEach((nv) => { const c = out.find((q) => q.name === nv); if (c && c !== e && !c._parent && !c._navs.includes(e.name)) c._parent = e.name; }));
    return out;
  };
  D.importData = function () {
    let mode = "x";
    const t = h("textarea", { class: "in code", id: "impTxt", rows: 11 }), nm = h("input", { class: "in", id: "impLabel", placeholder: "예: 구매요청" }), tn = h("input", { class: "in", id: "impName", placeholder: "예: PurchaseRequest" }), pv = h("div", { class: "impv" }), names = h("div", { class: "two" }, UXD.panels.row("데이터 이름 (한글)", nm), UXD.panels.row("기술 이름 (영문)", tn)), seg = h("div", { class: "seg wide" }), tip = h("p", { class: "tip" }), file = h("button", { type: "button", class: "btn sm", onclick: () => UXD.pickFile(".xml,.edmx,.txt,.csv", (x) => { t.value = x; prev(); }) }, "파일에서 읽기");
    let got = [];
    const prev = () => {
      got = []; UXD.fill(pv);
      if (!t.value.trim()) return;
      try { if (mode === "x") { const f = D.parseTable(t.value); got = f.length ? [{ fields: f }] : []; } else got = D.parseEdmx(t.value); } catch (e) { UXD.put(pv, h("p", { class: "errline" }, e.message)); return; }
      got.forEach((e) => { e._on = e._on !== false; UXD.put(pv, h("div", { class: "impe" }, mode === "x" ? h("b", {}, `필드 ${e.fields.length}개를 읽었습니다`) : h("label", {}, h("input", { type: "checkbox", checked: true, onchange: (ev) => { e._on = ev.target.checked; } }), " ", h("b", {}, e.label), ` (${e.name}) · 필드 ${e.fields.length}개`), h("p", {}, e.fields.slice(0, 30).map((f) => `${f.label} [${UXD.fieldTypes[f.type].label}${f.key ? ", 키" : ""}]`).join(" · ")))); });
    };
    const draw = () => { UXD.fill(seg, ...[["x", "엑셀에서 붙여넣기"], ["m", "OData $metadata"]].map(([k, l]) => h("button", { type: "button", role: "radio", "aria-checked": String(k === mode), onclick: () => { mode = k; draw(); prev(); } }, l))); names.hidden = mode !== "x"; tip.textContent = mode === "x" ? "엑셀의 필드 목록을 복사해 붙여넣으세요. 머리글(필드명, 기술명, 유형, 길이, 키, 필수)이 있으면 자동으로 인식하고, 라벨만 한 열로 있어도 됩니다." : "기존 서비스의 $metadata XML 을 붙여넣으면 엔티티와 필드, 상하위 관계를 가져옵니다."; t.placeholder = mode === "x" ? "필드명\t기술명\t유형\t길이\t키\n요청번호\tRequestNo\tCHAR\t10\tX\n요청일\tRequestDate\tDATS" : '<edmx:Edmx ...>'; };
    t.addEventListener("input", UXD.debounce(prev, 200));
    draw();
    const ok = () => {
      prev(); const es = got.filter((e) => e._on);
      if (!es.length) { t.classList.add("bad"); UXD.toast("가져올 필드가 없습니다.", "warn"); return; }
      if (mode === "x") { es[0].label = nm.value.trim(); es[0].name = UXD.ident(tn.value) || UXD.ident(nm.value); if (!es[0].label) { nm.classList.add("bad"); nm.focus(); return; } if (!es[0].name) { tn.classList.add("bad"); tn.focus(); UXD.toast("기술 이름을 영문으로 입력하세요.", "warn"); return; } }
      P.commit("데이터 가져오기", (p) => { const m = {}; es.forEach((e) => { e.name = UXD.uniqueName(e.name, p.entities.map((q) => q.name)).replace(/ /g, ""); const c = { id: P.newId("ent"), name: e.name, label: e.label, parent: "", fields: e.fields }; m[e.name] = c; p.entities.push(c); }); es.forEach((e) => { if (e._parent && m[e._parent]) m[e.name].parent = m[e._parent].id; }); });
      d.closeWith(); UXD.panels.show("data"); UXD.toast(`데이터 ${es.length}개를 가져왔습니다.`);
    };
    const d = modal("데이터 가져오기", h("div", {}, seg, tip, names, t, h("div", { class: "prow" }, file), pv), [h("button", { type: "button", class: "btn", onclick: () => d.closeWith() }, "취소"), h("button", { type: "button", class: "btn pri", id: "impOk", onclick: ok }, "가져오기")], { cls: "lg", keep: 1 });
  };

  // ---------- 아이콘 ----------
  const ICONS = "add edit delete save accept decline search filter refresh download upload print email phone calendar appointment-2 customer supplier person-placeholder employee group cart sales-order product shipping-status inventory factory money-bills payment-approval loan lead bar-chart line-chart pie-chart kpi-corporate-performance table-view list detail-view document documents attachment pdf-attachment excel-attachment notes comment history time-entry-request alert warning message-information message-success message-error status-positive status-negative approvals signature home settings action-settings database folder camera picture map locate world building home-share process workflow-tasks activity-items bell flag favorite tags key locked unlocked share copy paste duplicate arrow-right arrow-left navigation-right-arrow hint sys-help begin pending complete circle-task measure wrench car-rental shipping-status addresses business-objects-experience".split(" ");
  D.icon = function (cur, fn) {
    const q = h("input", { type: "search", class: "in", id: "icq", placeholder: "영문 이름으로 검색 (예: cart, user)" }), g = h("div", { class: "icons" }), all = UXD.ui5.IconPool.getIconNames();
    const draw = () => { const s = q.value.trim().toLowerCase(), l = s ? all.filter((n) => n.includes(s)).slice(0, 150) : [...new Set(ICONS)].filter((n) => all.includes(n)); UXD.fill(g, ...l.map((n) => h("button", { type: "button", title: n, "aria-label": n, "aria-pressed": String(n === cur), onclick: () => { fn(n); d.closeWith(); } }, UXD.icon(n)))); if (!l.length) UXD.put(g, h("p", { class: "none" }, "맞는 아이콘이 없습니다.")); };
    q.addEventListener("input", draw); draw();
    const d = modal("아이콘 선택", h("div", {}, q, g), [h("button", { type: "button", class: "btn", onclick: () => { fn(""); d.closeWith(); } }, "아이콘 없음")], {});
    q.focus();
  };

  // ---------- 앱 설정 ----------
  D.settings = function () {
    const p = S.project, s = p.settings;
    const set = (o, k, key) => (e) => P.commit("앱 설정", () => { o[k] = e.target.value; }, key);
    const sel = (id, k, opts) => h("select", { class: "in", id, onchange: (e) => { set(s, k)(e); if (k === "theme") UXD.actions.theme(); } }, Object.entries(opts).map(([a, b]) => h("option", { value: a, selected: s[k] === a }, b)));
    const d = modal("앱 설정", h("div", { class: "form" },
      UXD.panels.row("앱 이름", h("input", { class: "in", id: "asName", value: p.name, oninput: set(p, "name", "nm") })),
      UXD.panels.row("업무 목적", h("textarea", { class: "in", rows: 3, id: "asDesc", value: p.description, placeholder: "누가, 언제, 무엇을 하려고 쓰는 앱인가요?", oninput: set(p, "description", "ds") }), "AI가 가장 먼저 읽는 내용입니다. 한두 문장이면 충분합니다."),
      UXD.panels.row("구현 방식", sel("asTarget", "target", UXD.targets), "표준 우선이면 유지보수가 쉽고, 자유 UI5 앱은 디자인 자유도가 높습니다."),
      h("div", { class: "two" }, UXD.panels.row("화면 배치", sel("asLayout", "layout", { full: "전체 화면으로 전환", fcl: "목록과 상세를 나란히 (FCL)" })), UXD.panels.row("테마", sel("asTheme", "theme", { sap_horizon: "Horizon (밝게)", sap_horizon_dark: "Horizon (어둡게)" }))),
      UXD.panels.row("개체 접두어", h("input", { class: "in", id: "asPrefix", value: s.prefix, oninput: (e) => { const v = e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, ""); P.commit("앱 설정", () => { s.prefix = v || "Z"; }, "px"); document.getElementById("pxEx").textContent = ex(); } }), h("span", { id: "pxEx" }, "")),
      UXD.panels.row("AI에게 추가 지시", h("textarea", { class: "in", rows: 3, id: "asExtra", value: s.extra, placeholder: "예: 권한은 영업조직 기준으로 체크. 기존 테이블 ZTSD001 을 재사용", oninput: set(s, "extra", "ex") }))), [h("button", { type: "button", class: "btn pri", onclick: () => d.closeWith() }, "완료")], { cls: "md" });
    const ex = () => "예: " + UXD.cdsName(p, p.entities[0] || { name: "SalesOrder" }, "C");
    document.getElementById("pxEx").textContent = ex();
  };

  // ---------- 점검 ----------
  const SEV = { error: ["오류", "message-error"], warn: ["확인", "message-warning"], info: ["참고", "message-information"] };
  function issueList(after) {
    const l = UXD.validate(S.project);
    if (!l.length) return h("div", { class: "none good" }, h("b", {}, "발견된 문제가 없습니다"), h("p", {}, "이대로 AI에 전달해도 좋습니다."));
    return h("ul", { class: "issues" }, l.map((i) => h("li", { class: i.sev }, UXD.icon(SEV[i.sev][1]), h("div", {}, h("b", {}, i.msg), i.fix ? h("p", {}, i.fix) : null), i.pageId ? h("button", { type: "button", class: "btn sm", onclick: () => { after(); UXD.actions.setMode("design"); UXD.actions.goPage(i.pageId); UXD.actions.select(i.nodeId); } }, "보기") : null)));
  }
  D.check = function () { const d = modal("설계 점검", issueList(() => d.closeWith()), [h("button", { type: "button", class: "btn pri", onclick: () => d.closeWith() }, "닫기")], { cls: "md" }); };

  // ---------- AI 전달 ----------
  D.export = function () {
    const p = S.project, files = UXD.package(p), iss = UXD.validate(p), bad = iss.filter((i) => i.sev !== "info").length, fit = UXD.feFit(p);
    const safe = p.name.replace(/[\\/:*?"<>|\s]+/g, "_");
    const V = [["spec", "AI 명세", "AI_SPEC.md"], ["json", "설계 원본", "design.json"], ["cds", "CDS 초안", ""], ["xml", "UI5 XML", ""], ["chk", `점검 ${bad ? bad : ""}`, ""]].filter((v) => v[0] !== "cds" || Object.keys(files).some((f) => f.startsWith("cds/")));
    let tab = "spec", sub = 0;
    const body = h("div", { class: "exp" });
    const draw = () => {
      const pick = (re) => Object.keys(files).filter((f) => re.test(f));
      const list = tab === "cds" ? pick(/^cds\//) : tab === "xml" ? pick(/view\//) : tab === "json" ? ["design.json"] : ["AI_SPEC.md"], f = list[Math.min(sub, list.length - 1)];
      const lab = (k) => { const pid = k.replace(/.*\/|\.(view|fragment)\.xml$/g, ""), pg = p.pages.find((q) => q.id === pid); return pg ? pg.name : k.replace(/.*\//, ""); };
      UXD.fill(body, h("div", { class: "seg wide", role: "tablist" }, V.map(([k, l]) => h("button", { type: "button", role: "tab", "aria-selected": String(k === tab), "aria-checked": String(k === tab), "data-x": k, onclick: () => { tab = k; sub = 0; draw(); } }, l))),
        tab === "chk" ? issueList(() => d.closeWith()) : [list.length > 1 ? h("div", { class: "subt" }, list.map((k, i) => h("button", { type: "button", "aria-pressed": String(i === sub), onclick: () => { sub = i; draw(); } }, lab(k)))) : null, h("div", { class: "codeh" }, h("span", {}, f), h("button", { type: "button", class: "btn sm", onclick: () => UXD.copyText(files[f], "복사했습니다.") }, "이 내용 복사"), h("button", { type: "button", class: "btn sm", onclick: () => UXD.download(f.replace(/.*\//, ""), files[f]) }, "파일로 저장")), h("pre", { class: "code", tabindex: "0" }, files[f])]);
    };
    draw();
    const prompt = () => `아래 UI 설계 명세(AI_SPEC)대로 앱을 구현해줘.\n명세에 없는 내용을 임의로 정했다면 마지막에 목록으로 알려줘.\n\n${files["AI_SPEC.md"]}`;
    const d = modal("AI로 앱 만들기", h("div", { class: "expw" }, h("aside", {},
      h("ol", { class: "how" }, h("li", {}, h("b", {}, "가장 간단한 방법"), h("p", {}, "명세를 복사해 AI 대화에 붙여넣으세요."), h("button", { type: "button", class: "btn pri big", id: "xCopy", onclick: () => UXD.copyText(prompt(), "명세를 복사했습니다. AI 대화에 붙여넣으세요.") }, "AI 프롬프트 복사")), h("li", {}, h("b", {}, "코드 작업용 AI에 전달할 때"), h("p", {}, "명세·설계 원본·CDS 초안·동작하는 프로토타입이 들어 있습니다."), h("button", { type: "button", class: "btn big", id: "xZip", onclick: () => UXD.download(safe + ".zip", UXD.zip(files)) }, "전체 패키지 받기 (ZIP)"))),
      h("div", { class: "fit" }, h("b", {}, `FE 표준 ${fit.pct}%`), h("div", { class: "bar" }, h("i", { style: { width: fit.pct + "%" } })), h("p", {}, `표준 ${fit.std}개 · 확장 필요 ${fit.ext}개`)), bad ? h("p", { class: "warnline" }, `확인할 내용이 ${bad}건 있습니다. '점검' 탭을 보세요.`) : h("p", { class: "ok" }, "점검 통과"), p.description ? null : h("p", { class: "warnline" }, "업무 목적이 비어 있습니다. ", h("button", { type: "button", class: "lnk", onclick: () => { d.closeWith(); D.settings(); } }, "입력하기"))), body), [], { cls: "xl" });
  };

  // ---------- 도움말 ----------
  D.help = function () {
    const K = [["클릭", "요소 선택"], ["두 번 클릭", "문구 바로 수정"], ["끌기", "옮기기 (구조 탭에서도 가능)"], ["Esc", "상위 요소 선택"], ["Delete", "삭제"], ["Ctrl+Z / Ctrl+Y", "실행취소 / 다시 실행"], ["Ctrl+C / Ctrl+V", "복사 / 붙여넣기 (다른 페이지로도)"], ["Ctrl+D", "복제"], ["Alt+↑ / Alt+↓", "순서 바꾸기"], ["Ctrl+휠", "확대/축소"], ["Ctrl+P", "미리보기 전환"], ["?", "이 도움말"]];
    const d = modal("사용 방법", h("div", { class: "help" }, h("ol", { class: "steps" }, [["템플릿으로 시작", "가장 비슷한 화면을 골라 엽니다."], ["데이터 정하기", "'데이터' 탭에서 화면에 필요한 항목을 추가합니다. 엑셀 목록을 붙여넣어도 됩니다."], ["끌어다 놓기", "데이터의 필드를 표·폼·필터바에 놓으면 자동으로 연결됩니다."], ["동작 연결", "버튼과 표의 행을 다른 페이지로 연결하고 '미리보기'로 눌러 봅니다."], ["메모 남기기", "화면으로 표현하기 어려운 규칙은 'AI에게 남길 메모'에 적습니다."], ["AI로 앱 만들기", "오른쪽 위 버튼으로 명세를 복사하거나 ZIP으로 받습니다."]].map(([a, b]) => h("li", {}, h("b", {}, a), h("p", {}, b)))), h("table", { class: "keys" }, h("tbody", {}, K.map(([a, b]) => h("tr", {}, h("td", {}, h("kbd", {}, a)), h("td", {}, b))))), h("p", { class: "tip" }, "설계는 이 브라우저에 자동 저장됩니다. 다른 사람과 공유하거나 보관하려면 'AI로 앱 만들기 > 설계 원본'에서 design.json 을 저장하세요.")), [h("button", { type: "button", class: "btn pri", onclick: () => d.closeWith() }, "닫기")], { cls: "md" });
  };
})();
