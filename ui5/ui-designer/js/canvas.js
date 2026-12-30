/* 캔버스: 설계 → XMLView 렌더링, 선택/호버, 드래그앤드롭, 인라인 편집 */
(function () {
  "use strict";
  const UXD = window.UXD, h = UXD.h, T = UXD.tree, S = UXD.state;
  const C = (UXD.canvas = { device: "desktop", zoom: "fit", scale: 1 });
  const DEV = (UXD.devices = { desktop: { w: 1280, h: 800, label: "데스크톱" }, tablet: { w: 820, h: 1080, label: "태블릿" }, phone: { w: 390, h: 800, label: "휴대폰" } });
  let el = {}, view = null, seq = 0, rects = null, hover = null;

  C.init = function (host) {
    el.scroll = h("div", { class: "cv-scroll", id: "cvScroll", tabindex: "0", "aria-label": "설계 캔버스" });
    el.sizer = h("div", { class: "cv-sizer" });
    el.frame = h("div", { class: "cv-frame" });
    el.host = h("div", { class: "cv-host design", inert: true });
    el.over = h("div", { class: "cv-over" });
    el.hov = h("div", { class: "cv-hov", hidden: true });
    el.sel = h("div", { class: "cv-sel", hidden: true });
    el.drop = h("div", { class: "cv-drop", hidden: true });
    el.zone = h("div", { class: "cv-zone", hidden: true });
    el.pins = h("div", { class: "cv-pins" });
    UXD.put(el.over, el.zone, el.hov, el.sel, el.pins, el.drop);
    UXD.put(el.frame, el.host, el.over);
    UXD.put(el.sizer, el.frame);
    el.err = h("div", { class: "cv-err", hidden: true });
    UXD.put(el.scroll, el.err, el.sizer);
    UXD.put(host, el.scroll);
    C.el = el;
    new ResizeObserver(() => C.fit()).observe(el.scroll);
    new ResizeObserver(() => { C.dirty(); C.size(); C.paint(); }).observe(el.host);
    bind();
    C.fit();
  };

  // ---------- 크기/배율 ----------
  C.fit = function () {
    const d = DEV[C.device], avail = el.scroll.clientWidth - (innerWidth < 980 ? 24 : 48);
    if (C.device === "desktop") d.w = Math.max(1100, Math.min(1440, avail)); // 화면이 넓으면 넓게, 좁으면 축소
    C.scale = C.zoom === "fit" ? Math.max(0.3, Math.min(1, avail / d.w)) : C.zoom;
    el.frame.style.width = d.w + "px";
    el.host.style.minHeight = d.h + "px";
    el.frame.style.transform = `scale(${C.scale})`;
    el.frame.style.setProperty("--k", 1 / C.scale);
    C.size(); C.dirty(); C.paint();
    UXD.emit("zoom");
  };
  C.size = function () {
    el.sizer.style.width = DEV[C.device].w * C.scale + "px";
    el.sizer.style.height = el.frame.offsetHeight * C.scale + "px";
  };

  // ---------- 렌더링 ----------
  C.render = async function () {
    const page = UXD.P.page();
    if (!page || S.mode !== "design") return;
    const my = ++seq;
    let nv;
    const box = h("div", { class: "cv-layer pending" });
    try {
      const xml = UXD.pageXml(S.project, page, { design: true, ui: S.tab });
      nv = await UXD.ui5.XMLView.create({ definition: xml, id: "cv" + my });
      if (my !== seq) { nv.destroy(); return; }
      const data = UXD.mockData(S.project);
      const m = new UXD.ui5.JSONModel(data);
      nv.setModel(m);
      nv.setModel(new UXD.ui5.JSONModel({ edit: false }), "ui");
      const e = page.entity && UXD.P.entity(page.entity);
      if (e && ["objectPage", "dialog", "wizard"].includes(page.floorplan)) nv.bindElement("/" + e.name + "/0");
      UXD.put(el.host, box);
      nv.placeAt(box);
      await new Promise((r) => { let done = 0; const f = () => { if (!done++) r(); }; nv.addEventDelegate({ onAfterRendering: f }); setTimeout(f, 400); });
      if (my !== seq) { nv.destroy(); box.remove(); return; }
      // 마법사: 모든 단계를 펼쳐 보여준다
      if (page.floorplan === "wizard" && page.root.children.steps.length) {
        const w = nv.byId(page.root.id + "-wizard");
        if (w) { for (let i = 1; i < w.getSteps().length; i++) w.nextStep(); }
      }
      const old = view, oldBox = C.box;
      view = nv; C.view = nv; C.box = box;
      box.classList.remove("pending");
      if (oldBox) oldBox.remove();
      if (old) old.destroy();
      el.err.hidden = true;
    } catch (e) {
      if (nv && nv !== view) nv.destroy();
      box.remove();
      if (my !== seq) return;
      console.error("[UXD render]", e);
      el.err.hidden = false;
      el.err.textContent = "화면을 그리지 못했습니다: " + (e.message || e) + " — 실행취소(Ctrl+Z)로 되돌릴 수 있습니다.";
      return;
    }
    C.dirty(); C.size(); C.paint();
    [80, 300, 700].forEach((t) => setTimeout(() => { if (my === seq) { C.dirty(); C.paint(); } }, t));
    C.rendered = my;
    UXD.emit("rendered");
  };
  C.clear = function () { seq++; if (view) view.destroy(); if (C.box) C.box.remove(); view = C.view = C.box = null; C.dirty(); C.paint(); };

  // ---------- 노드 영역 ----------
  C.dirty = () => { rects = null; };
  const union = (l) => { const v = l.filter((r) => r && r.width > 0 && r.height > 0); if (!v.length) return null; const a = Math.min(...v.map((r) => r.left)), b = Math.min(...v.map((r) => r.top)), c = Math.max(...v.map((r) => r.right)), d = Math.max(...v.map((r) => r.bottom)); return { left: a, top: b, right: c, bottom: d, width: c - a, height: d - b }; };
  const domRect = (d) => (d ? d.getBoundingClientRect() : null);
  /** 화면 좌표계 노드 사각형 Map(id → {rect,node,parent,slot,depth}) */
  C.rects = function () {
    if (rects) return rects;
    const m = new Map(), page = UXD.P.page();
    if (!view || !page) return m;
    const rec = (n, parent, slot, depth) => {
      const kids = [];
      for (const s of Object.keys(n.children)) for (const k of n.children[s]) kids.push(rec(k, n, s, depth + 1));
      const d = UXD.types[n.type];
      let r = null;
      if (typeof d.dom === "function") r = union(d.dom(view, n).map((c) => domRect(c && c.getDomRef && c.getDomRef())));
      else if (d.dom !== "kids") { const c = view.byId(n.id); r = domRect(c && c.getDomRef()); if (r && !(r.width && r.height)) r = null; }
      if (!r) {
        r = union(kids.map((k) => k && k.rect));
        const c = d.dom === "kids" && view.byId(n.id);
        if (c && c.getFormElements) { const t = c.getTitle && c.getTitle(); r = union([r, domRect(t && document.getElementById(t.getId())), ...c.getFormElements().flatMap((e) => e.getFields().map((f) => domRect(f.getDomRef())))]); if (r) r = { left: r.left - 4, top: r.top - 4, right: r.right + 4, bottom: r.bottom + 4, width: r.width + 8, height: r.height + 8 }; }
      }
      if (n.type === "column" && r) { const t = view.byId(parent.id), tr = t && domRect(t.getDomRef()); if (tr) { const a = Math.max(r.left, tr.left), z = Math.min(r.right, tr.right); r = z - a > 2 ? { left: a, right: z, top: r.top, bottom: tr.bottom, width: z - a, height: tr.bottom - r.top } : null; } }
      const o = { rect: r, node: n, parent, slot, depth };
      m.set(n.id, o);
      return o;
    };
    rec(page.root, null, null, 0);
    rects = m;
    return m;
  };
  const inside = (r, x, y) => r && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  C.hit = function (x, y, skipId) {
    let best = null;
    const skip = skipId ? T.find(UXD.P.page().root, skipId) : null;
    C.rects().forEach((o) => {
      if (!inside(o.rect, x, y) || (skip && T.contains(skip.node, o.node.id))) return;
      if (!best || o.depth > best.depth || (o.depth === best.depth && o.rect.width * o.rect.height < best.rect.width * best.rect.height)) best = o;
    });
    return best;
  };
  const place = (d, r) => {
    const f = el.frame.getBoundingClientRect(), k = C.scale;
    Object.assign(d.style, { left: (r.left - f.left) / k + "px", top: (r.top - f.top) / k + "px", width: r.width / k + "px", height: r.height / k + "px" });
  };

  // ---------- 선택/호버 표시 ----------
  C.paint = function () {
    if (!el.over) return;
    const m = C.rects(), page = UXD.P.page();
    const s = S.sel && m.get(S.sel);
    el.sel.hidden = !(s && s.rect) || S.mode !== "design";
    if (!el.sel.hidden) {
      place(el.sel, s.rect);
      const key = s.node.id + "|" + (page && page.id);
      if (el.sel.dataset.k !== key) { el.sel.dataset.k = key; UXD.fill(el.sel, toolbar(s)); }
      const f = el.frame.getBoundingClientRect();
      el.sel.classList.toggle("low", (s.rect.top - f.top) / C.scale < 34 / C.scale);
      el.sel.classList.toggle("rt", s.rect.left - f.left > f.width * 0.6);
    }
    const hv = hover && hover !== S.sel && m.get(hover);
    el.hov.hidden = !(hv && hv.rect) || !!UXD.dnd.active;
    if (!el.hov.hidden) { place(el.hov, hv.rect); el.hov.dataset.l = UXD.types[hv.node.type].label; }
    UXD.fill(el.pins);
    let i = 0;
    m.forEach((o) => { if (o.node.note && o.rect) { const p = h("div", { class: "cv-pin", title: o.node.note }, String(++i)); place(p, o.rect); p.style.width = p.style.height = ""; p.style.left = parseFloat(p.style.left) + o.rect.width / C.scale + "px"; UXD.put(el.pins, p); } });
  };
  function toolbar(o) {
    const n = o.node, d = UXD.types[n.type], A = UXD.actions;
    const b = (ic, title, fn, cls) => h("button", { type: "button", class: "tb " + (cls || ""), title, "aria-label": title, onpointerdown: (e) => e.stopPropagation(), onclick: (e) => { e.stopPropagation(); fn(); } }, UXD.icon(ic));
    return h("div", { class: "cv-tb", role: "toolbar", "aria-label": d.label + " 도구" },
      d.root ? null : h("span", { class: "tb grip", title: "끌어서 옮기기", "data-grip": "1" }, UXD.icon("vertical-grip")),
      h("span", { class: "tb-l" }, d.label),
      d.root ? null : b("arrow-top", "상위 요소 선택 (Esc)", () => A.selectParent()),
      d.root ? null : b("navigation-up-arrow", "앞으로 이동 (Alt+↑)", () => A.nudge(-1)),
      d.root ? null : b("navigation-down-arrow", "뒤로 이동 (Alt+↓)", () => A.nudge(1)),
      d.root ? null : b("duplicate", "복제 (Ctrl+D)", () => A.duplicate()),
      b("notes", "AI에게 남길 메모", () => A.focusNote()),
      d.root ? null : b("delete", "삭제 (Delete)", () => A.remove(), "dng"));
  }
  C.reveal = function (id) {
    const o = C.rects().get(id);
    if (!o || !o.rect) return;
    const v = el.scroll.getBoundingClientRect();
    if (o.rect.top < v.top + 40 || o.rect.top > v.bottom - 80) el.scroll.scrollBy({ top: o.rect.top - v.top - 90, behavior: "auto" });
  };

  // ---------- 포인터 ----------
  function bind() {
    let down = null;
    el.over.addEventListener("pointermove", (e) => {
      if (down || UXD.dnd.active) return;
      const o = C.hit(e.clientX, e.clientY), id = o && o.node.id;
      if (id !== hover) { hover = id; C.paint(); }
    });
    el.over.addEventListener("pointerleave", () => { hover = null; C.paint(); });
    el.scroll.addEventListener("scroll", () => C.dirty(), { passive: true });
    el.over.addEventListener("pointerdown", (e) => {
      if (e.button || S.mode !== "design") return;
      const grip = e.target.closest("[data-grip]");
      const o = grip ? C.rects().get(S.sel) : C.hit(e.clientX, e.clientY);
      down = { x: e.clientX, y: e.clientY };
      if (!o) { UXD.actions.select(null); down = null; return; }
      // 이미 선택된 요소의 안쪽을 끌면 선택된 요소를 옮긴다
      const cur = S.sel && T.find(UXD.P.page().root, S.sel);
      const target = !grip && cur && cur.node.id !== o.node.id && e.altKey && T.contains(cur.node, o.node.id) ? cur.node : o.node;
      const movable = !UXD.types[target.type].root;
      el.scroll.focus({ preventScroll: true });
      const up = () => { down = null; window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up); };
      window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
      if (movable && (e.pointerType !== "touch" || grip)) UXD.dnd.arm(e, { kind: "move", id: target.id, label: UXD.nodeName(S.project, UXD.P.page(), target), type: target.type }, () => !grip && UXD.actions.select(o.node.id));
      else UXD.actions.select(o.node.id);
    });
    el.over.addEventListener("dblclick", (e) => {
      const o = C.hit(e.clientX, e.clientY);
      if (o && !e.target.closest(".cv-tb")) C.inline(o);
    });
    el.over.addEventListener("contextmenu", (e) => {
      if (S.mode !== "design") return;
      e.preventDefault();
      const o = C.hit(e.clientX, e.clientY);
      if (o) { UXD.actions.select(o.node.id); UXD.menuFor(o.node, e.clientX, e.clientY); }
    });
    el.scroll.addEventListener("wheel", (e) => { if (!e.ctrlKey) return; e.preventDefault(); UXD.actions.zoom(e.deltaY < 0 ? 1 : -1); }, { passive: false });
    el.scroll.addEventListener("pointerdown", (e) => { if (e.target === el.scroll || e.target === el.sizer) UXD.actions.select(null); });
  }

  /** 더블클릭: 문구를 화면에서 바로 수정 */
  C.inline = function (o) {
    const n = o.node, d = UXD.types[n.type];
    const pr = d.props.find((p) => p.main && ["text", "area"].includes(p.kind)) || (d.bound && d.props.find((p) => p.k === "label"));
    if (!pr || !o.rect) return;
    const f = d.bound ? UXD.nodeName(S.project, UXD.P.page(), n) : n.props[pr.k] || "";
    const inp = h("input", { class: "cv-inline", value: f, "aria-label": pr.label });
    place(inp, o.rect);
    inp.style.width = Math.max(180, Math.min(o.rect.width / C.scale, 480)) + "px"; inp.style.height = "";
    let done = false;
    const end = (ok) => { if (done) return; done = true; const v = inp.value; inp.remove(); if (ok && v !== f) UXD.actions.setProp(n.id, pr.k, v); el.scroll.focus({ preventScroll: true }); };
    inp.addEventListener("keydown", (e) => { e.stopPropagation(); if (e.key === "Enter" && !e.isComposing) end(true); if (e.key === "Escape") end(false); });
    inp.addEventListener("blur", () => end(true));
    inp.addEventListener("pointerdown", (e) => e.stopPropagation());
    inp.addEventListener("dblclick", (e) => e.stopPropagation());
    UXD.put(el.over, inp); inp.focus(); inp.select();
  };

  // =====================================================================
  // 드래그앤드롭
  // =====================================================================
  const D = (UXD.dnd = { active: null, target: null });
  let ghost = null, raf = 0, last = null;

  /**
   * payload:
   *  {kind:'new', type, props}      팔레트 요소
   *  {kind:'move', id, type}        기존 노드
   *  {kind:'fields', entity, names} 데이터 필드(여러 개 가능)
   *  {kind:'entity', entity}        데이터 전체
   *  {kind:'block', make}           블록 템플릿
   */
  D.arm = function (e, payload, onClick) {
    const sx = e.clientX, sy = e.clientY, pid = e.pointerId;
    let started = false;
    const move = (ev) => {
      if (ev.pointerId !== pid) return;
      if (!started) {
        const dx = Math.abs(ev.clientX - sx), dy = Math.abs(ev.clientY - sy);
        if (Math.hypot(dx, dy) < 5) return;
        started = true; start(payload, ev);
      }
      ev.preventDefault(); last = ev;
      if (!raf) raf = requestAnimationFrame(() => { raf = 0; if (D.active) over(last); });
    };
    const fin = (ev, cancel) => {
      if (ev && ev.pointerId !== undefined && ev.pointerId !== pid) return;
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", cx); window.removeEventListener("keydown", key, true);
      if (!started) { if (!cancel && onClick) onClick(ev); return; }
      if (!cancel && ev) over(ev);
      const t = D.target; stop();
      if (!cancel) { if (t) drop(payload, t, ev); else if (overCanvas(ev)) UXD.toast(D.why || "여기에는 놓을 수 없습니다.", "warn"); }
    };
    const up = (ev) => fin(ev, false), cx = (ev) => fin(ev, true), key = (ev) => { if (ev.key === "Escape") { ev.stopPropagation(); ev.preventDefault(); fin(null, true); } };
    window.addEventListener("pointermove", move, { passive: false }); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", cx); window.addEventListener("keydown", key, true);
  };
  /** 터치: 길게 누르면(0.35초) 끌기 시작. 그 전에 움직이면 목록 스크롤로 둔다 */
  D.touch = function (node, payload) {
    let on = false, t = 0;
    const off = () => { clearTimeout(t); t = 0; };
    node.classList.add("hold");
    node.addEventListener("pointerdown", (e) => {
      if (e.pointerType !== "touch" || e.target.tagName === "INPUT") return;
      const x = e.clientX, y = e.clientY; on = false; off();
      const mv = (ev) => { if (!on && Math.hypot(ev.clientX - x, ev.clientY - y) > 8) off(); };
      const end = () => { off(); window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", end); window.removeEventListener("pointercancel", end); setTimeout(() => { on = false; }, 50); };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", end); window.addEventListener("pointercancel", end);
      t = setTimeout(() => { on = true; if (navigator.vibrate) navigator.vibrate(15); D.arm(e, payload()); }, 350);
    });
    node.addEventListener("touchmove", (e) => { if (on && e.cancelable) e.preventDefault(); }, { passive: false });
    node.addEventListener("click", (e) => { if (on) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
    node.addEventListener("contextmenu", (e) => { if (on || t) { e.preventDefault(); e.stopImmediatePropagation(); } });
  };
  const overCanvas = (e) => { const r = el.scroll.getBoundingClientRect(); return e && inside(r, e.clientX, e.clientY); };
  let scrollT = 0;
  function start(p, e) {
    D.active = p; hover = null; C.dirty();
    document.body.classList.add("dragging"); document.body.classList.toggle("treedrag", UXD.panels.left === "tree" && document.body.classList.contains("left-open"));
    if (getSelection()) getSelection().removeAllRanges();
    ghost = h("div", { class: "ghost" }, h("b", {}, p.label || "요소"), h("small", {}));
    UXD.put(document.body, ghost);
    clearInterval(scrollT);
    scrollT = setInterval(() => {
      if (!last) return;
      const r = el.scroll.getBoundingClientRect();
      if (last.clientX < r.left || last.clientX > r.right) return;
      const dy = last.clientY < r.top + 50 ? -14 : last.clientY > r.bottom - 50 ? 14 : 0;
      if (dy) { el.scroll.scrollTop += dy; C.dirty(); over(last); }
    }, 30);
  }
  function stop() {
    D.active = null; D.target = null; clearInterval(scrollT); last = null;
    if (ghost) ghost.remove(); ghost = null;
    el.drop.hidden = el.zone.hidden = true;
    document.body.classList.remove("dragging", "nodrop");
    UXD.emit("dragend");
    C.paint();
  }
  function over(e) {
    const p = D.active;
    if (!p) return;
    ghost.style.transform = `translate(${e.clientX + 14}px,${e.clientY + 12}px)`;
    const tree = document.elementFromPoint(e.clientX, e.clientY);
    const row = tree && tree.closest && tree.closest("[data-tree]");
    D.why = "";
    D.target = row ? UXD.panels.treeTarget(row, e, p) : overCanvas(e) ? D.resolve(p, e.clientX, e.clientY) : null;
    el.drop.hidden = el.zone.hidden = true;
    if (D.target && !row) mark(D.target);
    UXD.emit("dragover", row ? D.target : null);
    document.body.classList.toggle("nodrop", !D.target);
    ghost.lastChild.textContent = D.target ? describe(D.target) : overCanvas(e) || row ? D.why || "여기에는 놓을 수 없음" : "";
  }
  const describe = (t) => { const d = UXD.types[t.parent.type]; const s = Object.keys(d.slots).length > 1 ? " › " + d.slots[t.slot].label : ""; return `${UXD.types[t.parent.type].label}${s}에 ${t.verb || "추가"}`; };

  function mark(t) {
    const m = C.rects(), P = m.get(t.parent.id), list = t.parent.children[t.slot].filter((k) => k.id !== (D.active.kind === "move" && D.active.id)), rs = list.map((k) => m.get(k.id)).map((o) => o && o.rect);
    if (P && P.rect) { el.zone.hidden = false; place(el.zone, zoneRect(t.parent, t.slot, P.rect)); }
    const vis = rs.filter(Boolean);
    if (!vis.length) return;
    const dir = UXD.types[t.parent.type].slots[t.slot].dir, horiz = dir !== "v";
    const at = rs[t.vi === undefined ? t.index : t.vi], prev = rs[(t.vi === undefined ? t.index : t.vi) - 1];
    const useAfter = !at || (horiz && prev && t.after);
    const r = useAfter ? prev || vis[vis.length - 1] : at, w = 4;
    el.drop.hidden = false;
    if (horiz) { const x = useAfter ? r.right + 1 : r.left - w - 1; place(el.drop, { left: x, top: r.top, width: w, height: r.height }); }
    else { const y = useAfter ? r.bottom + 2 : r.top - w - 2; place(el.drop, { left: r.left, top: y, width: r.width, height: w }); }
  }
  /** 슬롯이 차지하는 영역(표시·거리 계산용) */
  function zoneRect(n, slot, base) {
    const m = C.rects(), ks = union(n.children[slot].map((k) => m.get(k.id)).map((o) => o && o.rect));
    const slots = Object.keys(UXD.types[n.type].slots);
    if (slots.length === 1) return base;
    const root = UXD.types[n.type].root;
    const other = view && ((slot === "footer" && view.byId(n.id + "-footer")) || (slot === "actions" && n.type === "table" && view.byId(n.id + "-tb")));
    const o = other && domRect(other.getDomRef());
    if (o && o.height) return o;
    if (slot === "actions" && root) { const t = view.getDomRef() && view.getDomRef().querySelector(".sapFDynamicPageTitle,.sapUxAPObjectPageHeaderTitle"); if (t) return domRect(t); }
    if (slot === "header" && root) { const t = view.getDomRef().querySelector(".sapFDynamicPageHeader,.sapUxAPObjectPageHeaderContent,.sapUxAPObjectPageHeaderDetails"); if (t && t.getBoundingClientRect().height) return domRect(t); }
    if (ks && !root) return ks;
    if (root && (slot === "content" || slot === "sections")) { const t = view.getDomRef().querySelector(".sapFDynamicPageContentWrapper,.sapUxAPObjectPageContainer,.uxdDialogBody"); if (t) return domRect(t); }
    return ks || base;
  }
  const dist = (r, x, y) => { const dx = Math.max(r.left - x, 0, x - r.right), dy = Math.max(r.top - y, 0, y - r.bottom); return Math.hypot(dx, dy); };

  // ----- 변환 규칙: 놓는 위치에 맞게 요소를 바꾼다 -----
  const BOUND = { filter: "filterField", column: "column", field: "field", facet: "headerField" };
  /** payload 를 slot 에 놓을 수 있으면 {make, verb} */
  D.fit = function (p, parent, slotName) {
    const d = UXD.types[parent.type], slot = d.slots && d.slots[slotName], P = UXD.P;
    if (!slot) return null;
    const ok = (t) => UXD.accepts(slot, t), page = P.page();
    const boundTag = slot.accept.find((a) => BOUND[a]);
    const entHere = () => { const g = UXD.gen(S.project, page, true); return g.entityOf(parent); };
    const wrapSection = (nodes, title) => [P.make("section", { title: title || UXD.nodeTitle(nodes[0]) || "새 섹션" }, nodes)];

    if (p.kind === "fields" || p.kind === "entity") {
      const e = P.entity(p.entity), fs = (p.names || e.fields.map((f) => f.name)).map((k) => e.fields.find((f) => f.name === k)).filter(Boolean);
      if (!fs.length && p.kind === "fields") return null;
      if (boundTag) {
        const cur = entHere();
        const container = UXD.types[parent.type].props.some((q) => q.k === "entity") ? parent : null;
        const fresh = container && !parent.children[slotName].length;
        if (cur && cur.id !== e.id && !fresh) { D.why = `이 ${d.label}은 '${cur.label}' 데이터를 사용합니다`; return null; }
        const have = parent.children[slotName].map((k) => k.props.field), add = fs.filter((f) => !have.includes(f.name));
        if (!add.length) { D.why = "이미 들어 있는 필드입니다"; return null; }
        const own = page.entity;
        return { verb: (fs.length > 1 ? add.length + "개 필드 " : "") + "추가", make: () => add.map((f) => P.make(BOUND[boundTag], { field: f.name })), pre: () => { if (container && (!cur || cur.id !== e.id)) container.props.entity = e.id; else if (!cur) { if (!own) page.entity = e.id; } } };
      }
      if (parent.type === "form" && slotName === "groups") {
        const cur = entHere();
        if (cur && cur.id !== e.id && parent.children.groups.some((q) => q.children.fields.length)) { D.why = `이 폼은 '${cur.label}' 데이터를 사용합니다`; return null; }
        return { verb: "새 그룹으로 추가", make: () => [P.make("formGroup", { title: e.label }, fs.map((f) => P.make("field", { field: f.name })))], pre: () => { parent.props.entity = e.id; } };
      }
      if (ok("table") || ok("section")) return { ask: { e, fs, wrap: !ok("table") }, verb: "추가 (형태 선택)", make: (kind) => { const r = UXD.fromFields(kind || "table", e, fs, page); return ok("table") ? r : wrapSection(r, e.label); } };
      return null;
    }

    let type = p.type, props = p.props;
    if (p.kind === "block") {
      const ns = p.make(), all = (t) => ns.every((q) => UXD.accepts(slot, q.type) || (t && t.includes(q.type)));
      if (all()) return { make: () => p.make(), pre: p.pre };
      if (ok("section") && ns.every((q) => UXD.accepts(UXD.types.section.slots.content, q.type)) && !ns.every((q) => UXD.types[q.type].tags.includes("action"))) return { verb: "새 섹션으로 추가", make: () => wrapSection(p.make(), p.label), pre: p.pre };
      return null;
    }
    const src = p.kind === "move" ? T.find(page.root, p.id) : null;
    const nodeOf = () => (src ? src.node : P.make(type, props));
    if (ok(type)) {
      if (src && UXD.types[type].bound && src.node.props.field) {
        // 다른 데이터의 컨테이너로 옮기면 바인딩이 깨지므로 막는다
        const g = UXD.gen(S.project, page, true), a = g.entityOf(src.node), b = g.entityOf(parent);
        if (a && b && a.id !== b.id) { D.why = `'${b.label}' 데이터에는 이 필드가 없습니다`; return null; }
      }
      return { move: !!src, verb: src ? "이동" : "추가", make: () => [nodeOf()], pre: () => autoEntity(nodeOf, parent, page) };
    }
    // 필드 계열끼리: 같은 데이터면 복사해 넣는다 (컬럼 → 필터 등)
    if (src && UXD.types[type].bound && boundTag && src.node.props.field) {
      const g = UXD.gen(S.project, page, true), a = g.entityOf(src.node), b = g.entityOf(parent);
      if (a && b && a.id === b.id) { if (parent.children[slotName].some((k) => k.props.field === src.node.props.field)) { D.why = "이미 들어 있는 필드입니다"; return null; } return { verb: `${UXD.types[BOUND[boundTag]].label}로 복사`, make: () => [P.make(BOUND[boundTag], { field: src.node.props.field })] }; }
    }
    // 입력 요소 → 폼 필드
    if (type === "input" && slot.accept.includes("field")) {
      const q = src ? src.node.props : props;
      return { replaceSrc: !!src, verb: "폼 필드로 추가", make: () => [P.make("field", { label: q.label, control: q.control, options: q.options || "", required: !!q.required, placeholder: q.placeholder || "" })] };
    }
    if (type === "input" && slot.accept.includes("group")) return { replaceSrc: !!src, verb: "새 그룹으로 추가", make: () => { const q = src ? src.node.props : props; return [P.make("formGroup", { title: "새 그룹" }, [P.make("field", { label: q.label, control: q.control, options: q.options || "" })])]; } };
    if (type === "input" && slot.accept.includes("filter")) { D.why = "필터바에는 '데이터' 탭의 필드를 놓으세요"; return null; }
    if (type === "formGroup" && ok("form")) return { move: !!src, verb: "새 폼으로 추가", make: () => { const g = src && UXD.gen(S.project, page, true).entityOf(src.node); return [P.make("form", { mode: "edit", entity: g ? g.id : "" }, [src ? src.node : P.make("formGroup", props, [P.make("field", { label: "필드 1" }), P.make("field", { label: "필드 2" })])])]; } };
    if (type === "form" && !src && slot.accept.includes("group")) return { verb: "새 그룹으로 추가", make: () => [P.make("formGroup", { title: "새 그룹" })] };
    // 오브젝트 페이지 섹션 영역: 자동으로 섹션을 만든다
    if (ok("section") && UXD.accepts(UXD.types.section.slots.content, type) && !(type === "button")) return { move: !!src, verb: "새 섹션으로 추가", make: () => wrapSection([src ? src.node : fresh(type, props, page)]) };
    if (ok("section") && type === "formGroup") return { move: !!src, verb: "새 섹션으로 추가", make: () => wrapSection([P.make("form", { mode: "toggle" }, [src ? src.node : P.make("formGroup", props)])]) };
    if (type === "section" && ok("panel")) return { move: !!src, verb: "패널로 추가", make: () => [P.make("panel", { title: src ? src.node.props.title : "패널" }, src ? src.node.children.content : [])] };
    return null;
  };
  /** 새 요소에 기본 내용 채우기 */
  function fresh(type, props, page) {
    const P = UXD.P, nd = P.make(type, props);
    const e = page.entity && P.entity(page.entity);
    if (type === "form") { nd.props.mode = page.floorplan === "objectPage" ? "toggle" : "edit"; if (!page.entity) nd.children.groups = [P.make("formGroup", { title: "기본 정보" }, [P.make("field", { label: "필드 1" }), P.make("field", { label: "필드 2" })])]; else nd.children.groups = [P.make("formGroup", { title: "기본 정보" })]; }
    if (type === "tabs") nd.children.tabs = [P.make("tab", { title: "탭 1" }), P.make("tab", { title: "탭 2" })];
    if (type === "grid") nd.children.content = [];
    if (["table", "list", "chart", "filterBar", "form"].includes(type) && !nd.props.entity && e) {
      if (!(type === "table" && page.floorplan === "objectPage")) nd.props.entity = e.id;
      else { const c = S.project.entities.find((q) => q.parent === e.id); nd.props.entity = c ? c.id : e.id; }
    }
    if (["table", "list", "chart"].includes(type) && !nd.props.entity && S.project.entities.length === 1) nd.props.entity = S.project.entities[0].id;
    const ne = nd.props.entity && P.entity(nd.props.entity);
    if (ne && type === "table") { nd.props.title = ne.label; nd.children.columns = ne.fields.filter((f) => f.type !== "text").slice(0, 6).map((f, i) => P.make("column", { field: f.name, importance: i < 2 ? "High" : "Medium" })); }
    if (ne && type === "list") { nd.props.title = ne.label; const k = ne.fields.filter((f) => f.type === "string"); nd.props.titleField = (k[1] || ne.fields[0] || {}).name || ""; nd.props.descField = (ne.fields[0] || {}).name || ""; const s = ne.fields.find((f) => f.values && f.values.length); if (s) nd.props.infoField = s.name; }
    if (ne && type === "chart") { const dm = ne.fields.find((f) => f.values && f.values.length) || ne.fields.find((f) => f.type === "string" && !f.key), ms = ne.fields.find((f) => f.type === "amount" || f.type === "quantity"); nd.props.dimension = dm ? dm.name : ""; nd.props.measure = ms ? ms.name : ""; }
    return nd;
  }
  UXD.freshNode = fresh;
  function autoEntity() { }
  UXD.nodeTitle = (n) => n && (n.props.title || (n.type === "form" ? "기본 정보" : UXD.types[n.type].label));
  /** 필드 묶음 → 블록 */
  UXD.fromFields = function (kind, e, fs, page) {
    const P = UXD.P, half = Math.ceil(fs.length / 2);
    if (kind === "form") return [P.make("form", { entity: e.id, mode: page.floorplan === "objectPage" ? "toggle" : "edit" }, fs.length > 5 ? [P.make("formGroup", { title: "기본 정보" }, fs.slice(0, half).map((f) => P.make("field", { field: f.name }))), P.make("formGroup", { title: "추가 정보" }, fs.slice(half).map((f) => P.make("field", { field: f.name })))] : [P.make("formGroup", { title: e.label }, fs.map((f) => P.make("field", { field: f.name })))])];
    if (kind === "filterBar") return [P.make("filterBar", { entity: e.id }, fs.slice(0, 6).map((f) => P.make("filterField", { field: f.name })))];
    if (kind === "chart" || kind === "list") {
      const nd = fresh(kind, { entity: e.id }, page);
      if (kind === "chart") { const dm = fs.find((f) => !UXD.isNum(f)), ms = fs.find((f) => UXD.isNum(f)); if (dm) nd.props.dimension = dm.name; if (ms) nd.props.measure = ms.name; nd.props.title = e.label; }
      return [nd];
    }
    return [P.make("table", { title: e.label, entity: e.id }, { columns: fs.filter((f) => fs.length < 4 || f.type !== "text").map((f, i) => P.make("column", { field: f.name, importance: i < 2 ? "High" : "Medium" })) })];
  };

  /** 화면 좌표 → 놓을 위치 */
  D.resolve = function (p, x, y) {
    const page = UXD.P.page();
    if (!page || !view) return null;
    const m = C.rects(), hit = C.hit(x, y, p.kind === "move" ? p.id : null) || (overCanvas({ clientX: x, clientY: y }) ? m.get(page.root.id) : null);
    let cur = hit;
    const self = p.kind === "move" ? p.id : null;
    while (cur) {
      const n = cur.node, d = UXD.types[n.type];
      if (d.slots && !(self && T.contains(T.find(page.root, self).node, n.id))) {
        const c = Object.keys(d.slots).map((s) => ({ s, f: D.fit(p, n, s) })).filter((q) => q.f);
        if (c.length) {
          c.forEach((q) => { q.d = dist(zoneRect(n, q.s, cur.rect || { left: 0, top: 0, right: 0, bottom: 0 }), x, y); });
          c.sort((a, b) => a.d - b.d);
          return at(n, c[0].s, c[0].f, x, y);
        }
        if (n.type === "tabs") { // 탭 머리/내용 → 활성 탭
          const t = n.children.tabs.find((k) => k.id === S.tab[n.id]) || n.children.tabs[0];
          const f = t && D.fit(p, t, "content");
          if (f) return at(t, "content", f, x, y);
        }
      }
      cur = cur.parent ? m.get(cur.parent.id) : null;
    }
    return null;
  };
  function at(n, slot, f, x, y) {
    const m = C.rects(), dir = UXD.types[n.type].slots[slot].dir, mv = D.active && D.active.kind === "move" ? D.active.id : null;
    const list = n.children[slot].filter((k) => k.id !== mv);
    let i = list.length, after = false;
    const rs = list.map((k) => { const o = m.get(k.id); return o && o.rect; });
    if (dir === "v") { for (let k = 0; k < rs.length; k++) if (rs[k] && y < rs[k].top + rs[k].height / 2) { i = k; break; } }
    else {
      // 가로/줄바꿈: 같은 줄에서 가장 가까운 요소 기준
      let best = -1, bd = Infinity;
      rs.forEach((r, k) => { if (!r) return; const dy = Math.max(r.top - y, 0, y - r.bottom), dx = Math.abs(x - (r.left + r.width / 2)); const q = dy * 10 + dx; if (q < bd) { bd = q; best = k; } });
      if (best >= 0) { after = x > rs[best].left + rs[best].width / 2; i = best + (after ? 1 : 0); }
    }
    return { parent: n, slot, index: i, vi: i, after, fit: f, verb: f.verb };
  }

  // ----- 놓기 -----
  function drop(p, t, ev) {
    if (t.fit.ask) {
      const a = t.fit.ask, one = a.fs.length === 1;
      const opt = [["table", "테이블", "table-view", "여러 건을 표로"], ["form", "폼", "form", "한 건을 입력/조회"], one ? null : ["filterBar", "필터바", "filter", "조회 조건으로"], ["list", "리스트", "list", "간단한 목록"], ["chart", "차트", "bar-chart", "집계 그래프"]].filter(Boolean);
      UXD.menu(ev.clientX, ev.clientY, `'${a.e.label}' ${one ? a.fs[0].label + " 필드를" : a.fs.length + "개 필드를"} 어떻게 보여줄까요?`, opt.map(([k, l, ic, ds]) => ({ label: l, icon: ic, desc: ds, fn: () => D.commit(p, t, k) })));
      return;
    }
    D.commit(p, t);
  }
  D.commit = function (p, t, kind) {
    let ids = [];
    UXD.P.commit(t.verb === "이동" ? "이동" : "추가", () => {
      const page = UXD.P.page(), par = T.find(page.root, t.parent.id).node;
      if (t.fit.pre) t.fit.pre();
      let nodes = t.fit.make(kind);
      const mv = p.kind === "move" && (t.fit.move || t.fit.replaceSrc);
      if (p.kind === "new" && nodes.length === 1 && nodes[0].type === p.type) nodes = [fresh(p.type, p.props, page)];
      if (mv) { const s = T.find(page.root, p.id); s.parent.children[s.slot].splice(s.index, 1); }
      if (!t.fit.move) nodes.forEach((n) => UXD.P.reId(n)); else nodes.forEach((n) => T.walk(n, (k) => { if (!k.id) k.id = UXD.P.newId(k.type); }));
      par.children[t.slot].splice(t.index, 0, ...nodes);
      ids = nodes.map((n) => n.id);
      S.sel = ids[0];
      UXD.actions.openTabs(ids[0]);
    });
    UXD.emit("select");
    return ids;
  };
  /** 클릭으로 추가: 선택 위치 근처의 알맞은 곳을 찾는다 */
  D.auto = function (p) {
    const page = UXD.P.page();
    const chain = S.sel ? T.path(page.root, S.sel).reverse() : [page.root];
    if (!chain.includes(page.root)) chain.push(page.root);
    D.why = "";
    const tryNode = (n, below) => {
      const d = UXD.types[n.type];
      const pref = Object.keys(d.slots || {});
      if (n.type === "dynamicPage" || n.type === "objectPage") pref.sort((a, b) => { const w = { content: 0, sections: 0, header: p.type === "filterBar" ? -1 : 1, actions: 2, footer: 3 }; return w[a] - w[b]; });
      for (const s of pref) { const f = D.fit(p, n, s); if (f) { const i = below ? n.children[s].findIndex((k) => k.id === below.id || T.contains(k, below.id)) : -1; return { parent: n, slot: s, index: i >= 0 ? i + 1 : n.children[s].length, fit: f, verb: f.verb }; } }
      if (n.type === "tabs") { const t = n.children.tabs.find((k) => k.id === S.tab[n.id]) || n.children.tabs[0]; return t ? tryNode(t) : null; }
      return null;
    };
    for (let i = 0; i < chain.length; i++) { const r = tryNode(chain[i], i ? chain[i - 1] : null); if (r) return r; }
    // 자식 중에서 찾기 (예: 페이지 선택 상태에서 폼 그룹에 넣는 필드)
    let r = null;
    T.walk(page.root, (n) => { if (r) return false; r = tryNode(n); });
    return r;
  };
  D.add = function (p, ev) {
    const t = D.auto(p);
    if (!t) { UXD.toast(D.why || `이 페이지에는 '${p.label}' 을(를) 넣을 수 있는 곳이 없습니다.`, "warn"); return null; }
    drop(p, t, ev || { clientX: innerWidth / 2, clientY: innerHeight / 2 });
    return t;
  };
})();
