/* 프로토타입 런타임: 디자이너 미리보기와 내보낸 앱(ZIP)이 같은 코드를 쓴다.
 * 주의: runtimeFactory 는 toString() 으로 그대로 내보내므로 바깥 변수를 참조하면 안 된다. */
(function () {
  "use strict";
  const UXD = (window.UXD = window.UXD || {});
  UXD.runtimeDeps = ["sap/ui/core/mvc/Controller", "sap/ui/core/mvc/XMLView", "sap/ui/core/Fragment", "sap/ui/model/json/JSONModel", "sap/ui/model/Filter", "sap/ui/model/FilterOperator", "sap/m/NavContainer", "sap/f/FlexibleColumnLayout", "sap/m/MessageToast", "sap/m/MessageBox", "sap/m/SelectDialog", "sap/m/StandardListItem", "sap/m/VBox", "sap/m/FlexItemData", "sap/f/ShellBar", "sap/m/Avatar"];
  UXD.runtimeFactory = function (Controller, XMLView, Fragment, JSONModel, Filter, FilterOperator, NavContainer, FlexibleColumnLayout, MessageToast, MessageBox, SelectDialog, StandardListItem, VBox, FlexItemData, ShellBar, Avatar) {
    "use strict";

    const Page = Controller.extend("uxd.runtime.Page", {
      setup: function (app, page) { this.app = app; this.page = page; return this; },
      ui: function () { return (this.dialog || this.getView()).getModel("ui"); },
      byKey: function (id) { return this.dialog ? Fragment.byId(this.dialogId, id) : this.byId(id); },
      ctx: function () { return (this.dialog || this.getView()).getBindingContext(); },

      onNav: function (id) { this.app.open(id); },
      onBack: function () { this.app.back(); },
      onStandard: function () { MessageToast.show("프로토타입에서는 동작하지 않는 기능입니다. 실제 앱에서 제공됩니다."); },
      onCloseDialog: function () { this.closeDialog(); },

      onRowPress: function (tableId, ev) {
        const t = this.page.lists[tableId];
        let c = null;
        const src = ev && ev.getSource();
        if (src) c = (ev.getParameter && ev.getParameter("row") && ev.getParameter("row").getBindingContext()) || src.getBindingContext();
        if (t && t.nav) this.app.open(t.nav, c && c.getPath());
      },

      onAction: function (id) {
        const a = this.page.actions[id], self = this;
        if (!a) return;
        const run = function () { self.run(a); };
        const ask = a.confirm || (a.action === "del" ? "삭제하시겠습니까?" : a.action === "delRow" ? "" : "");
        if (ask) MessageBox.confirm(ask, { onClose: function (r) { if (r === MessageBox.Action.OK) run(); } });
        else run();
      },
      run: function (a) {
        const app = this.app;
        switch (a.action) {
          case "nav": this.closeDialog(); app.open(a.target, this.targetCtx(a)); break;
          case "dialog": app.openDialog(a.target, this.targetCtx(a)); break;
          case "create": this.closeDialog(); app.create(a.target); break;
          case "back": this.closeDialog(); app.back(); break;
          case "close": this.closeDialog(); if (a.message) MessageToast.show(a.message); break;
          case "edit": this.snapshot(); this.ui().setProperty("/edit", true); break;
          case "save": this.save(a); break;
          case "cancel": this.cancel(); break;
          case "del": this.remove(a); break;
          case "addRow": this.addRow(a); break;
          case "delRow": this.delRow(a); break;
          case "message": MessageBox.show(a.message || a.text || "", { title: a.text || "알림" }); break;
          case "custom": {
            const m = a.message || "'" + a.text + "' 실행됨 (실제 로직은 개발 시 구현)";
            if (this.dialog) { if (!this.validate()) return; this.closeDialog(true); }
            MessageToast.show(m); break;
          }
          default: MessageToast.show("'" + (a.text || "버튼") + "' 버튼의 동작이 아직 정해지지 않았습니다.");
        }
      },
      /** 대상 페이지와 같은 데이터의 선택 행 또는 현재 행 */
      targetCtx: function (a) {
        const p = this.app.page(a.target);
        if (!p || !p.entity) return null;
        const s = this.selected(a);
        if (s.length && s[0].entity === p.entity) return s[0].path;
        const c = this.ctx();
        return c && this.page.entity === p.entity ? c.getPath() : null;
      },
      listIds: function (a) { return a && a.list ? [a.list] : Object.keys(this.page.lists); },
      selected: function (a) {
        const out = [];
        this.listIds(a).forEach(function (id) {
          const l = this.page.lists[id], t = this.byKey(id);
          if (!t || !l.entity) return;
          let cs = [];
          if (t.getSelectedContexts) cs = t.getSelectedContexts();
          else if (t.getSelectedIndices) cs = t.getSelectedIndices().map(function (i) { return t.getContextByIndex(i); });
          cs.filter(Boolean).forEach(function (c) { out.push({ entity: l.entity, path: c.getPath(), table: t }); });
        }, this);
        return out;
      },
      snapshot: function () { const c = this.ctx(); this.snap = c ? JSON.stringify(c.getObject()) : null; },
      validate: function () {
        const root = this.dialog || this.getView();
        let bad = 0;
        root.findElements(true, function (e) { return e.getRequired && e.getRequired() && e.setValueState && e.getDomRef && e.getDomRef(); }).forEach(function (e) {
          const v = e.getSelectedKeys ? e.getSelectedKeys().length : e.getSelectedKey ? e.getSelectedKey() || (e.getValue && e.getValue()) : e.getValue ? e.getValue() : "x";
          const ok = v !== "" && v !== null && v !== undefined && v !== 0;
          e.setValueState(ok ? "None" : "Error");
          if (e.setValueStateText) e.setValueStateText(ok ? "" : "필수 입력 항목입니다.");
          if (!ok) bad++;
        });
        if (bad) MessageBox.error("필수 항목 " + bad + "개를 입력하세요.");
        return !bad;
      },
      save: function (a) {
        if (!this.validate()) return;
        const c = this.ctx();
        if (c) this.app.derive(this.page.entity, c.getObject());
        this.app.model.refresh(true);
        this.snap = null;
        this.created = null;
        this.ui().setProperty("/edit", !this.page.hasEdit);
        const d = !!this.dialog;
        this.closeDialog(true);
        MessageToast.show(a.message || "저장되었습니다.");
        if (!d && !this.page.hasEdit) this.app.back();
      },
      cancel: function () {
        if (this.dialog) { this.closeDialog(); return; }
        const c = this.ctx();
        if (this.created) { const p = this.created; this.created = null; this.app.back(); this.app.removePath(p); }
        else if (this.snap && c) { const o = JSON.parse(this.snap); this.app.model.setProperty(c.getPath(), o); }
        else if (!this.page.hasEdit) this.app.back();
        this.snap = null;
        this.ui().setProperty("/edit", !this.page.hasEdit);
      },
      remove: function (a) {
        if (this.page.instance) {
          const c = this.ctx(), p = c && c.getPath();
          this.closeDialog(true);
          this.app.back();
          if (p) this.app.removePath(p);
        } else {
          const s = this.selected(a);
          if (!s.length) { MessageToast.show("삭제할 행을 먼저 선택하세요."); return; }
          this.app.removePaths(s);
        }
        MessageToast.show(a.message || "삭제되었습니다.");
      },
      addRow: function (a) {
        const id = this.listIds(a)[0], t = id && this.byKey(id), l = this.page.lists[id];
        if (!t || !l.entity) { MessageToast.show("행을 추가할 테이블이 없습니다."); return; }
        const b = t.getBinding("items") || t.getBinding("rows"), m = this.app.model, path = m.resolve(b.getPath(), b.getContext());
        m.setProperty(path, (m.getProperty(path) || []).concat([this.app.blank(l.entity)]));
        MessageToast.show("행이 추가되었습니다.");
      },
      delRow: function (a) {
        const s = this.selected(a);
        if (!s.length) { MessageToast.show("삭제할 행을 먼저 선택하세요."); return; }
        this.app.removePaths(s);
        MessageToast.show(s.length + "개 행이 삭제되었습니다.");
      },
      closeDialog: function (keep) {
        if (!this.dialog) return;
        const d = this.dialog;
        if (this.created && !keep) this.app.removePath(this.created);
        this.created = null;
        this.dialog = null;
        d.attachAfterClose(function () { d.destroy(); });
        d.close();
      },

      // --- 조회 ---
      onFilterGo: function (barId) {
        const bar = this.page.filters[barId], fs = [], self = this;
        let missing = 0;
        const sf = this.byKey(barId + "-search"), q = sf && sf.getValue().trim();
        bar.fields.forEach(function (f) {
          const c = self.byKey(f.id);
          if (!c) return;
          let r = null;
          if (c.isA("sap.m.DateRangeSelection")) {
            const p = function (d) { return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
            if (c.getDateValue()) r = new Filter({ path: f.field, operator: FilterOperator.BT, value1: p(c.getDateValue()), value2: p(c.getSecondDateValue() || c.getDateValue()) + "T99" });
          } else if (c.getSelectedKeys) {
            const k = c.getSelectedKeys();
            if (k.length) r = new Filter(k.map(function (v) { return new Filter(f.field, FilterOperator.EQ, v); }), false);
          } else if (c.isA("sap.m.Select") || c.isA("sap.m.SegmentedButton") || c.isA("sap.m.ComboBox")) {
            const k = c.getSelectedKey();
            if (k) r = f.type === "boolean" ? new Filter(f.field, FilterOperator.EQ, k === "예") : new Filter(f.field, FilterOperator.EQ, k);
          } else if (c.getValue && c.getValue() !== "") {
            const v = c.getValue();
            if (c.isA("sap.m.DatePicker")) r = new Filter(f.field, FilterOperator.StartsWith, v);
            else r = new Filter({ path: f.field, test: function (x) { return String(x === undefined ? "" : x).toLowerCase().indexOf(String(v).toLowerCase()) >= 0; } });
          }
          if (f.required && c.setValueState) c.setValueState(r ? "None" : "Error");
          if (f.required && !r) missing++;
          if (r && f.field) fs.push(r);
        });
        if (missing) { MessageBox.error("필수 조회 조건을 입력하세요."); return; }
        const lists = this.page.lists;
        Object.keys(lists).filter(function (id) { return lists[id].entity === bar.entity; }).forEach(function (id) { self.app.applyFilter(self, id, "bar", fs, q); });
      },
      onFilterClear: function (barId) {
        const self = this, bar = this.page.filters[barId], sf = this.byKey(barId + "-search");
        if (sf) sf.setValue("");
        bar.fields.forEach(function (f) {
          const c = self.byKey(f.id);
          if (!c) return;
          if (c.setSelectedKeys) c.setSelectedKeys([]);
          else if (c.setSelectedKey) c.setSelectedKey("");
          if (c.setValue) c.setValue("");
          if (c.setDateValue) { c.setDateValue(null); if (c.setSecondDateValue) c.setSecondDateValue(null); }
          if (c.setValueState) c.setValueState("None");
        });
        const lists = this.page.lists;
        Object.keys(lists).filter(function (id) { return lists[id].entity === bar.entity; }).forEach(function (id) { self.app.applyFilter(self, id, "bar", [], ""); });
      },
      onTableSearch: function (id, ev) { const sf = this.byKey(id + "-search"); this.app.applyFilter(this, id, "tbl", [], sf ? sf.getValue().trim() : ""); },

      onValueHelp: function (ev) {
        const input = ev.getSource(), app = this.app, b = input.getBinding("value");
        let field = b && b.getPath();
        const id = input.getId();
        const self = this;
        Object.keys(this.page.filters).forEach(function (k) { self.page.filters[k].fields.forEach(function (f) { if (id.endsWith("--" + f.id)) field = f.field; }); });
        const seen = {}, items = [];
        app.cfg.entities.forEach(function (e) {
          const f = e.fields.find(function (q) { return q.name === field; });
          if (!f) return;
          (f.values || []).forEach(function (v) { if (!seen[v.key]) { seen[v.key] = 1; items.push({ k: String(v.key), t: v.text || "" }); } });
          if (!items.length) (app.model.getProperty("/" + e.name) || []).forEach(function (r) { const v = r[field]; if (v !== undefined && v !== "" && !seen[v]) { seen[v] = 1; items.push({ k: String(v), t: "" }); } });
        });
        const dlg = new SelectDialog({ title: "값 선택", noDataText: "값이 없습니다", contentWidth: "28rem",
          items: { path: "/i", template: new StandardListItem({ title: "{k}", description: "{t}" }) },
          search: function (e) { const v = e.getParameter("value"); e.getSource().getBinding("items").filter(v ? [new Filter([new Filter("k", FilterOperator.Contains, v), new Filter("t", FilterOperator.Contains, v)], false)] : []); },
          confirm: function (e) { const s = e.getParameter("selectedItem"); if (s) { input.setValue(s.getTitle()); input.fireChange({ value: s.getTitle() }); } dlg.destroy(); },
          cancel: function () { dlg.destroy(); } });
        dlg.setModel(new JSONModel({ i: items }));
        dlg.open();
      },
      onWizardDone: function (id) {
        if (!this.validate()) return;
        const a = this.page.wizard || {};
        const c = this.ctx();
        if (c) this.app.derive(this.page.entity, c.getObject());
        this.created = null;
        this.app.model.refresh(true);
        this.app.back();
        MessageBox.success(a.message || "완료되었습니다.");
      }
    });

    /** cfg: { title, layout, start, pages[], entities[], data, xml?(page), viewName?(page) } */
    function App(cfg, host) {
      this.cfg = cfg;
      this.model = new JSONModel(cfg.data);
      this.model.setSizeLimit(1000);
      this.views = {};
      this.stack = [];
      this.fcl = cfg.layout === "fcl";
      this.nav = this.fcl ? new FlexibleColumnLayout({ backgroundDesign: "Translucent" }) : new NavContainer();
      this.nav.setLayoutData(new FlexItemData({ growFactor: 1, minHeight: "0", baseSize: "0" }));
      const self = this;
      this.bar = new ShellBar({ title: cfg.title, showNavButton: false, navButtonPressed: function () { self.back(); }, profile: new Avatar({ src: "sap-icon://person-placeholder" }) });
      this.root = new VBox({ height: "100%", renderType: "Bare", items: [this.bar, this.nav] });
      this.root.setModel(this.model);
      this.root.placeAt(host);
      this.ready = this.open(cfg.start);
    }
    App.prototype = {
      page: function (id) { return this.cfg.pages.find(function (p) { return p.id === id; }); },
      entity: function (n) { return this.cfg.entities.find(function (e) { return e.name === n; }); },
      derive: function (name, row) {
        const e = this.entity(name);
        if (!e || !row) return;
        e.fields.forEach(function (f) {
          if (!f.values || !f.values.length) return;
          const v = f.values.find(function (q) { return String(q.key) === String(row[f.name]); });
          row[f.name + "_Text"] = v ? v.text || v.key : row[f.name] || "";
          row[f.name + "_State"] = (v && v.state) || "None";
        });
        const self = this;
        this.cfg.entities.filter(function (c) { return c.parent === name; }).forEach(function (c) { (row["_" + c.name] || []).forEach(function (r) { self.derive(c.name, r); }); });
      },
      blank: function (name) {
        const e = this.entity(name), r = {}, now = new Date();
        const d = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
        e.fields.forEach(function (f) {
          r[f.name] = f.key ? "(신규)" : f.values && f.values.length ? f.values[0].key : f.type === "date" ? d : f.type === "boolean" ? false : ["integer", "decimal", "amount", "quantity", "percent", "rating"].indexOf(f.type) >= 0 ? 0 : /currency/i.test(f.name) ? "KRW" : "";
        });
        this.cfg.entities.filter(function (c) { return c.parent === name; }).forEach(function (c) { r["_" + c.name] = []; });
        this.derive(name, r);
        return r;
      },
      view: async function (id) {
        if (this.views[id]) return this.views[id];
        const p = this.page(id), c = new Page("uxd.runtime.Page").setup(this, p);
        const o = { controller: c };
        if (this.cfg.xml) o.definition = this.cfg.xml(p); else o.viewName = this.cfg.viewName(p);
        const v = await XMLView.create(o);
        v.setModel(new JSONModel({ edit: false }), "ui");
        const self = this;
        Object.keys(p.lists).forEach(function (l) { self.watchCount(c, l); });
        this.views[id] = v;
        return v;
      },
      watchCount: function (c, id) {
        const t = c.byKey(id), h = c.byKey(id + "-title"), l = c.page.lists[id], self = this;
        if (!t || !h || !l.count) return;
        const upd = function () { const b = t.getBinding("items") || t.getBinding("rows"); if (b) h.setText(l.title + " (" + (b.getLength() || 0) + ")"); };
        const hook = function () { const b = t.getBinding("items") || t.getBinding("rows"); if (b && b !== t._uxdB) { t._uxdB = b; b.attachChange(upd); } upd(); };
        t.attachModelContextChange(function () { setTimeout(function () { if (!t.bIsDestroyed) hook(); }, 0); });
        t.addEventDelegate({ onAfterRendering: hook });
      },
      open: async function (id, path, opt) {
        opt = opt || {};
        const p = this.page(id);
        if (!p) { MessageToast.show("연결된 페이지가 없습니다."); return; }
        if (p.floorplan === "dialog") return this.openDialog(id, path);
        if (this.busy) return;
        this.busy = true;
        try {
          const v = await this.view(id), c = v.getController();
          if (p.floorplan === "wizard" && !path && p.entity) return void (await this.show(v, id, this.append(p.entity), { create: true, edit: true }));
          await this.show(v, id, p.entity && p.instance ? path || "/" + p.entity + "/0" : null, opt);
          c.created = opt.create ? path : null;
        } finally { this.busy = false; }
      },
      show: async function (v, id, path, opt) {
        const c = v.getController(), p = this.page(id);
        if (path) v.bindElement(path);
        c.created = opt.create ? path : null; c.snap = null;
        v.getModel("ui").setProperty("/edit", !!opt.edit || !p.hasEdit);
        const at = this.stack.indexOf(id);
        if (at >= 0) this.stack.length = at + 1; else this.stack.push(id);
        this.render(v, at >= 0);
        if (p.floorplan === "wizard") { const w = c.byId(p.root + "-wizard"); if (w && w.getSteps().length) w.discardProgress(w.getSteps()[0]); }
      },
      render: function (v, back) {
        const id = this.stack[this.stack.length - 1];
        if (this.fcl) {
          const col = Math.min(this.stack.length - 1, 2), ag = ["Begin", "Mid", "End"][col];
          if (this.nav["get" + ag + "ColumnPages"]().indexOf(v) < 0) this.nav["add" + ag + "ColumnPage"](v);
          this.nav["to" + ag + "ColumnPage"](v.getId());
          this.nav.setLayout(["OneColumn", "TwoColumnsMidExpanded", "ThreeColumnsEndExpanded"][col]);
        } else {
          if (this.nav.getPages().indexOf(v) < 0) this.nav.addPage(v);
          if (back) this.nav.backToPage(v.getId()); else this.nav.to(v.getId(), "show");
        }
        this.bar.setShowNavButton(this.stack.length > 1);
        this.bar.setSecondTitle(this.page(id).name);
        if (this.onPage) this.onPage(id);
      },
      back: function () {
        if (this.stack.length < 2) return;
        const v0 = this.views[this.stack.pop()], c0 = v0.getController();
        if (c0.created) { const p = c0.created; c0.created = null; this.removePath(p); }
        this.render(this.views[this.stack[this.stack.length - 1]], true);
      },
      append: function (ent) {
        const a = (this.model.getProperty("/" + ent) || []).concat([this.blank(ent)]);
        this.model.setProperty("/" + ent, a);
        return "/" + ent + "/" + (a.length - 1);
      },
      create: function (id) {
        const p = this.page(id);
        if (!p) { MessageToast.show("연결된 페이지가 없습니다."); return; }
        if (!p.entity) return this.open(id);
        if (p.floorplan === "wizard") return this.open(id);
        const path = this.append(p.entity);
        if (p.floorplan === "dialog") return this.openDialog(id, path, true);
        return this.open(id, path, { edit: true, create: true });
      },
      openDialog: async function (id, path, created) {
        const p = this.page(id);
        if (!p) { MessageToast.show("연결된 다이얼로그가 없습니다."); return; }
        if (this.dlgBusy) return;
        this.dlgBusy = true;
        try {
          const c = new Page("uxd.runtime.Page").setup(this, p);
          c.dialogId = "dlg" + (this.seq = (this.seq || 0) + 1);
          const o = { id: c.dialogId, controller: c };
          if (this.cfg.xml) o.definition = this.cfg.xml(p); else o.name = this.cfg.viewName(p);
          const d = await Fragment.load(o);
          c.dialog = d; c.created = created ? path : null;
          d.setModel(this.model); d.setModel(new JSONModel({ edit: true }), "ui");
          const has = p.entity && (this.model.getProperty("/" + p.entity) || []).length;
          if (path || has) d.bindElement(path || "/" + p.entity + "/0");
          d.setEscapeHandler(function (pr) { pr.reject(); c.closeDialog(); });
          const self = this;
          Object.keys(p.lists).forEach(function (l) { self.watchCount(c, l); });
          d.open();
          return d;
        } finally { this.dlgBusy = false; }
      },
      applyFilter: function (ctl, id, src, filters, q) {
        const t = ctl.byKey(id), l = ctl.page.lists[id], b = t && (t.getBinding("items") || t.getBinding("rows"));
        if (!b) return;
        const s = (t._uxdF = t._uxdF || {}), all = filters.slice();
        if (q) all.push(new Filter(l.fields.map(function (f) { return new Filter({ path: f, test: function (x) { return String(x === undefined || x === null ? "" : x).toLowerCase().indexOf(q.toLowerCase()) >= 0; } }); }), false));
        s[src] = all;
        const m = Object.keys(s).reduce(function (a, k) { return a.concat(s[k]); }, []);
        b.filter(m.length ? new Filter(m, true) : []);
      },
      removePath: function (path) {
        const i = path.lastIndexOf("/"), arr = (this.model.getProperty(path.slice(0, i)) || []).slice();
        arr.splice(+path.slice(i + 1), 1);
        this.model.setProperty(path.slice(0, i), arr);
      },
      removePaths: function (sel) {
        sel.map(function (s) { return s.path; }).sort(function (a, b) { return +b.slice(b.lastIndexOf("/") + 1) - +a.slice(a.lastIndexOf("/") + 1); }).forEach(this.removePath, this);
        sel.forEach(function (s) { if (s.table.removeSelections) s.table.removeSelections(true); else if (s.table.clearSelection) s.table.clearSelection(); });
      },
      destroy: function () {
        const v = this.views;
        Object.keys(v).forEach(function (k) { v[k].destroy(); });
        this.root.destroy();
      }
    };
    return { start: function (cfg, host) { return new App(cfg, host); } };
  };

  /** 프로젝트 → 런타임 설정(직렬화 가능) */
  UXD.appConfig = function (project) {
    const T = UXD.tree;
    const ename = (id) => { const e = project.entities.find((q) => q.id === id); return e ? e.name : ""; };
    return {
      title: project.name, layout: project.settings.layout, start: (project.pages.find((p) => p.floorplan !== "dialog") || project.pages[0]).id,
      entities: project.entities.map((e) => ({ name: e.name, parent: ename(e.parent), fields: e.fields.map((f) => ({ name: f.name, type: f.type, key: f.key || undefined, values: f.values })) })),
      pages: project.pages.map((pg) => {
        const g = UXD.gen(project, pg, false), o = { id: pg.id, name: pg.name, root: pg.root.id, floorplan: pg.floorplan, entity: ename(pg.entity), instance: g.instance, hasEdit: g.hasEdit, actions: {}, lists: {}, filters: {} };
        if (pg.floorplan === "wizard") o.wizard = { message: pg.root.props.message };
        T.walk(pg.root, (n, par) => {
          const q = n.props;
          if (q.action) o.actions[n.id] = { text: q.text, action: q.action, target: q.target, confirm: q.confirm, message: q.message, list: par && par.type === "table" ? par.id : undefined };
          if (n.type === "table" || n.type === "list") {
            const e = g.entityOf(n);
            const fs = n.type === "table" ? n.children.columns.flatMap((c) => [c.props.field, c.props.field2]) : [q.titleField, q.descField, q.infoField];
            o.lists[n.id] = { entity: e && fs.some(Boolean) ? e.name : "", nav: q.nav, title: q.title, count: q.count, fields: e ? fs.filter((f) => f && e.fields.some((k) => k.name === f)).flatMap((f) => { const d = e.fields.find((k) => k.name === f); return d.values && d.values.length ? [f, f + "_Text"] : [f]; }) : [] };
          }
          if (n.type === "filterBar") {
            const e = g.entityOf(n);
            o.filters[n.id] = { entity: e ? e.name : "", fields: n.children.fields.map((f) => { const d = g.field(f); return { id: f.id, field: d ? d.name : "", type: d && d.type, required: !!f.props.required }; }) };
          }
        });
        return o;
      })
    };
  };
})();
