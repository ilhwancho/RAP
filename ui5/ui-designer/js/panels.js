/* 왼쪽(요소/데이터/구조/템플릿) · 오른쪽(속성) 패널 */
(function () {
  "use strict";
  const UXD = window.UXD, h = UXD.h, T = UXD.tree, S = UXD.state, P = UXD.P;
  const N = (UXD.panels = { left: "add", q: "", open: {}, picked: {} });
  let L, R;
  const TABS = [["add", "요소", "add-product"], ["data", "데이터", "database"], ["tree", "구조", "tree"], ["tpl", "템플릿", "copy"]];

  N.init = function (left, right) { L = left; R = right; };
  N.show = function (t) { N.left = t; N.renderLeft(); document.body.classList.add("left-open"); };

  // =============== 왼쪽 ===============
  N.renderLeft = function () {
    const old = L.querySelector(".pbody"), st = old && old.dataset.t === N.left ? old.scrollTop : 0;
    const act = document.activeElement, fid = act && L.contains(act) && act.id;
    const pos = fid && act.selectionStart;
    const body = h("div", { class: "pbody", "data-t": N.left, role: "tabpanel" });
    ({ add: palette, data: dataTab, tree: treeTab, tpl: tplTab })[N.left](body);
    UXD.fill(L, h("div", { class: "ptabs", role: "tablist" }, TABS.map(([k, l, ic]) => h("button", { type: "button", role: "tab", "aria-selected": String(N.left === k), id: "lt-" + k, onclick: () => N.show(k) }, UXD.icon(ic), h("span", {}, l)))), body);
    body.scrollTop = st;
    if (fid) { const f = document.getElementById(fid); if (f) { f.focus(); if (pos !== undefined && f.setSelectionRange) try { f.setSelectionRange(pos, pos); } catch (e) { /* number */ } } }
  };
  const searchBox = (id, ph) => h("input", { type: "search", class: "in search", id, placeholder: ph, "aria-label": ph, value: N.q, oninput: (e) => { N.q = e.target.value; N.renderLeft(); } });
  /** 끌기 + 클릭 추가 겸용 카드 */
  function dragCard(o) {
    const c = h("button", { type: "button", class: "card " + (o.cls || ""), title: (o.desc ? o.desc + "\n" : "") + "끌어다 놓거나 클릭해서 추가", "data-pal": o.id || "" }, UXD.icon(o.icon), h("span", { class: "ct" }, o.label, o.sub ? h("small", {}, o.sub) : null));
    UXD.dnd.touch(c, o.payload);
    c.addEventListener("pointerdown", (e) => { if (e.button) return; if (e.pointerType === "touch") return; e.preventDefault(); c.focus(); UXD.dnd.arm(e, o.payload(), () => UXD.dnd.add(o.payload(), clickPos(c))); });
    c.addEventListener("click", (e) => { if (e.detail === 0 || e.pointerType === "touch") UXD.dnd.add(o.payload(), clickPos(c)); });
    return c;
  }
  const clickPos = (c) => { const r = c.getBoundingClientRect(); return { clientX: r.right + 8, clientY: r.top }; };

  function palette(b) {
    const q = N.q.trim().toLowerCase();
    UXD.put(b, searchBox("palq", "요소 검색 (예: 버튼, 날짜)"));
    let any = 0;
    for (const g of UXD.palette) {
      const items = g.items.filter((i) => !q || (i.label + i.desc + g.label + i.type).toLowerCase().includes(q));
      if (!items.length) continue;
      any++;
      UXD.put(b, h("h3", {}, g.label, g.hint ? h("small", {}, g.hint) : null), h("div", { class: "cards" }, items.map((i) => dragCard({ id: i.id, icon: i.icon, label: i.label, desc: i.desc, payload: () => ({ kind: "new", type: i.type, props: UXD.clone(i.props), label: i.label }) }))));
    }
    if (!any) UXD.put(b, h("p", { class: "none" }, `'${N.q}' 에 맞는 요소가 없습니다. 목록에 없는 화면은 '사용자 정의 영역'에 글로 설명하면 됩니다.`));
  }

  function dataTab(b) {
    UXD.put(b, h("div", { class: "prow" }, h("button", { type: "button", class: "btn pri", onclick: () => UXD.dialogs.entity() }, "데이터 추가"), h("button", { type: "button", class: "btn", onclick: () => UXD.dialogs.importData() }, "엑셀·메타데이터 가져오기")));
    if (!S.project.entities.length) { UXD.put(b, h("div", { class: "none" }, h("b", {}, "아직 데이터가 없습니다"), h("p", {}, "화면에 보여줄 항목(예: 판매오더의 번호·고객·금액)을 먼저 정하면, 끌어다 놓는 것만으로 표와 폼이 만들어지고 AI도 정확한 데이터 모델을 받습니다."))); return; }
    UXD.put(b, h("p", { class: "tip" }, "데이터 이름이나 필드를 화면으로 끌어다 놓으세요. 여러 필드는 체크 후 함께 끌 수 있습니다."));
    const pg = P.page();
    for (const e of S.project.entities) {
      const open = N.open[e.id] !== false, pick = (N.picked[e.id] = (N.picked[e.id] || []).filter((k) => e.fields.some((f) => f.name === k)));
      const par = P.entity(e.parent);
      const head = h("div", { class: "ent-h" },
        h("button", { type: "button", class: "ibtn", "aria-expanded": String(open), "aria-label": open ? "접기" : "펼치기", onclick: () => { N.open[e.id] = !open; N.renderLeft(); } }, UXD.icon(open ? "slim-arrow-down" : "slim-arrow-right")),
        dragCard({ id: "ent-" + e.name, icon: par ? "tree" : "database", label: e.label, sub: e.name + (par ? " · " + par.label + "의 하위" : ""), cls: "ent" + (pg && pg.entity === e.id ? " cur" : ""), desc: "데이터 전체를 끌면 표/폼/차트를 고를 수 있습니다", payload: () => ({ kind: "entity", entity: e.id, label: e.label }) }),
        h("button", { type: "button", class: "ibtn", title: "데이터 편집", "aria-label": e.label + " 편집", onclick: () => UXD.dialogs.entity(e.id) }, UXD.icon("edit")));
      const box = h("section", { class: "ent-box" }, head);
      if (open) UXD.put(box, h("ul", { class: "flds" }, e.fields.map((f) => {
        const on = pick.includes(f.name);
        const li = h("li", { class: on ? "on" : "", title: `${f.name} · ${UXD.fieldTypes[f.type].label}\n끌어다 놓거나 두 번 클릭해서 추가`, "data-field": e.name + "." + f.name },
          h("input", { type: "checkbox", checked: on, "aria-label": f.label + " 선택", onchange: (ev) => { N.picked[e.id] = ev.target.checked ? pick.concat(f.name) : pick.filter((k) => k !== f.name); N.renderLeft(); } }),
          UXD.icon(UXD.fieldTypes[f.type].icon), h("span", { class: "fl" }, f.label), f.key ? h("span", { class: "bd" }, "키") : null, f.required ? h("span", { class: "bd rq" }, "필수") : null);
        const pay = () => { const ns = on ? e.fields.map((k) => k.name).filter((k) => pick.includes(k)) : [f.name]; return { kind: "fields", entity: e.id, names: ns, label: ns.length > 1 ? `${ns.length}개 필드` : f.label }; };
        li.addEventListener("pointerdown", (ev) => { if (ev.button || ev.target.tagName === "INPUT" || ev.pointerType === "touch") return; ev.preventDefault(); UXD.dnd.arm(ev, pay()); });
        UXD.dnd.touch(li, pay);
        li.addEventListener("dblclick", (ev) => { if (ev.target.tagName !== "INPUT") UXD.dnd.add(pay(), ev); });
        return li;
      })), pick.length ? h("button", { type: "button", class: "btn sm", onclick: (ev) => { UXD.dnd.add({ kind: "fields", entity: e.id, names: e.fields.map((k) => k.name).filter((k) => pick.includes(k)), label: pick.length + "개 필드" }, ev); N.picked[e.id] = []; N.renderLeft(); } }, `선택한 ${pick.length}개 필드를 화면에 추가`) : null);
      UXD.put(b, box);
    }
  }

  function treeTab(b) {
    const pg = P.page(), iss = {};
    if (!pg) return;
    UXD.validate(S.project).forEach((i) => { if (i.nodeId && i.sev !== "info") iss[i.nodeId] = i; });
    UXD.put(b, h("p", { class: "tip" }, "줄을 끌어서 순서와 위치를 바꿀 수 있습니다."));
    const ul = h("div", { class: "tree", role: "tree", "aria-label": "화면 구조" });
    T.walk(pg.root, (n, par, slot, dep) => {
      const d = UXD.types[n.type], shut = N.open["t" + n.id] === false, has = T.kids(n).length;
      const row = h("div", { class: "tr" + (S.sel === n.id ? " on" : ""), role: "treeitem", "aria-level": String(dep + 1), "aria-selected": String(S.sel === n.id), "data-tree": n.id, tabindex: S.sel === n.id || (!S.sel && !par) ? "0" : "-1", style: { paddingInlineStart: 4 + dep * 14 + "px" } },
        has ? h("button", { type: "button", class: "ibtn", tabindex: "-1", "aria-label": shut ? "펼치기" : "접기", onpointerdown: (e) => e.stopPropagation(), onclick: (e) => { e.stopPropagation(); N.open["t" + n.id] = shut; N.renderLeft(); } }, UXD.icon(shut ? "slim-arrow-right" : "slim-arrow-down")) : h("span", { class: "sp" }),
        UXD.icon(d.icon), h("span", { class: "tl" }, UXD.nodeName(S.project, pg, n)), h("small", {}, d.label), n.note ? UXD.icon("notes", "nt") : null, iss[n.id] ? h("span", { class: "dot " + iss[n.id].sev, title: iss[n.id].msg }) : null);
      row.addEventListener("pointerdown", (e) => {
        if (e.button) return;
        const go = () => { UXD.actions.select(n.id, { from: "tree" }); };
        if (d.root || e.pointerType === "touch") { if (e.pointerType !== "touch") go(); return; }
        e.preventDefault(); UXD.dnd.arm(e, { kind: "move", id: n.id, type: n.type, label: UXD.nodeName(S.project, pg, n) }, go);
      });
      if (par) UXD.dnd.touch(row, () => ({ kind: "move", id: n.id, type: n.type, label: UXD.nodeName(S.project, pg, n) }));
      row.addEventListener("click", (e) => { if (e.pointerType === "touch" || e.detail === 0) UXD.actions.select(n.id, { from: "tree" }); });
      row.addEventListener("contextmenu", (e) => { e.preventDefault(); UXD.actions.select(n.id, { from: "tree" }); UXD.menuFor(n, e.clientX, e.clientY); });
      row.addEventListener("keydown", (e) => {
        const rows = [...ul.querySelectorAll(".tr")], i = rows.indexOf(row), t = e.key === "ArrowDown" ? rows[i + 1] : e.key === "ArrowUp" ? rows[i - 1] : null;
        if (t && !e.altKey) { e.preventDefault(); e.stopPropagation(); UXD.actions.select(t.dataset.tree, { from: "tree" }); const r = L.querySelector(`[data-tree="${t.dataset.tree}"]`); if (r) r.focus(); }
        if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && has) { e.preventDefault(); N.open["t" + n.id] = e.key === "ArrowRight"; N.renderLeft(); }
      });
      UXD.put(ul, row);
      return shut ? false : undefined;
    });
    UXD.put(b, ul);
  }
  /** 구조 탭 위로 끌 때의 놓을 위치 */
  N.treeTarget = function (row, e, p) {
    L.querySelectorAll(".tr").forEach((r) => r.classList.remove("d-in", "d-be", "d-af"));
    const pg = P.page(), f = T.find(pg.root, row.dataset.tree);
    if (!f) return null;
    const moved = p.kind === "move" ? T.find(pg.root, p.id) : null;
    if (moved && T.contains(moved.node, f.node.id)) return null;
    const r = row.getBoundingClientRect(), k = (e.clientY - r.top) / r.height;
    const into = () => { for (const s of Object.keys(UXD.types[f.node.type].slots || {})) { const ft = UXD.dnd.fit(p, f.node, s); if (ft) return { parent: f.node, slot: s, index: f.node.children[s].length - (moved && moved.parent === f.node && moved.slot === s ? 1 : 0), fit: ft, verb: ft.verb, cls: "d-in" }; } return null; };
    const beside = (af) => { if (!f.parent) return null; const ft = UXD.dnd.fit(p, f.parent, f.slot); if (!ft) return null; const list = f.parent.children[f.slot].filter((c) => !moved || c.id !== moved.node.id); return { parent: f.parent, slot: f.slot, index: list.indexOf(f.node) + (af ? 1 : 0), fit: ft, verb: ft.verb, cls: af ? "d-af" : "d-be" }; };
    const t = k < 0.28 ? beside(false) || into() : k > 0.72 ? beside(true) || into() : into() || beside(k > 0.5);
    if (t) row.classList.add(t.cls);
    return t;
  };
  UXD.on("dragend", () => L && L.querySelectorAll(".tr").forEach((r) => r.classList.remove("d-in", "d-be", "d-af")));

  function tplTab(b) {
    UXD.put(b, h("h3", {}, "블록 템플릿", h("small", {}, "자주 쓰는 조합")), h("div", { class: "cards one" }, UXD.blockTemplates.map((t) => dragCard({ id: t.id, icon: t.icon, label: t.label, sub: t.desc, payload: () => ({ kind: "block", make: t.make, label: t.label }) }))));
    UXD.put(b, h("h3", {}, "내 템플릿", h("small", {}, "저장해 두고 다른 앱에서도 사용")));
    const my = UXD.userTpl.list();
    if (!my.length) UXD.put(b, h("p", { class: "none" }, "화면에서 요소를 선택한 뒤 오른쪽 아래 '템플릿으로 저장'을 누르면 여기에 모입니다. 페이지 전체도 저장할 수 있습니다."));
    else UXD.put(b, h("div", { class: "mylist" }, my.map((t) => h("div", { class: "myt" }, dragCard({ id: "u-" + t.id, icon: t.page ? "document" : "puzzle", label: t.name, sub: t.page ? "페이지 템플릿 · 클릭하면 새 페이지로 추가" : UXD.types[t.nodes[0].type].label, payload: () => UXD.userTpl.payload(t) }),
      h("button", { type: "button", class: "ibtn", title: "템플릿 삭제", "aria-label": t.name + " 템플릿 삭제", onclick: async () => { if (await UXD.confirm(`'${t.name}' 템플릿을 삭제할까요?`, "삭제")) { UXD.userTpl.remove(t.id); N.renderLeft(); } } }, UXD.icon("delete"))))));
    UXD.put(b, h("div", { class: "prow" }, h("button", { type: "button", class: "btn sm", onclick: () => UXD.userTpl.importFile() }, "템플릿 파일 가져오기"), my.length ? h("button", { type: "button", class: "btn sm", onclick: () => UXD.userTpl.exportFile() }, "내 템플릿 내보내기") : null));
  }

  // 사용자 템플릿 저장소
  UXD.userTpl = {
    list: () => UXD.storage.get("uxd.templates") || [],
    save(t) { UXD.storage.set("uxd.templates", [t, ...this.list()]); },
    remove(id) { UXD.storage.set("uxd.templates", this.list().filter((t) => t.id !== id)); },
    /** 노드/페이지가 쓰는 데이터(엔티티)를 함께 저장 */
    capture(name, nodes, page, srcPage) {
      const used = new Set();
      const g = UXD.gen(S.project, srcPage, false);
      nodes.forEach((n) => T.walk(n, (k) => { if (k.props.entity) used.add(k.props.entity); if (UXD.types[k.type].bound && k.props.field) { const e = g.entityOf(k); if (e) used.add(e.id); } }));
      if (page && srcPage.entity) used.add(srcPage.entity);
      const add = (id) => { const e = P.entity(id); if (e && e.parent && !used.has(e.parent)) { used.add(e.parent); add(e.parent); } };
      [...used].forEach(add);
      const ns = UXD.clone(nodes);
      // 상위에서 물려받던 데이터를 명시
      if (!page) nodes.forEach((n, i) => { const e = g.entityOf(n); if (e && UXD.types[n.type].props.some((q) => q.k === "entity") && !ns[i].props.entity) ns[i].props.entity = e.id; });
      ns.forEach((n) => T.walk(n, (k) => { for (const q of ["target", "nav"]) if (k.props[q]) k.props[q] = ""; }));
      this.save({ id: UXD.uid(), name, nodes: ns, page: page ? { floorplan: srcPage.floorplan, entity: srcPage.entity } : null, entities: S.project.entities.filter((e) => used.has(e.id)).map(UXD.clone) });
    },
    /** 템플릿 엔티티를 현재 프로젝트에 병합하고 id 대응표를 돌려준다 */
    merge(t) {
      const map = {};
      for (const e of t.entities || []) {
        const ex = S.project.entities.find((q) => q.name === e.name);
        if (ex) { map[e.id] = ex.id; for (const f of e.fields) if (!ex.fields.some((q) => q.name === f.name)) ex.fields.push(UXD.clone(f)); }
        else { const c = UXD.clone(e); if (S.project.entities.some((q) => q.id === c.id)) c.id = P.newId("ent"); map[e.id] = c.id; S.project.entities.push(c); }
      }
      for (const e of t.entities || []) { const c = P.entity(map[e.id]); if (e.parent && map[e.parent] && !c.parent && c.id !== map[e.parent]) c.parent = map[e.parent]; }
      return map;
    },
    nodes(t, map) { const ns = UXD.clone(t.nodes); ns.forEach((n) => T.walk(n, (k) => { if (k.props.entity) k.props.entity = map ? map[k.props.entity] || "" : k.props.entity; })); return ns; },
    payload(t) {
      if (t.page) return { kind: "page-template", t, label: t.name };
      let map = null;
      return { kind: "block", label: t.name, pre: () => { map = this.merge(t); }, make: () => this.nodes(t, map) };
    },
    addPage(t) {
      P.commit("페이지 템플릿 추가", (p) => { const map = this.merge(t), root = P.reId(this.nodes(t, map)[0]); const pg = { id: P.newId("page"), name: UXD.uniqueName(t.name, p.pages.map((x) => x.name)), floorplan: t.page.floorplan, entity: map[t.page.entity] || "", root }; p.pages.push(pg); S.pageId = pg.id; S.sel = null; });
      UXD.toast(`'${t.name}' 페이지를 추가했습니다.`);
    },
    exportFile() { UXD.download("내_템플릿.json", JSON.stringify({ schema: "ui5-designer/templates", templates: this.list() }, null, 2)); },
    importFile() {
      UXD.pickFile(".json", (txt) => {
        try {
          const j = JSON.parse(txt);
          if (!Array.isArray(j.templates)) throw new Error("템플릿 파일 형식이 아닙니다.");
          const ok = j.templates.filter((t) => t && t.name && Array.isArray(t.nodes) && t.nodes.length && (() => { let g = true; t.nodes.forEach((n) => T.walkRaw(n, (k) => { if (!UXD.types[k.type]) g = false; })); return g; })());
          ok.reverse().forEach((t) => this.save(Object.assign({}, t, { id: UXD.uid() })));
          N.renderLeft(); UXD.toast(`템플릿 ${ok.length}개를 가져왔습니다.` + (ok.length < j.templates.length ? ` (형식이 맞지 않는 ${j.templates.length - ok.length}개 제외)` : ""));
        } catch (e) { UXD.toast("가져오지 못했습니다: " + e.message, "error"); }
      });
    }
  };
  // 페이지 템플릿은 캔버스 어디에 놓아도 새 페이지로 추가
  const fit0 = UXD.dnd.resolve, add0 = UXD.dnd.add, commit0 = UXD.dnd.commit;
  UXD.dnd.resolve = function (p, x, y) { return p.kind === "page-template" ? { parent: P.page().root, slot: Object.keys(UXD.types[P.page().root.type].slots)[0], index: 0, fit: {}, verb: "새 페이지로 추가" } : fit0(p, x, y); };
  UXD.dnd.add = function (p, ev) { return p.kind === "page-template" ? UXD.userTpl.addPage(p.t) : add0(p, ev); };
  UXD.dnd.commit = function (p, t, k) { return p.kind === "page-template" ? UXD.userTpl.addPage(p.t) : commit0(p, t, k); };

  // =============== 오른쪽: 속성 ===============
  N.renderRight = function () {
    const act = document.activeElement, fid = act && R.contains(act) && act.id;
    const pos = fid && "selectionStart" in act ? act.selectionStart : null, old = R.querySelector(".pbody"), key = S.pageId + "|" + S.sel, st = old && old.dataset.k === key ? old.scrollTop : 0;
    const pg = P.page();
    if (!pg) { UXD.fill(R); return; }
    const f = S.sel ? T.find(pg.root, S.sel) : null;
    const b = h("div", { class: "pbody", "data-k": key });
    const n = f ? f.node : pg.root, d = UXD.types[n.type], isPage = !f || d.root;
    const crumbs = f ? T.path(pg.root, n.id) : [pg.root];
    UXD.put(b, h("header", { class: "insp-h" }, h("nav", { class: "crumbs", "aria-label": "상위 요소" }, crumbs.slice(0, -1).map((c) => [h("button", { type: "button", onclick: () => UXD.actions.select(c.id) }, UXD.types[c.type].label), h("i", {}, "›")])), h("h2", {}, UXD.icon(d.icon), isPage ? UXD.floorplans[pg.floorplan].label : d.label)));
    if (isPage) pageProps(b, pg);
    const g = UXD.gen(S.project, pg, true), groups = new Map();
    for (const pr of d.props) { if (pr.when && !pr.when(n)) continue; const k = pr.group || (["entity", "field", "field2", "titleField", "subField", "descField", "infoField", "dimension", "measure"].includes(pr.k) ? "데이터" : "모양"); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(pr); }
    const order = d.bound ? ["데이터", "모양", "동작"] : n.props.action !== undefined ? ["모양", "동작"] : ["모양", "데이터", "동작"];
    for (const k of order) if (groups.has(k)) UXD.put(b, h("section", { class: "grp" }, h("h3", {}, k), groups.get(k).map((pr) => propRow(n, pr, g))));
    const slot = { table: "columns", filterBar: "fields", formGroup: "fields", objectPage: "header" }[n.type];
    if (slot) UXD.put(b, fieldPicker(n, slot, g));
    if (d.slots && !isPage && ["tabs", "form", "objectPage", "wizardPage"].includes(n.type)) UXD.put(b, addChild(n));
    if (isPage && ["objectPage", "wizardPage"].includes(n.type)) UXD.put(b, addChild(n));
    // 메모
    UXD.put(b, h("section", { class: "grp note" }, h("h3", {}, "AI에게 남길 메모"), h("textarea", { id: "p-note", class: "in", rows: 3, placeholder: "예: 납기일이 지난 건은 빨간색으로 강조해 주세요", value: n.note || "", oninput: (e) => P.commit("메모", () => { const v = e.target.value; if (v) n.note = v; else delete n.note; }, "note" + n.id) }), h("p", { class: "hint" }, "화면만으로 표현하기 어려운 규칙·예외를 적으면 명세에 그대로 들어갑니다.")));
    const fe = d.fe(n, g);
    if (S.project.settings.target !== "freestyle") UXD.put(b, h("section", { class: "grp fe " + fe.level }, h("h3", {}, "Fiori Elements 구현"), h("p", {}, h("b", {}, { std: "표준", ext: "확장 필요", free: "레이아웃/자유" }[fe.level]), " " + fe.text)));
    UXD.put(b, h("div", { class: "prow end" }, h("button", { type: "button", class: "btn sm", onclick: () => UXD.actions.saveTemplate() }, isPage ? "이 페이지를 템플릿으로 저장" : "템플릿으로 저장"), isPage ? null : h("button", { type: "button", class: "btn sm dng", onclick: () => UXD.actions.remove() }, "삭제")));
    UXD.fill(R, b);
    b.scrollTop = st;
    if (fid) { const q = document.getElementById(fid); if (q) { q.focus({ preventScroll: true }); if (pos !== null) try { q.setSelectionRange(pos, pos); } catch (e) { /* */ } } }
  };

  function pageProps(b, pg) {
    const u = (k) => (e) => P.commit("페이지 속성", () => { pg[k] = e.target.value; }, "pg" + k + pg.id);
    const i = S.project.pages.indexOf(pg);
    UXD.put(b, h("section", { class: "grp" }, h("h3", {}, "페이지"),
      row("페이지 이름", h("input", { class: "in", id: "p-pgname", value: pg.name, oninput: u("name") })),
      row("주 데이터", entitySelect("p-pgent", pg.entity, (v) => P.commit("주 데이터", () => { pg.entity = v; })), pg.floorplan === "objectPage" ? "이 페이지가 보여주는 한 건의 데이터" : "이 페이지의 기본 데이터"),
      pg.floorplan === "dialog" ? null : row("시작 화면", h("div", {}, i === 0 ? h("span", { class: "ok" }, "앱을 열면 이 페이지가 먼저 보입니다") : h("button", { type: "button", class: "btn sm", onclick: () => P.commit("시작 화면", (p) => { p.pages.splice(i, 1); p.pages.unshift(pg); }) }, "시작 화면으로 지정")))));
  }
  const row = (label, ctl, hint, req) => { const id = ctl.id; return h("div", { class: "f" }, h("label", id ? { for: id } : {}, label, req ? h("em", {}, " *") : null), ctl, hint ? h("p", { class: "hint" }, hint) : null); };
  N.row = row;
  function entitySelect(id, val, fn) {
    return h("select", { class: "in", id, onchange: (e) => { if (e.target.value === "+") { UXD.dialogs.entity(null, fn); e.target.value = val; } else fn(e.target.value); } }, h("option", { value: "" }, "(선택 안 함)"), S.project.entities.map((e) => h("option", { value: e.id, selected: e.id === val }, e.label + " (" + e.name + ")")), h("option", { value: "+" }, "＋ 새 데이터 만들기…"));
  }
  function propRow(n, pr, g) {
    const id = "p-" + pr.k, v = n.props[pr.k], set = (x, key) => UXD.actions.setProp(n.id, pr.k, x, key);
    let c;
    switch (pr.kind) {
      case "bool": return h("div", { class: "f chk" }, h("label", {}, h("input", { type: "checkbox", id, checked: v, onchange: (e) => set(e.target.checked) }), h("span", {}, pr.label)), pr.hint ? h("p", { class: "hint" }, pr.hint) : null);
      case "select": {
        const keys = pr.only || Object.keys(pr.opts);
        if (keys.length <= 4 && keys.every((k) => pr.opts[k].length <= 5)) c = h("div", { class: "seg", role: "radiogroup", "aria-label": pr.label }, keys.map((k) => h("button", { type: "button", role: "radio", "aria-checked": String(String(v) === k), onclick: () => set(k) }, pr.opts[k])));
        else c = h("select", { class: "in", id, onchange: (e) => set(e.target.value) }, keys.map((k) => h("option", { value: k, selected: String(v) === k }, pr.opts[k])));
        break;
      }
      case "area": c = h("textarea", { class: "in", id, rows: 4, placeholder: pr.ph, value: v || "", oninput: (e) => set(e.target.value, true) }); break;
      case "number": c = h("input", { type: "number", class: "in", id, value: v, oninput: (e) => { if (e.target.value !== "") set(+e.target.value, true); } }); break;
      case "entity": c = entitySelect(id, v, (x) => set(x)); break;
      case "field": {
        const e = g.entityOf(n);
        const cur = e && e.fields.some((f) => f.name === v);
        c = h("select", { class: "in" + (v && !cur ? " bad" : ""), id, disabled: !e, onchange: (ev) => set(ev.target.value) }, h("option", { value: "" }, e ? "(선택 안 함)" : "먼저 데이터를 선택하세요"), v && !cur ? h("option", { value: v, selected: true }, "⚠ " + v + " (없는 필드)") : null, e ? e.fields.filter((f) => !pr.num || UXD.isNum(f)).map((f) => h("option", { value: f.name, selected: f.name === v }, f.label + " (" + f.name + ")")) : null);
        break;
      }
      case "page": {
        const dlg = n.props.action === "dialog", ps = S.project.pages.filter((p) => (n.props.action === "create" ? true : dlg ? p.floorplan === "dialog" : p.floorplan !== "dialog") && (p.id !== S.pageId || p.id === v));
        c = h("select", { class: "in" + (pr.k === "target" && !v ? " bad" : ""), id, onchange: (e) => { if (e.target.value === "+") { const nid = n.id, src = S.pageId; UXD.dialogs.newPage({ floorplan: dlg ? "dialog" : n.type === "table" || n.type === "list" || n.props.action === "create" ? "objectPage" : "listReport", entity: (g.entityOf(n) || {}).id, link: (pid) => { const f = T.find(P.page(src).root, nid); if (f) f.node.props[pr.k] = pid; } }); e.target.value = v || ""; } else set(e.target.value); } }, h("option", { value: "" }, pr.k === "nav" ? "(이동 안 함)" : "페이지를 선택하세요"), ps.map((p) => h("option", { value: p.id, selected: p.id === v }, p.name)), h("option", { value: "+" }, dlg ? "＋ 새 다이얼로그 만들기…" : "＋ 새 페이지 만들어 연결…"));
        break;
      }
      case "icon": c = h("button", { type: "button", class: "in iconbtn", id, onclick: () => UXD.dialogs.icon(v, (x) => set(x)) }, v ? [UXD.icon(v), v] : "아이콘 선택…"); break;
      default: c = h("input", { class: "in", id, value: v === undefined ? "" : v, placeholder: pr.ph || (pr.k === "label" && UXD.types[n.type].bound && g.field(n) ? g.field(n).label : ""), oninput: (e) => set(e.target.value, true) });
    }
    return row(pr.label, c, pr.hint);
  }
  /** 컬럼/필드 체크 목록 + 순서 변경 */
  function fieldPicker(n, slot, g) {
    const type = { columns: "column", fields: n.type === "filterBar" ? "filterField" : "field", header: "headerField" }[slot], e = g.entityOf(n), lab = { column: "컬럼", filterField: "필터 필드", field: "필드", headerField: "헤더 필드" }[type];
    const box = h("section", { class: "grp pick" }, h("h3", {}, lab, h("small", {}, "체크하면 추가됩니다")));
    if (!e) { UXD.put(box, h("p", { class: "none" }, "데이터를 선택하면 필드 목록이 나옵니다.")); return box; }
    const kids = n.children[slot], used = kids.filter((k) => k.props.field && e.fields.some((f) => f.name === k.props.field));
    const mv = (k, d) => P.commit("순서 변경", () => { const l = n.children[slot], i = l.indexOf(k), j = i + d; if (j < 0 || j >= l.length) return false; l.splice(i, 1); l.splice(j, 0, k); });
    const line = (f, k) => h("li", {}, h("label", {}, h("input", { type: "checkbox", id: "pk-" + f.name, checked: !!k, onchange: () => P.commit(k ? lab + " 제거" : lab + " 추가", () => { if (k) n.children[slot].splice(n.children[slot].indexOf(k), 1); else { const c = P.make(type, { field: f.name }); P.reId(c); n.children[slot].push(c); } }) }), h("span", {}, f.label)), k ? [h("button", { type: "button", class: "ibtn", title: "위로", "aria-label": f.label + " 위로", onclick: () => mv(k, -1) }, UXD.icon("navigation-up-arrow")), h("button", { type: "button", class: "ibtn", title: "아래로", "aria-label": f.label + " 아래로", onclick: () => mv(k, 1) }, UXD.icon("navigation-down-arrow")), h("button", { type: "button", class: "ibtn", title: "세부 속성", "aria-label": f.label + " 세부 속성", onclick: () => UXD.actions.select(k.id) }, UXD.icon("action-settings"))] : null);
    UXD.put(box, h("ul", {}, used.map((k) => line(e.fields.find((f) => f.name === k.props.field), k)), e.fields.filter((f) => !used.some((k) => k.props.field === f.name)).map((f) => line(f, null))));
    if (e.fields.length > used.length) UXD.put(box, h("button", { type: "button", class: "btn sm", onclick: () => P.commit("모두 추가", () => { e.fields.filter((f) => !used.some((k) => k.props.field === f.name)).forEach((f) => { const c = P.make(type, { field: f.name }); P.reId(c); n.children[slot].push(c); }); }) }, "모두 추가"));
    return box;
  }
  function addChild(n) {
    const m = { tabs: ["tabs", "tab", "탭 추가"], form: ["groups", "formGroup", "필드 그룹 추가"], objectPage: ["sections", "section", "섹션 추가"], wizardPage: ["steps", "wizardStep", "단계 추가"] }[n.type];
    return h("div", { class: "prow" }, h("button", { type: "button", class: "btn", onclick: () => { P.commit(m[2], () => { const c = P.reId(P.make(m[1])); n.children[m[0]].push(c); S.sel = c.id; UXD.actions.openTabs(c.id); }); UXD.emit("select"); } }, m[2]));
  }

  // =============== 페이지 탭 ===============
  N.renderPages = function (bar) {
    const ps = S.project.pages;
    UXD.fill(bar, h("div", { class: "pgs", role: "tablist", "aria-label": "페이지" }, ps.map((p, i) => {
      const t = h("button", { type: "button", role: "tab", class: "pg", "aria-selected": String(p.id === S.pageId), "data-page": p.id, title: UXD.floorplans[p.floorplan].label + (i === 0 ? " · 시작 화면" : "") + "\n두 번 클릭: 이름 변경 · 오른쪽 클릭: 메뉴" }, UXD.icon(i === 0 ? "home" : UXD.floorplans[p.floorplan].icon), p.name);
      t.addEventListener("click", () => UXD.actions.goPage(p.id));
      t.addEventListener("dblclick", () => UXD.actions.renamePage(p.id));
      t.addEventListener("contextmenu", (e) => { e.preventDefault(); UXD.actions.goPage(p.id); pageMenu(p, e.clientX, e.clientY); });
      return t;
    })), h("button", { type: "button", class: "pg add", id: "btnAddPage", onclick: () => UXD.dialogs.newPage({}) }, UXD.icon("add"), "페이지"), h("button", { type: "button", class: "ibtn", title: "페이지 메뉴", "aria-label": "페이지 메뉴", id: "btnPageMenu", onclick: (e) => { const r = e.currentTarget.getBoundingClientRect(); pageMenu(P.page(), r.left, r.top); } }, UXD.icon("overflow")));
  };
  function pageMenu(p, x, y) {
    const A = UXD.actions, i = S.project.pages.indexOf(p), mv = (d) => P.commit("페이지 순서", (q) => { q.pages.splice(i, 1); q.pages.splice(i + d, 0, p); });
    UXD.menu(x, y, p.name, [{ label: "이름 변경", icon: "edit", fn: () => A.renamePage(p.id) }, { label: "페이지 복제", icon: "duplicate", fn: () => A.dupPage(p.id) }, i > 0 && { label: "왼쪽으로 이동", icon: "arrow-left", fn: () => mv(-1) }, i < S.project.pages.length - 1 && { label: "오른쪽으로 이동", icon: "arrow-right", fn: () => mv(1) }, { label: "템플릿으로 저장", icon: "copy", fn: () => { A.select(null); A.saveTemplate(); } }, S.project.pages.length > 1 && { label: "페이지 삭제", icon: "delete", dng: 1, fn: () => A.delPage(p.id) }].filter(Boolean));
  }
})();
