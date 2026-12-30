/* 공통 유틸 + 프로젝트 모델(저장·실행취소) */
(function () {
  "use strict";
  const UXD = (window.UXD = window.UXD || {});

  // ---------- DOM ----------
  UXD.h = function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if (k === "value") el.value = v;
      else if (k === "checked") el.checked = !!v;
      else el.setAttribute(k, v === true ? "" : v);
    }
    return UXD.put(el, ...kids);
  };
  /** 자식 추가: 배열은 펼치고 null·false 는 건너뛴다 (DOM append 는 이들을 글자로 찍는다) */
  UXD.put = (el, ...kids) => { kids.flat(Infinity).forEach((c) => { if (c !== null && c !== undefined && c !== false) el.append(c.nodeType ? c : String(c)); }); return el; };
  UXD.fill = (el, ...kids) => { el.replaceChildren(); return UXD.put(el, ...kids); };
  UXD.icon = function (name, cls) {
    const pool = UXD.ui5 && UXD.ui5.IconPool;
    const info = pool && pool.getIconInfo(name);
    return UXD.h("span", { class: "ic " + (cls || ""), "aria-hidden": "true" }, info ? info.content : "");
  };
  UXD.clone = (o) => JSON.parse(JSON.stringify(o));
  UXD.debounce = (fn, ms) => {
    let t;
    const f = (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
    f.cancel = () => clearTimeout(t);
    return f;
  };
  UXD.ident = (s) => String(s || "").replace(/[^A-Za-z0-9_]/g, "").replace(/^[^A-Za-z]+/, "");

  // ---------- 안전한 저장소 (차단된 환경이면 메모리) ----------
  const mem = {};
  UXD.storage = {
    ok: (() => { try { localStorage.setItem("uxd.t", "1"); localStorage.removeItem("uxd.t"); return true; } catch (e) { return false; } })(),
    get(k) { try { const v = this.ok ? localStorage.getItem(k) : mem[k]; return v ? JSON.parse(v) : null; } catch (e) { return null; } },
    set(k, v) {
      const s = JSON.stringify(v);
      if (!this.ok) { mem[k] = s; return true; }
      try { localStorage.setItem(k, s); return true; } catch (e) { return false; }
    },
    del(k) { if (this.ok) localStorage.removeItem(k); else delete mem[k]; }
  };

  // ---------- 이벤트 ----------
  const subs = {};
  UXD.on = (ev, fn) => { (subs[ev] = subs[ev] || []).push(fn); };
  UXD.emit = (ev, ...a) => { (subs[ev] || []).forEach((f) => f(...a)); };

  // ---------- 노드 트리 ----------
  const T = (UXD.tree = {
    def: (n) => UXD.types[n.type],
    kids(n) {
      const c = n.children || {};
      return Object.keys(c).reduce((a, s) => a.concat(c[s]), []);
    },
    walk(n, fn, parent, slot, depth) {
      depth = depth || 0;
      if (fn(n, parent, slot, depth) === false) return;
      for (const s of Object.keys(n.children || {})) for (const k of n.children[s].slice()) T.walk(k, fn, n, s, depth + 1);
    },
    find(root, id) {
      let r = null;
      T.walk(root, (n, p, s, d) => { if (r) return false; if (n.id === id) { r = { node: n, parent: p, slot: s, depth: d, index: p ? p.children[s].indexOf(n) : -1 }; return false; } });
      return r;
    },
    path(root, id) {
      const out = [];
      let cur = T.find(root, id);
      while (cur) { out.unshift(cur.node); cur = cur.parent ? T.find(root, cur.parent.id) : null; }
      return out;
    },
    contains(n, id) { return !!T.find(n, id); }
  });

  // ---------- 프로젝트 저장소 ----------
  const st = (UXD.state = { project: null, pageId: null, sel: null, tab: {}, mode: "design", undo: [], redo: [] });
  let lastKey = null, lastTime = 0;

  UXD.P = {
    get p() { return st.project; },
    page(id) { return st.project && st.project.pages.find((x) => x.id === (id || st.pageId)); },
    entity(id) { return st.project.entities.find((e) => e.id === id); },
    field(eid, name) { const e = this.entity(eid); return e && e.fields.find((f) => f.name === name); },
    newId(prefix) { st.project.seq = (st.project.seq || 0) + 1; return prefix + "_" + st.project.seq; },
    /** 노드에 새 id 부여(복제/템플릿 삽입) */
    reId(node) {
      T.walk(node, (n) => { n.id = this.newId(n.type); });
      return node;
    },
    /** 노드 생성: slots 기본 채움 */
    make(type, props, children) {
      const d = UXD.types[type];
      if (!d) throw new Error("unknown type " + type);
      const n = { id: "", type, props: {}, children: {} };
      for (const p of d.props) if (p.def !== undefined) n.props[p.k] = p.def;
      Object.assign(n.props, props || {});
      for (const s of Object.keys(d.slots || {})) n.children[s] = [];
      if (children) {
        if (Array.isArray(children)) n.children[Object.keys(d.slots)[0]] = children;
        else Object.assign(n.children, children);
      }
      return n;
    },
    /** 노드가 속한 엔티티 (가장 가까운 조상의 entity) */
    entityOf(page, id) {
      const path = T.path(page.root, id);
      for (let i = path.length - 1; i >= 0; i--) if (path[i].props.entity) return this.entity(path[i].props.entity);
      return page.entity ? this.entity(page.entity) : null;
    },
    /**
     * 변경 실행. key 가 같고 짧은 시간 안이면 한 번의 실행취소로 합친다(타이핑).
     */
    commit(label, fn, key) {
      const now = Date.now();
      const before = JSON.stringify({ p: st.project, pageId: st.pageId, sel: st.sel });
      const r = fn(st.project);
      if (r === false) return false;
      if (!(key && key === lastKey && now - lastTime < 1500)) {
        st.undo.push({ label, s: before });
        if (st.undo.length > 100) st.undo.shift();
      }
      lastKey = key || null; lastTime = now;
      st.redo = [];
      st.project.updatedAt = new Date().toISOString();
      this.fix();
      UXD.emit("change", label);
      this.autosave();
      return true;
    },
    fix() {
      const p = st.project;
      if (!p.pages.find((x) => x.id === st.pageId)) st.pageId = p.pages[0] && p.pages[0].id;
      const pg = this.page();
      if (st.sel && pg && !T.find(pg.root, st.sel)) st.sel = null;
    },
    _swap(from, to) {
      const e = from.pop();
      if (!e) return null;
      to.push({ label: e.label, s: JSON.stringify({ p: st.project, pageId: st.pageId, sel: st.sel }) });
      const o = JSON.parse(e.s);
      st.project = o.p; st.pageId = o.pageId; st.sel = o.sel;
      lastKey = null;
      this.fix();
      UXD.emit("change", e.label);
      this.autosave();
      return e.label;
    },
    undo() { return this._swap(st.undo, st.redo); },
    redo() { return this._swap(st.redo, st.undo); },

    // --- 영속화 ---
    index() { return UXD.storage.get("uxd.index") || []; },
    saveNow() {
      const p = st.project;
      if (!p) return;
      const ok = UXD.storage.set("uxd.p." + p.id, p);
      const ix = this.index().filter((x) => x.id !== p.id);
      ix.unshift({ id: p.id, name: p.name, updatedAt: p.updatedAt, pages: p.pages.length });
      UXD.storage.set("uxd.index", ix);
      UXD.storage.set("uxd.last", p.id);
      UXD.emit("saved", ok && UXD.storage.ok);
    },
    open(project) {
      st.project = UXD.migrate(project);
      st.pageId = project.pages[0].id;
      st.sel = null; st.tab = {}; st.undo = []; st.redo = []; lastKey = null;
      UXD.emit("open");
      this.saveNow();
    },
    load(id) { return UXD.storage.get("uxd.p." + id); },
    remove(id) {
      UXD.storage.del("uxd.p." + id);
      UXD.storage.set("uxd.index", this.index().filter((x) => x.id !== id));
    }
  };
  UXD.P.autosave = UXD.debounce(() => UXD.P.saveNow(), 400);
  window.addEventListener("pagehide", () => { UXD.P.autosave.cancel(); UXD.P.saveNow(); });

  UXD.uid = () => "p" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);

  /** 외부 JSON 검증·보정. 문제가 있으면 사람이 읽을 수 있는 메시지로 throw */
  UXD.migrate = function (p) {
    if (!p || typeof p !== "object") throw new Error("JSON 객체가 아닙니다.");
    if (!Array.isArray(p.pages) || !p.pages.length) throw new Error("pages 배열이 없거나 비어 있습니다.");
    p.schema = "ui5-designer/1";
    p.id = typeof p.id === "string" && p.id ? p.id : UXD.uid();
    p.name = String(p.name || "이름 없는 앱");
    p.description = String(p.description || "");
    p.settings = Object.assign({ target: "fe-v4", layout: "full", theme: "sap_horizon", prefix: "Z", extra: "" }, p.settings);
    p.entities = Array.isArray(p.entities) ? p.entities : [];
    p.seq = p.seq || 0;
    const ids = new Set();
    let max = 0;
    const seen = (id) => { ids.add(id); const m = /_(\d+)$/.exec(id); if (m) max = Math.max(max, +m[1]); };
    for (const e of p.entities) {
      if (!e.name) throw new Error("이름(name)이 없는 엔티티가 있습니다.");
      e.name = UXD.ident(e.name); e.id = e.id || "e_" + e.name; e.label = e.label || e.name; e.parent = e.parent || "";
      e.fields = (Array.isArray(e.fields) ? e.fields : []).filter((f) => f && f.name);
      for (const f of e.fields) {
        f.name = UXD.ident(f.name); f.label = f.label || f.name;
        if (!UXD.fieldTypes[f.type]) f.type = "string";
        if (f.values && !Array.isArray(f.values)) delete f.values;
      }
      seen(e.id);
    }
    for (const e of p.entities) {
      // name 으로 적은 parent 도 허용 (AI 가 만든 JSON)
      const par = p.entities.find((x) => x.id === e.parent || x.name === e.parent);
      e.parent = par && par !== e ? par.id : "";
    }
    const entId = (v) => { const e = p.entities.find((x) => x.id === v || x.name === v); return e ? e.id : ""; };
    for (const pg of p.pages) { if (!pg.id) pg.id = "page_" + pg.name; seen(pg.id); T.walkRaw(pg.root, (n) => { if (n.id) seen(n.id); }); }
    p.seq = Math.max(p.seq, max);
    const used = new Set();
    for (const pg of p.pages) {
      if (!pg.root || !UXD.types[pg.root.type]) throw new Error("페이지 '" + (pg.name || pg.id) + "' 의 root 유형을 알 수 없습니다: " + (pg.root && pg.root.type));
      pg.name = pg.name || pg.id; pg.floorplan = pg.floorplan || UXD.types[pg.root.type].floorplan; pg.entity = entId(pg.entity);
      T.walkRaw(pg.root, (n) => {
        const d = UXD.types[n.type];
        if (!d) throw new Error("알 수 없는 요소 유형: " + n.type);
        if (!n.id || used.has(n.id)) n.id = n.type + "_" + ++p.seq;
        used.add(n.id);
        n.props = n.props && typeof n.props === "object" ? n.props : {};
        for (const pr of d.props) if (n.props[pr.k] === undefined && pr.def !== undefined) n.props[pr.k] = pr.def;
        if (n.props.entity) n.props.entity = entId(n.props.entity);
        const src = n.children || {};
        n.children = {};
        const slots = Object.keys(d.slots || {});
        slots.forEach((s) => { n.children[s] = Array.isArray(src[s]) ? src[s] : []; });
        if (Array.isArray(src) && slots.length) n.children[slots[0]] = src;
        for (const s of slots) n.children[s] = n.children[s].filter((c) => {
          if (!c || !UXD.types[c.type]) throw new Error("알 수 없는 요소 유형: " + (c && c.type));
          return UXD.accepts(d.slots[s], c.type);
        });
      });
    }
    // 페이지 이름으로 적은 이동 대상도 허용
    const pgId = (v) => { const g = p.pages.find((x) => x.id === v || x.name === v); return g ? g.id : ""; };
    for (const pg of p.pages) T.walk(pg.root, (n) => { for (const k of ["target", "nav"]) if (n.props[k]) n.props[k] = pgId(n.props[k]); });
    return p;
  };
  T.walkRaw = function (n, fn) {
    if (!n || typeof n !== "object") return;
    fn(n);
    const c = n.children;
    if (!c) return;
    (Array.isArray(c) ? [c] : Object.values(c)).forEach((l) => Array.isArray(l) && l.forEach((k) => T.walkRaw(k, fn)));
  };
})();
