/* 요소 유형 레지스트리: 속성/슬롯/FE 매핑/XML 생성. 캔버스와 내보내기가 같은 xml() 을 쓴다. */
(function () {
  "use strict";
  const UXD = window.UXD;

  // ---------- XML 빌더 ----------
  /** 바인딩·표현식 등 이스케이프하지 않을 값 */
  const B = (s) => ({ b: s });
  const x = (n, a, ...c) => ({ n, a: a || {}, c: c.flat(9).filter(Boolean) });
  const attr = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/\n/g, "&#10;").replace(/\t/g, "&#9;").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "");
  const esc = (s) => String(s).replace(/([\\{}])/g, "\\$1");
  UXD.xml = { x, B };
  UXD.xml.str = function (node, ind, parentPrefix) {
    ind = ind || "";
    let name = node.n;
    // 소문자로 시작 = aggregation → 부모 네임스페이스
    const m = /^(\w+):/.exec(name);
    let prefix = m ? m[1] : "";
    const local = m ? name.slice(m[0].length) : name;
    if (!m && /^[a-z]/.test(local) && parentPrefix) { prefix = parentPrefix; name = prefix + ":" + local; }
    let s = ind + "<" + name;
    for (const [k, v] of Object.entries(node.a)) {
      if (v === undefined || v === null || v === "") continue;
      s += ` ${k}="${attr(typeof v === "object" ? v.b : typeof v === "string" ? esc(v) : v)}"`;
    }
    if (!node.c.length) return s + "/>\n";
    return s + ">\n" + node.c.map((c) => UXD.xml.str(c, ind + "  ", prefix)).join("") + ind + "</" + name + ">\n";
  };

  // ---------- 속성 빌더 ----------
  const p = (k, label, kind, def, o) => Object.assign({ k, label, kind, def }, o);
  const text = (k, l, d, o) => p(k, l, "text", d || "", o);
  const bool = (k, l, d, o) => p(k, l, "bool", !!d, o);
  const sel = (k, l, opts, d, o) => p(k, l, "select", d === undefined ? Object.keys(opts)[0] : d, Object.assign({ opts }, o));
  const STATE = UXD.states;
  const CTRL = {
    auto: "자동 (필드 유형에 맞춤)", input: "입력", textarea: "여러 줄 입력", select: "드롭다운", combobox: "콤보박스(검색)", multi: "다중 선택",
    vh: "값 도움말(Value Help)", date: "날짜", daterange: "기간", time: "시간", datetime: "일시", number: "숫자 스테퍼", checkbox: "체크박스", switch: "스위치",
    radio: "라디오 버튼", slider: "슬라이더", rating: "별점", segmented: "세그먼트 버튼", search: "검색", file: "파일 선택", text: "읽기 전용 텍스트"
  };
  UXD.controls = CTRL;
  const ACTIONS = {
    none: "없음 (미정)", nav: "페이지로 이동", create: "생성 (새 데이터로 이동)", edit: "편집 모드 시작", save: "저장", cancel: "취소", del: "삭제",
    dialog: "다이얼로그 열기", close: "다이얼로그 닫기", back: "뒤로 가기", addRow: "행 추가", delRow: "선택 행 삭제", message: "메시지 표시", custom: "업무 로직 실행 (커스텀 액션)"
  };
  UXD.actionKinds = ACTIONS;
  const hasTarget = (n) => ["nav", "create", "dialog"].includes(n.props.action);
  const actionProps = [
    sel("action", "클릭하면", ACTIONS, "none", { group: "동작" }),
    p("target", "대상 페이지", "page", "", { group: "동작", when: hasTarget }),
    text("confirm", "실행 전 확인 문구", "", { group: "동작", ph: "비우면 확인 없이 실행", when: (n) => ["custom", "del", "delRow", "save", "message", "close"].includes(n.props.action) }),
    text("message", "완료/표시 메시지", "", { group: "동작", when: (n) => ["custom", "message", "save", "del", "close"].includes(n.props.action) }),
    text("actionName", "기술 이름 (RAP 액션)", "", { group: "동작", ph: "예: approveOrder", when: (n) => n.props.action === "custom" }),
    p("logic", "처리 로직 설명", "area", "", { group: "동작", ph: "예: 상태를 '승인'으로 바꾸고 요청자에게 알림. 금액이 1천만원을 넘으면 2차 승인자 지정", when: (n) => n.props.action === "custom" })
  ];

  // ---------- 필드 → 컨트롤 ----------
  const P = (f) => `{${f.name}}`;
  const opts = (s) => String(s || "").split(/[,\n]/).map((t) => t.trim()).filter(Boolean);
  const unit = (f, e) => {
    if (!f.unit) return null;
    return e && e.fields.some((k) => k.name === f.unit) ? { path: f.unit } : { value: f.unit };
  };
  const TYPES = {
    date: (f) => `{path:'${f.name}',type:'DateType',formatOptions:{style:'medium',source:{pattern:'yyyy-MM-dd'}}}`,
    time: (f) => `{path:'${f.name}',type:'TimeType',formatOptions:{style:'short',source:{pattern:'HH:mm'}}}`,
    datetime: (f) => `{path:'${f.name}',type:'DateTimeType',formatOptions:{style:'medium',source:{pattern:'yyyy-MM-dd\\'T\\'HH:mm:ss'}}}`
  };
  const numFmt = (f) => `{path:'${f.name}',type:'FloatType',formatOptions:{groupingEnabled:true,maxFractionDigits:${f.type === "integer" ? 0 : f.decimals || 3}}}`;
  function textBinding(f, e) {
    if (f.values && f.values.length) return `{${f.name}_Text}`;
    if (TYPES[f.type]) return TYPES[f.type](f);
    const u = unit(f, e);
    if (f.type === "amount") return u ? `{parts:[{path:'${f.name}'},${u.path ? `{path:'${u.path}'}` : `{value:'${String(u.value).replace(/['\\{}]/g, "")}'}`}],type:'CurrencyType'}` : numFmt(f);
    if (f.type === "percent") return numFmt(f) + " %";
    if (UXD.fieldTypes[f.type].num) return numFmt(f) + (u ? (u.path ? ` {${u.path}}` : " " + esc(u.value)) : "");
    if (f.type === "boolean") return `{= \${${f.name}} ? '예' : '아니요' }`;
    return P(f);
  }
  const isNum = (f) => !!(f && UXD.fieldTypes[f.type] && UXD.fieldTypes[f.type].num && f.type !== "rating");

  /** 표시용 컨트롤 */
  function disp(f, e, as, o) {
    o = o || {};
    as = as && as !== "auto" ? as : f.values && f.values.length && f.values.some((v) => v.state && v.state !== "None") ? "status" : f.type === "rating" ? "rating" : ["email", "phone", "url"].includes(f.type) ? "link" : "text";
    const a = { visible: o.visible, id: o.id };
    const tb = textBinding(f, e);
    switch (as) {
      case "status": return x("ObjectStatus", { ...a, text: B(tb), state: f.values && f.values.length ? B(`{${f.name}_State}`) : "None", inverted: o.inverted });
      case "link": return x("Link", { ...a, text: B(tb), href: f.type === "email" ? B(`mailto:{${f.name}}`) : f.type === "phone" ? B(`tel:{${f.name}}`) : f.type === "url" ? B(P(f)) : undefined, target: f.type === "url" ? "_blank" : undefined, press: o.press });
      case "progress": return x("ProgressIndicator", { ...a, percentValue: B(P(f)), displayValue: B(`{${f.name}}%`), showValue: true, state: B(`{= \${${f.name}} >= 70 ? 'Success' : \${${f.name}} >= 30 ? 'Warning' : 'Error' }`) });
      case "rating": return x("RatingIndicator", { ...a, value: B(P(f)), editable: false, iconSize: "1rem" });
      case "identifier": return x("ObjectIdentifier", { ...a, title: B(tb), text: o.second ? B(textBinding(o.second, e)) : undefined });
      case "number": return x("ObjectNumber", { ...a, number: B(tb) });
      case "checkbox": return x("CheckBox", { ...a, selected: B(P(f)), editable: false });
    }
    return x("Text", { ...a, text: B(tb), wrapping: o.wrapping });
  }
  function autoCtrl(f, forFilter) {
    if (!f) return "input";
    if (forFilter) return f.values && f.values.length ? "multi" : f.vh ? "vh" : f.type === "date" || f.type === "datetime" ? "daterange" : f.type === "boolean" ? "select" : "input";
    if (f.values && f.values.length) return "select";
    if (f.vh) return "vh";
    return { text: "textarea", date: "date", time: "time", datetime: "datetime", boolean: "switch", rating: "rating" }[f.type] || "input";
  }
  /** 입력용 컨트롤. f 가 없으면 바인딩 없는 자유 입력 */
  function edit(f, e, o) {
    o = o || {};
    const c = !o.control || o.control === "auto" ? autoCtrl(f, o.filter) : o.control;
    const a = { id: o.id, visible: o.visible, required: o.required || undefined, editable: o.readonly ? false : undefined, width: o.width };
    const ph = o.placeholder;
    const V = o.filter || !f ? (o.value !== undefined && o.value !== "" ? o.value : undefined) : B(P(f));
    const list = f && f.values && f.values.length ? f.values.map((v) => [v.key, v.text || v.key]) : opts(o.options || (o.filter && f && f.type === "boolean" ? "예,아니요" : f ? "" : "옵션 1,옵션 2,옵션 3")).map((t) => [t, t]);
    const items = (extra) => x("items", {}, extra ? x("core:Item", { key: "", text: extra }) : null, list.map(([k, t]) => x("core:Item", { key: k, text: t })));
    const noReq = (q) => { delete q.required; return q; };
    switch (c) {
      case "textarea": return x("TextArea", { ...a, value: V, rows: 3, width: "100%", placeholder: ph });
      case "select": return x("Select", { ...a, width: a.width || "100%", forceSelection: false, selectedKey: V }, items(o.filter ? "전체" : o.required ? null : "(선택 안 함)"));
      case "combobox": return x("ComboBox", { ...a, width: a.width || "100%", selectedKey: V, placeholder: ph }, items());
      case "multi": return x("MultiComboBox", { ...a, width: a.width || "100%", placeholder: ph, selectedKeys: undefined }, items());
      case "vh": return x("Input", { ...a, value: V, placeholder: ph, showValueHelp: true, valueHelpRequest: ".onValueHelp" });
      case "date": return x("DatePicker", { ...a, value: V, valueFormat: "yyyy-MM-dd", displayFormat: "medium", placeholder: ph || "날짜 선택" });
      case "daterange": return x("DateRangeSelection", { ...a, placeholder: ph || "시작일 - 종료일" });
      case "time": return x("TimePicker", { ...a, value: V, valueFormat: "HH:mm", displayFormat: "HH:mm", placeholder: ph || "시간 선택" });
      case "datetime": return x("DateTimePicker", { ...a, value: V, valueFormat: "yyyy-MM-dd'T'HH:mm:ss", displayFormat: "medium", placeholder: ph || "일시 선택" });
      case "number": return x("StepInput", { ...a, value: V && typeof V === "object" ? V : Number(V) || 0 });
      case "checkbox": return x("CheckBox", noReq({ ...a, text: o.inlineLabel, selected: f && !o.filter ? V : undefined }));
      case "switch": return x("Switch", { id: a.id, visible: a.visible, enabled: a.editable, state: f && !o.filter ? V : undefined, customTextOn: "예", customTextOff: "아니요" });
      case "radio": {
        const idx = f && !o.filter ? B("{= [" + list.map(([k]) => `'${String(k).replace(/['\\]/g, "")}'`).join(",") + `].indexOf(String(\${${f.name}})) }`) : 0;
        return x("RadioButtonGroup", noReq({ ...a, columns: Math.min(list.length, 4) || 1, selectedIndex: idx }), x("buttons", {}, list.map(([, t]) => x("RadioButton", { text: t }))));
      }
      case "slider": return x("Slider", noReq({ id: a.id, visible: a.visible, enabled: a.editable, width: "100%", value: f && !o.filter ? V : 40, showAdvancedTooltip: true }));
      case "rating": return x("RatingIndicator", noReq({ ...a, value: V && typeof V === "object" ? V : 3 }));
      case "segmented": return x("SegmentedButton", { id: a.id, visible: a.visible, enabled: a.editable, selectedKey: f && !o.filter ? V : list[0] && list[0][0] }, x("items", {}, list.map(([k, t]) => x("SegmentedButtonItem", { key: k, text: t }))));
      case "search": return x("SearchField", { id: a.id, visible: a.visible, width: a.width || "100%", placeholder: ph || "검색" });
      case "file": return x("u:FileUploader", { id: a.id, visible: a.visible, width: "100%", placeholder: ph || "파일을 선택하세요", buttonText: "찾아보기" });
      case "text": return f && !o.filter ? disp(f, e, "text", { id: o.id, visible: o.visible }) : x("Text", { id: a.id, visible: a.visible, text: o.value || "-" });
    }
    if (f && !o.filter && isNum(f)) {
      const u = unit(f, e);
      return x("Input", { ...a, value: B(numFmt(f)), textAlign: "End", description: u ? (u.path ? B(`{${u.path}}`) : u.value) : f.type === "percent" ? "%" : undefined, placeholder: ph });
    }
    return x("Input", { ...a, value: V, placeholder: ph, type: f && !o.filter ? { email: "Email", phone: "Tel", url: "Url" }[f.type] : undefined, maxLength: f && !o.filter && f.type === "string" && f.length ? f.length : undefined });
  }

  // ---------- 생성 컨텍스트 ----------
  UXD.gen = function (project, page, design, ui) {
    const g = { project, page, design, ui: ui || {}, parent: new Map() };
    UXD.tree.walk(page.root, (n, par, slot) => { g.parent.set(n, { par, slot }); });
    let edit = false;
    UXD.tree.walk(page.root, (n) => { if (n.props.action === "edit") edit = true; });
    g.hasEdit = edit;
    g.instance = page.floorplan === "objectPage" || page.floorplan === "dialog" || page.floorplan === "wizard";
    g.ent = (id) => project.entities.find((e) => e.id === id);
    g.up = (n, fn) => { let q = n; while (q) { if (fn(q)) return q; const r = g.parent.get(q); q = r && r.par; } return null; };
    g.entityOf = (n) => { const q = g.up(n, (k) => k.props.entity); return g.ent(q ? q.props.entity : page.entity) || null; };
    g.field = (n, k) => { const e = g.entityOf(n), nm = n.props[k || "field"]; return e && nm ? e.fields.find((f) => f.name === nm) || null : null; };
    /** 목록 바인딩 경로 */
    g.listPath = (e) => (e.parent && e.parent === page.entity && g.instance ? "_" + e.name : "/" + e.name);
    g.kids = (n, slot) => (n.children[slot] || []).map((k) => g.xml(k)).filter(Boolean);
    g.xml = (n) => UXD.types[n.type].xml(n, g);
    /** 빈 슬롯 안내(디자인 모드에서만) */
    g.empty = (n, slot, msg) => (design && !(n.children[slot] || []).length ? x("VBox", { class: "uxdEmpty", alignItems: "Center", justifyContent: "Center" }, x("Text", { text: msg, textAlign: "Center" })) : null);
    /** 편집 상태에 따른 표시 (미리보기/내보내기에서만) */
    g.vis = (n) => {
      if (design || !edit) return undefined;
      if (["edit", "del"].includes(n.props.action)) return B("{= !${ui>/edit} }");
      if (["save", "cancel"].includes(n.props.action)) return B("{= !!${ui>/edit} }");
    };
    return g;
  };

  const press = (n) => (n.props.action && n.props.action !== "none" ? `.onAction('${n.id}')` : undefined);
  const labelOf = (n, g) => { const f = g.field(n); return n.props.label || (f ? f.label : n.props.field || "필드"); };

  function button(n, g) {
    return x("Button", { id: n.id, text: n.props.text, icon: n.props.icon ? "sap-icon://" + n.props.icon : undefined, type: n.props.style === "Default" ? undefined : n.props.style, tooltip: n.props.text ? undefined : n.props.icon, visible: g.vis(n), press: press(n) });
  }
  const box = (n, slot, g, msg) => [...g.kids(n, slot), g.empty(n, slot, msg || "여기로 끌어다 놓으세요")];

  // ---------- 차트 (샘플 데이터로 그리는 SVG) ----------
  function chartSvg(n, g) {
    const e = g.entityOf(n), dim = g.field(n, "dimension"), mea = g.field(n, "measure"), kind = n.props.kind;
    const agg = new Map();
    if (e && dim) {
      let rows = UXD.sampleRows(e, 12, 0);
      for (const r of rows) {
        const k = String(r[dim.name + "_Text"] !== undefined ? r[dim.name + "_Text"] : r[dim.name]);
        agg.set(k, (agg.get(k) || 0) + (mea ? Number(r[mea.name]) || 0 : 1));
      }
    } else [["1분기", 42], ["2분기", 65], ["3분기", 51], ["4분기", 78]].forEach(([k, v]) => agg.set(k, v));
    const d = [...agg.entries()].slice(0, 7), W = 560, H = 220, C = ["#0070f2", "#c87b00", "#75980b", "#df1278", "#8b47d7", "#049f9a", "#5b738b"];
    const t = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    const cut = (s, m) => (s.length > m ? s.slice(0, m - 1) + "…" : s);
    const nf = (v) => (v >= 1e8 ? (v / 1e8).toFixed(1) + "억" : v >= 1e4 ? Math.round(v / 1e4).toLocaleString("ko") + "만" : Math.round(v * 10) / 10 + "");
    const max = Math.max(...d.map((q) => q[1]), 1);
    let s = "";
    const txt = (X, Y, v, an, sz) => `<text x="${X}" y="${Y}" text-anchor="${an || "middle"}" font-size="${sz || 11}" fill="currentColor">${t(v)}</text>`;
    if (kind === "donut") {
      const sum = d.reduce((a, q) => a + q[1], 0) || 1; let a0 = -Math.PI / 2;
      d.forEach((q, i) => {
        const a1 = a0 + Math.min((q[1] / sum) * 2 * Math.PI, 2 * Math.PI - 0.0001), R = 90, r = 55, cx = 130, cy = 110, big = a1 - a0 > Math.PI ? 1 : 0;
        const pt = (rr, aa) => `${(cx + rr * Math.cos(aa)).toFixed(1)} ${(cy + rr * Math.sin(aa)).toFixed(1)}`;
        s += `<path d="M${pt(R, a0)}A${R} ${R} 0 ${big} 1 ${pt(R, a1)}L${pt(r, a1)}A${r} ${r} 0 ${big} 0 ${pt(r, a0)}Z" fill="${C[i % 7]}"/>`;
        s += `<rect x="270" y="${22 + i * 27}" width="12" height="12" rx="2" fill="${C[i % 7]}"/>` + txt(290, 33 + i * 27, cut(q[0], 14) + "  " + Math.round((q[1] / sum) * 100) + "%", "start", 13);
        a0 = a1;
      });
    } else if (kind === "bar") {
      const bh = 190 / d.length;
      d.forEach((q, i) => { const w = (q[1] / max) * 370, y = 12 + i * bh; s += txt(112, y + bh / 2 + 3, cut(q[0], 9), "end") + `<rect x="120" y="${(y + bh * 0.15).toFixed(1)}" width="${w.toFixed(1)}" height="${(bh * 0.65).toFixed(1)}" rx="3" fill="${C[0]}"/>` + txt(126 + w, y + bh / 2 + 3, nf(q[1]), "start"); });
    } else {
      const step = 500 / d.length, y = (v) => 185 - (v / max) * 150;
      for (let i = 0; i <= 3; i++) s += `<line x1="40" x2="545" y1="${185 - i * 50}" y2="${185 - i * 50}" stroke="currentColor" stroke-opacity=".15"/>`;
      if (kind === "column") d.forEach((q, i) => { const X = 45 + i * step + step * 0.2; s += `<rect x="${X.toFixed(1)}" y="${y(q[1]).toFixed(1)}" width="${(step * 0.6).toFixed(1)}" height="${(185 - y(q[1])).toFixed(1)}" rx="3" fill="${C[0]}"/>`; });
      else {
        const pts = d.map((q, i) => [(45 + i * step + step / 2).toFixed(1), y(q[1]).toFixed(1)]);
        if (kind === "area") s += `<path d="M${pts[0][0]} 185L${pts.map((q) => q.join(" ")).join("L")}L${pts[pts.length - 1][0]} 185Z" fill="${C[0]}" fill-opacity=".2"/>`;
        s += `<path d="M${pts.map((q) => q.join(" ")).join("L")}" fill="none" stroke="${C[0]}" stroke-width="2.5"/>` + pts.map((q) => `<circle cx="${q[0]}" cy="${q[1]}" r="4" fill="${C[0]}"/>`).join("");
      }
      d.forEach((q, i) => { const X = 45 + i * step + step / 2; s += txt(X, 203, cut(q[0], 7)) + txt(X, y(q[1]) - 8, nf(q[1])); });
    }
    const hgt = { S: 160, M: 240, L: 340 }[n.props.height] || 240;
    return `<div class="uxdChart"><svg viewBox="0 0 ${W} ${H}" width="100%" height="${hgt}" role="img" aria-label="${t(n.props.title || "차트")}">${s}</svg></div>`;
  }

  // ---------- 요소 정의 ----------
  const T = (UXD.types = {});
  /** accept 규칙: 슬롯 accept 태그와 요소 tag 비교 */
  UXD.accepts = (slot, type) => { const t = T[type]; return !!t && slot.accept.some((a) => t.tags.includes(a)); };
  const def = (type, o) => { T[type] = Object.assign({ type, props: [], slots: null, tags: ["block"], icon: "" }, o); };
  const CONTENT = ["block", "control", "action"];
  const title = (d) => text("title", "제목", d, { main: 1 });

  // --- 페이지 루트 ---
  const pageTitle = (n, g) => {
    const f = g.instance && g.field(n, "titleField");
    return f ? B(textBinding(f, g.entityOf(n))) : n.props.title;
  };
  const footer = (n, g, tag) => {
    const k = g.kids(n, "footer");
    if (!k.length && !g.design) return null;
    return x(tag, {}, x("OverflowToolbar", { id: n.id + "-footer", class: "uxdFooter" }, x("ToolbarSpacer"), ...k, g.design && !k.length ? x("Text", { class: "uxdHint", text: "하단 버튼 영역 — 버튼을 끌어다 놓으세요" }) : null));
  };
  const footVis = (n, g) => {
    if (g.design) return true;
    const b = n.children.footer || [];
    if (!b.length) return false;
    return g.hasEdit && b.every((k) => ["save", "cancel"].includes(k.props.action)) ? B("{= !!${ui>/edit} }") : true;
  };
  def("dynamicPage", {
    label: "페이지", icon: "header", tags: ["root"], floorplan: "freestyle", root: 1,
    desc: "sap.f.DynamicPage — List Report/워크리스트/자유 화면",
    props: [title("새 페이지"), text("subtitle", "부제목", "")],
    slots: { actions: { label: "제목 오른쪽 액션", accept: ["action"], dir: "h" }, header: { label: "헤더(필터 영역)", accept: ["block", "control"], dir: "v" }, content: { label: "본문", accept: CONTENT, dir: "v" }, footer: { label: "하단 버튼", accept: ["action"], dir: "h" } },
    fe: (n, g) => ({ level: g.page.floorplan === "freestyle" || g.page.floorplan === "overview" ? "ext" : "std", text: { listReport: "sap.fe List Report 템플릿", worklist: "sap.fe List Report (필터바 숨김, hideFilterBar)", overview: "Overview Page(OVP) 또는 FPM Custom Page" }[g.page.floorplan] || "FPM Custom Page (sap.fe.core.fpm)" }),
    xml: (n, g) => x("f:DynamicPage", { id: n.id, showFooter: footVis(n, g), headerExpanded: true, toggleHeaderOnTitleClick: !g.design },
      x("title", {}, x("f:DynamicPageTitle", {}, x("heading", {}, x("Title", { text: n.props.title, level: "H2" })),
        n.props.subtitle ? x("snappedContent", {}, x("Text", { text: n.props.subtitle })) : null, n.props.subtitle ? x("expandedContent", {}, x("Text", { text: n.props.subtitle })) : null,
        x("actions", {}, g.kids(n, "actions")))),
      n.children.header.length || g.design ? x("header", {}, x("f:DynamicPageHeader", { pinnable: !g.design }, x("content", {}, x("VBox", { class: "uxdHeaderBox" }, box(n, "header", g, "헤더 영역 — 필터바나 요약 정보를 놓으세요"))))) : null,
      x("content", {}, x("VBox", { class: "uxdContent", renderType: "Bare" }, box(n, "content", g, "본문 — 왼쪽 '요소'나 '데이터'에서 끌어다 놓으세요"))),
      footer(n, g, "footer"))
  });
  def("objectPage", {
    label: "오브젝트 페이지", icon: "detail-view", tags: ["root"], floorplan: "objectPage", root: 1, desc: "sap.uxap.ObjectPageLayout — 한 건의 상세 화면",
    props: [title("상세"), p("titleField", "제목에 표시할 필드", "field", ""), p("subField", "부제목 필드", "field", ""), text("subtitle", "부제목 (고정 문구)", ""), bool("tabs", "섹션을 탭으로 표시", false, { hint: "미리보기에서 적용됩니다. 편집 중에는 모든 섹션을 펼쳐서 보여줍니다." }), text("avatar", "아이콘", "", { kind: "icon" })],
    slots: { actions: { label: "제목 오른쪽 액션", accept: ["action"], dir: "h" }, header: { label: "헤더 정보", accept: ["facet", "control"], dir: "h" }, sections: { label: "섹션", accept: ["section"], dir: "v" }, footer: { label: "하단 버튼", accept: ["action"], dir: "h" } },
    fe: () => ({ level: "std", text: "sap.fe Object Page 템플릿 (@UI.headerInfo)" }),
    xml: (n, g) => {
      const e = g.entityOf(n), sf = g.field(n, "subField");
      const av = n.props.avatar ? "sap-icon://" + n.props.avatar : undefined;
      return x("uxap:ObjectPageLayout", { id: n.id, upperCaseAnchorBar: false, showFooter: footVis(n, g), useIconTabBar: !g.design && n.props.tabs, toggleHeaderOnTitleClick: !g.design, enableLazyLoading: false },
        x("headerTitle", {}, x("uxap:ObjectPageDynamicHeaderTitle", {}, x("heading", {}, x("Title", { text: pageTitle(n, g), level: "H2", wrapping: true })),
          sf || n.props.subtitle ? x("expandedContent", {}, x("Text", { text: sf ? B(textBinding(sf, e)) : n.props.subtitle })) : null,
          sf || n.props.subtitle ? x("snappedContent", {}, x("Text", { text: sf ? B(textBinding(sf, e)) : n.props.subtitle })) : null,
          x("actions", {}, g.kids(n, "actions")))),
        n.children.header.length || av || g.design ? x("headerContent", {}, x("FlexBox", { wrap: "Wrap", class: "uxdFacets", renderType: "Bare" }, av ? x("Avatar", { src: av, displaySize: "L", displayShape: "Square", class: "uxdFacet" }) : null, box(n, "header", g, "헤더 정보 — 주요 필드·KPI를 놓으세요"))) : null,
        x("sections", {}, g.kids(n, "sections"), g.design && !n.children.sections.length ? x("uxap:ObjectPageSection", { title: "섹션" }, x("subSections", {}, x("uxap:ObjectPageSubSection", {}, x("blocks", {}, box(n, "sections", g, "섹션을 추가하세요 — 폼·테이블을 놓으면 섹션이 자동으로 만들어집니다"))))) : null),
        footer(n, g, "footer"));
    }
  });
  def("wizardPage", {
    label: "마법사 페이지", icon: "begin", tags: ["root"], floorplan: "wizard", root: 1, desc: "sap.m.Wizard — 단계별 입력",
    props: [title("새로 만들기"), text("finishText", "완료 버튼 문구", "제출"), text("message", "완료 메시지", "제출되었습니다.")],
    slots: { steps: { label: "단계", accept: ["step"], dir: "v" } },
    fe: () => ({ level: "ext", text: "FPM Custom Page + sap.m.Wizard" }),
    xml: (n, g) => x("f:DynamicPage", { id: n.id, showFooter: false, toggleHeaderOnTitleClick: false },
      x("title", {}, x("f:DynamicPageTitle", {}, x("heading", {}, x("Title", { text: n.props.title, level: "H2" })), x("actions", {}, g.design ? null : x("Button", { text: "취소", type: "Transparent", press: ".onBack" })))),
      x("content", {}, n.children.steps.length ? x("Wizard", { id: n.id + "-wizard", finishButtonText: n.props.finishText, complete: g.design ? undefined : `.onWizardDone('${n.id}')`, showNextButton: !g.design }, g.kids(n, "steps")) : x("VBox", {}, box(n, "steps", g, "단계를 추가하세요"))))
  });
  def("dialogPage", {
    label: "다이얼로그", icon: "popup-window", tags: ["root"], floorplan: "dialog", root: 1, desc: "sap.m.Dialog — 팝업",
    props: [title("다이얼로그"), sel("size", "크기", { "28rem": "작게", "40rem": "보통", "64rem": "크게" }, "40rem"), sel("state", "상태", STATE)],
    slots: { content: { label: "본문", accept: CONTENT, dir: "v" }, footer: { label: "버튼", accept: ["action"], dir: "h" } },
    fe: () => ({ level: "ext", text: "액션 파라미터 다이얼로그(파라미터가 단순하면 FE 표준) 또는 커스텀 Fragment" }),
    xml: (n, g) => {
      if (g.design) return x("VBox", { id: n.id, class: "uxdDialog", width: n.props.size, renderType: "Bare" },
        x("Bar", { class: "uxdDialogBar" }, x("contentLeft", {}, x("Title", { text: n.props.title }))),
        x("VBox", { class: "uxdContent uxdDialogBody", renderType: "Bare" }, box(n, "content", g)),
        x("OverflowToolbar", { id: n.id + "-footer", class: "uxdFooter" }, x("ToolbarSpacer"), g.kids(n, "footer"), n.children.footer.length ? null : x("Text", { class: "uxdHint", text: "다이얼로그 버튼을 놓으세요" })));
      return x("Dialog", { id: n.id, title: n.props.title, contentWidth: n.props.size, state: n.props.state === "None" ? undefined : n.props.state, resizable: true, draggable: true },
        x("content", {}, x("VBox", { class: "uxdContent uxdDialogBody", renderType: "Bare" }, g.kids(n, "content"))),
        x("buttons", {}, n.children.footer.length ? g.kids(n, "footer") : x("Button", { text: "닫기", press: ".onCloseDialog" })));
    }
  });

  // --- 필터바 ---
  def("filterBar", {
    label: "필터바", icon: "filter", desc: "List Report 상단 조회 조건", tags: ["block"],
    props: [p("entity", "조회 대상 데이터", "entity", ""), bool("search", "통합 검색창 표시", true), bool("liveUpdate", "입력 즉시 조회 (시작 버튼 없음)", false)],
    slots: { fields: { label: "필터 필드", accept: ["filter"], dir: "wrap" } },
    fe: () => ({ level: "std", text: "@UI.selectionField / sap.fe.macros.FilterBar" }),
    xml: (n, g) => x("FlexBox", { id: n.id, wrap: "Wrap", alignItems: "End", class: "uxdFilterBar", renderType: "Bare" },
      n.props.search ? x("VBox", { class: "uxdFilter" }, x("SearchField", { id: n.id + "-search", placeholder: "검색", search: `.onFilterGo('${n.id}')` })) : null,
      g.kids(n, "fields"), g.empty(n, "fields", "조회 조건으로 쓸 필드를 놓으세요"),
      x("HBox", { class: "uxdFilterBtns" }, n.props.liveUpdate ? null : x("Button", { text: "시작", type: "Emphasized", press: `.onFilterGo('${n.id}')` }), x("Button", { text: "초기화", type: "Transparent", press: `.onFilterClear('${n.id}')` }), x("Button", { text: "필터 조정", type: "Transparent", press: ".onStandard" })))
  });
  def("filterField", {
    label: "필터 필드", icon: "add-filter", tags: ["filter"], bound: 1,
    props: [p("field", "연결된 필드", "field", "", { main: 1 }), text("label", "라벨 (비우면 필드 라벨)", ""), sel("control", "입력 방식", CTRL, "auto", { only: ["auto", "input", "select", "combobox", "multi", "vh", "date", "daterange", "segmented"] }), text("options", "선택지 (쉼표 구분)", "", { when: (n) => ["select", "combobox", "multi", "segmented"].includes(n.props.control) }), bool("required", "필수 조건", false), text("defValue", "기본값", "")],
    fe: (n) => ({ level: "std", text: "@UI.selectionField" + (n.props.required ? " + @Consumption.filter.mandatory" : "") }),
    xml: (n, g) => { const f = g.field(n), live = g.parent.get(n).par.props.liveUpdate; const c = edit(f, null, { filter: 1, id: n.id, control: n.props.control, options: n.props.options, value: n.props.defValue, required: n.props.required });
      if (live && !g.design) { if (["SegmentedButton"].includes(c.n)) c.a.selectionChange = ".onFilterGo('" + g.parent.get(n).par.id + "')"; else if (c.n !== "Switch") c.a[c.n === "MultiComboBox" ? "selectionFinish" : "change"] = ".onFilterGo('" + g.parent.get(n).par.id + "')"; }
      return x("VBox", { id: n.id + "-box", class: "uxdFilter" }, x("Label", { text: labelOf(n, g), required: n.props.required || undefined, showColon: true, labelFor: ["SegmentedButton"].includes(c.n) ? undefined : n.id }), c); },
    dom: (v, n) => [v.byId(n.id + "-box")]
  });

  // --- 테이블 ---
  const navProps = [p("nav", "행을 누르면 이동할 페이지", "page", "", { group: "동작" })];
  def("table", {
    label: "테이블", icon: "table-view", desc: "목록 — 컬럼은 '데이터'에서 끌어오거나 오른쪽에서 체크", tags: ["block"],
    props: [title("목록"), p("entity", "표시할 데이터", "entity", ""),
      sel("kind", "테이블 유형", { responsive: "반응형 (sap.m.Table)", grid: "그리드 (대량 데이터, sap.ui.table)" }),
      sel("select", "행 선택", { None: "선택 없음", Single: "한 건 선택", Multi: "여러 건 선택" }),
      sel("cells", "셀 편집", { display: "조회 전용", toggle: "편집 모드에서 입력", edit: "항상 입력" }),
      bool("count", "건수 표시", true), bool("search", "테이블 검색창", false), bool("settings", "정렬/그룹/컬럼 설정 버튼", true), bool("export", "엑셀 내보내기", true), text("noData", "데이터 없을 때 문구", "데이터가 없습니다."), ...navProps],
    slots: { actions: { label: "툴바 버튼", accept: ["action"], dir: "h" }, columns: { label: "컬럼", accept: ["column"], dir: "h" } },
    fe: (n, g) => (n.props.cells === "edit" ? { level: "ext", text: "@UI.lineItem — FE는 편집 모드에서만 입력 가능. 항상 입력은 draft 편집 모드/확장 필요" } : { level: "std", text: "@UI.lineItem" + (n.props.kind === "grid" ? ", manifest tableSettings.type: GridTable" : "") }),
    xml: tableXml
  });
  function tableXml(n, g) {
    const e = g.entityOf(n), q = n.props, nav = q.nav && !g.design;
    const bar = (tag) => x(tag, {}, x("OverflowToolbar", { id: n.id + "-tb" }, x("Title", { id: n.id + "-title", text: q.title + (g.design && q.count && e && n.children.columns.length ? " (" + (e.rows ? e.rows.length : e.parent ? 3 : 12) + ")" : ""), level: "H3" }), x("ToolbarSpacer"),
      q.search ? x("SearchField", { id: n.id + "-search", width: "14rem", placeholder: "검색", search: `.onTableSearch('${n.id}')` }) : null, g.kids(n, "actions"),
      q.settings ? x("Button", { icon: "sap-icon://action-settings", type: "Transparent", tooltip: "설정", press: ".onStandard" }) : null,
      q.export ? x("Button", { icon: "sap-icon://excel-attachment", type: "Transparent", tooltip: "엑셀로 내보내기", press: ".onStandard" }) : null));
    const cols = n.children.columns;
    if (!cols.length || !e) return g.design ? x("VBox", { id: n.id, class: "uxdTableEmpty", renderType: "Bare" }, bar("items").c, x("VBox", { class: "uxdEmpty", alignItems: "Center", justifyContent: "Center" }, x("Text", { textAlign: "Center", text: e ? "컬럼으로 쓸 필드를 놓으세요" : "표시할 데이터를 선택하거나 필드를 끌어다 놓으세요" }))) : x("Table", { id: n.id, noDataText: q.noData }, bar("headerToolbar"));
    const align = (c) => (c.props.align !== "auto" ? c.props.align : isNum(g.field(c)) && !["progress", "input"].includes(c.props.as) ? "End" : undefined);
    const cell = (c) => {
      const f = g.field(c);
      if (!f) return x("Text", { text: "" });
      const second = c.props.field2 && e.fields.find((k) => k.name === c.props.field2);
      const d = (vis) => disp(f, e, second && c.props.as === "auto" ? "identifier" : c.props.as, { second, visible: vis, press: c.props.as === "link" && nav ? `.onRowPress('${n.id}', $event)` : undefined });
      const ed = (vis) => edit(f, e, { control: c.props.as === "input" ? "auto" : undefined, visible: vis, required: f.required });
      if (c.props.as === "input" || (q.cells === "edit" && !f.readonly)) return ed();
      if (q.cells === "toggle" && !f.readonly && !g.design) return x("VBox", { renderType: "Bare", alignItems: align(c) === "End" ? "End" : undefined }, d(B("{= !${ui>/edit} }")), ed(B("{= !!${ui>/edit} }")));
      return d();
    };
    const path = B(`{path:'${g.listPath(e)}',templateShareable:false}`);
    if (q.kind === "grid") return x("table:Table", { id: n.id, rows: path, selectionMode: { None: "None", Single: "Single", Multi: "MultiToggle" }[q.select], selectionBehavior: "RowSelector", noData: q.noData },
      x("extension", {}, bar("x").c), x("rowMode", {}, x("rowmodes:Fixed", { rowCount: 8 })),
      x("columns", {}, cols.map((c) => x("table:Column", { id: c.id, width: c.props.width || (cols.length > 9 ? "10rem" : undefined), minWidth: 96, hAlign: align(c) }, x("label", {}, x("Label", { text: labelOf(c, g), required: undefined })), x("template", {}, cell(c))))),
      nav ? x("rowActionTemplate", {}, x("table:RowAction", {}, x("items", {}, x("table:RowActionItem", { type: "Navigation", press: `.onRowPress('${n.id}', $event)` })))) : null);
    return x("Table", { id: n.id, items: path, mode: { None: undefined, Single: "SingleSelectLeft", Multi: "MultiSelect" }[q.select], growing: !g.design, growingThreshold: 10, autoPopinMode: true, contextualWidth: "Auto", sticky: g.design ? undefined : "ColumnHeaders", noDataText: q.noData },
      bar("headerToolbar"),
      x("columns", {}, cols.map((c) => x("Column", { id: c.id, width: c.props.width, hAlign: align(c), importance: c.props.importance }, x("Text", { text: labelOf(c, g) })))),
      x("items", {}, x("ColumnListItem", { type: q.nav ? "Navigation" : undefined, press: nav ? `.onRowPress('${n.id}', $event)` : undefined, vAlign: "Middle" }, x("cells", {}, cols.map(cell)))));
  }
  def("column", {
    label: "컬럼", icon: "vertical-bar-chart-2", tags: ["column"], bound: 1,
    props: [p("field", "연결된 필드", "field", "", { main: 1 }), text("label", "컬럼 제목 (비우면 필드 라벨)", ""), p("field2", "아래에 함께 표시할 필드", "field", ""),
      sel("as", "표시 형식", { auto: "자동", text: "텍스트", status: "상태 (색상)", link: "링크", number: "강조 숫자", progress: "진행률 막대", rating: "별점", checkbox: "체크박스", input: "입력칸" }),
      sel("importance", "중요도 (좁은 화면)", { High: "높음 — 항상 표시", Medium: "보통", Low: "낮음 — 먼저 숨김" }, "Medium"), sel("align", "정렬", { auto: "자동", Begin: "왼쪽", Center: "가운데", End: "오른쪽" }), text("width", "너비", "", { ph: "예: 10rem, 20%" })],
    fe: (n) => ({ level: n.props.as === "input" || n.props.as === "checkbox" ? "ext" : "std", text: { status: "@UI.lineItem + criticality", progress: "@UI.lineItem #AS_DATAPOINT (visualization #PROGRESS)", rating: "@UI.lineItem #AS_DATAPOINT (visualization #RATING)", input: "커스텀 컬럼 또는 편집 모드", link: "@UI.lineItem #WITH_URL / #WITH_INTENT_BASED_NAVIGATION" }[n.props.as] || "@UI.lineItem" }),
    dom: (v, n) => { const c = v.byId(n.id); return c ? [c] : []; }
  });

  // --- 폼 ---
  def("form", {
    label: "폼", icon: "form", desc: "라벨+필드 묶음 (조회/입력)", tags: ["block"],
    props: [text("title", "제목", "", { main: 1 }), p("entity", "연결할 데이터", "entity", ""), sel("mode", "입력 상태", { toggle: "조회 → 편집 버튼으로 전환", edit: "항상 입력", display: "조회 전용" }), sel("columns", "가로 배치 (열 수)", { 1: "1열", 2: "2열", 3: "3열", 4: "4열" }, "2"), sel("labels", "라벨 위치", { top: "필드 위", left: "필드 왼쪽" })],
    slots: { groups: { label: "필드 그룹", accept: ["group"], dir: "wrap" } },
    fe: () => ({ level: "std", text: "@UI.fieldGroup + Facet (sap.fe.macros.Form)" }),
    xml: (n, g) => {
      const c = +n.props.columns, e = g.ent(n.props.entity), left = n.props.labels === "left";
      const rel = e && !(g.instance && e.id === g.page.entity);
      return x("form:Form", { id: n.id, editable: n.props.mode === "edit" || (n.props.mode === "toggle" && !g.design ? B("{= !!${ui>/edit} }") : false), binding: rel ? B(`{/${e.name}/0}`) : undefined },
        n.props.title ? x("title", {}, x("core:Title", { text: n.props.title })) : null,
        x("layout", {}, x("form:ColumnLayout", { columnsM: Math.min(c, 2), columnsL: Math.min(c, 3), columnsXL: c, labelCellsLarge: left ? 4 : 12, emptyCellsLarge: 0 })),
        x("formContainers", {}, g.kids(n, "groups"), g.design && !n.children.groups.length ? x("form:FormContainer", {}, x("formElements", {}, x("form:FormElement", {}, x("fields", {}, x("Text", { text: "그룹이나 필드를 놓으세요", class: "uxdHint" }))))) : null));
    }
  });
  def("formGroup", {
    label: "필드 그룹", icon: "group-2", tags: ["group"], desc: "폼 안의 소제목 묶음",
    props: [title("그룹")], slots: { fields: { label: "필드", accept: ["field"], dir: "v" } },
    fe: () => ({ level: "std", text: "@UI.fieldGroup (qualifier)" }),
    xml: (n, g) => x("form:FormContainer", { id: n.id }, n.props.title ? x("title", {}, x("core:Title", { text: n.props.title })) : null,
      x("formElements", {}, g.kids(n, "fields"), g.design && !n.children.fields.length ? x("form:FormElement", {}, x("fields", {}, x("Text", { class: "uxdHint uxdEmptyLine", text: "필드를 끌어다 놓으세요" }))) : null)),
    dom: "kids"
  });
  def("field", {
    label: "필드", icon: "edit", tags: ["field"], bound: 1, desc: "폼에 들어가는 라벨+입력",
    props: [p("field", "연결된 필드", "field", "", { main: 1 }), text("label", "라벨 (비우면 필드 라벨)", ""), sel("control", "입력 방식", CTRL, "auto"), text("options", "선택지 (쉼표 구분)", "", { when: (n) => ["select", "combobox", "multi", "radio", "segmented"].includes(n.props.control), hint: "연결된 필드에 코드값이 있으면 그 값이 우선합니다." }), text("value", "예시 값", "", { when: (n) => !n.props.field }), bool("required", "필수 입력", false), bool("readonly", "읽기 전용", false), text("placeholder", "안내 문구", "")],
    fe: (n) => ({ level: ["slider", "segmented", "file", "radio"].includes(n.props.control) || !n.props.field ? "ext" : "std", text: n.props.field ? "@UI.fieldGroup 데이터 필드" : "데이터 필드 연결이 필요합니다" }),
    xml: (n, g) => {
      const f = g.field(n), e = g.entityOf(n), form = g.up(n, (k) => k.type === "form"), mode = form ? form.props.mode : "edit";
      const ro = n.props.readonly || (f && f.readonly), req = n.props.required || (f && f.required);
      const o = { control: n.props.control, required: req, readonly: ro, value: n.props.value, placeholder: n.props.placeholder, options: n.props.options };
      let fields;
      const D = (vis) => (f ? disp(f, e, "auto", { visible: vis }) : x("Text", { text: n.props.value || "-", visible: vis }));
      if (mode === "display" || (ro && f && mode === "toggle")) fields = [D()];
      else if (mode === "toggle") fields = g.design ? [D()] : [D(B("{= !${ui>/edit} }")), edit(f, e, { ...o, visible: B("{= !!${ui>/edit} }") })];
      else fields = [edit(f, e, o)];
      return x("form:FormElement", { id: n.id }, x("label", {}, x("Label", { text: labelOf(n, g), required: (mode !== "display" && !ro && req) || undefined })), x("fields", {}, fields));
    },
    dom: (v, n) => { const el = v.byId(n.id); if (!el) return []; const l = el.getLabelControl(); return [l, ...el.getFields()].filter(Boolean); }
  });

  // --- 오브젝트 페이지 구성 ---
  def("section", {
    label: "섹션", icon: "menu2", tags: ["section"], desc: "오브젝트 페이지의 큰 구역",
    props: [title("새 섹션")], slots: { content: { label: "섹션 내용", accept: CONTENT, dir: "v" } },
    fe: (n) => { const ok = n.children.content.every((c) => ["form", "table", "chart"].includes(c.type)); return { level: ok ? "std" : "ext", text: ok ? "@UI.facet" : "커스텀 섹션 (manifest content.body.sections)" }; },
    xml: (n, g) => x("uxap:ObjectPageSection", { id: n.id, title: n.props.title, titleUppercase: false }, x("subSections", {}, x("uxap:ObjectPageSubSection", {}, x("blocks", {}, x("VBox", { class: "uxdContent", renderType: "Bare" }, box(n, "content", g, "섹션 내용 — 폼·테이블·차트를 놓으세요"))))))
  });
  def("headerField", {
    label: "헤더 필드", icon: "hint", tags: ["facet"], bound: 1, desc: "헤더에 강조할 값",
    props: [p("field", "연결된 필드", "field", "", { main: 1 }), text("label", "라벨", ""), sel("as", "표시 형식", { auto: "자동", big: "큰 숫자/상태 (KPI)", progress: "진행률 막대", rating: "별점" }), text("value", "예시 값", "", { when: (n) => !n.props.field })],
    fe: () => ({ level: "std", text: "@UI.facet purpose #HEADER, @UI.dataPoint" }),
    xml: (n, g) => { const f = g.field(n), e = g.entityOf(n), big = n.props.as === "big"; const c = f ? disp(f, e, big ? (f.values && f.values.length ? "status" : "number") : n.props.as, { wrapping: false }) : x("Text", { text: n.props.value || "-" }); if (big) c.a.class = "sapMObjectStatusLarge sapMObjectNumberLarge"; if (c.n === "ProgressIndicator") c.a.width = "12rem";
      return x("VBox", { id: n.id, class: "uxdFacet", renderType: "Bare" }, x("Label", { text: labelOf(n, g), showColon: false }), c); }
  });

  // --- 마법사 단계 ---
  def("wizardStep", {
    label: "단계", icon: "step", tags: ["step"], desc: "마법사의 한 단계",
    props: [title("새 단계"), text("icon", "아이콘", "", { kind: "icon" })], slots: { content: { label: "단계 내용", accept: CONTENT, dir: "v" } },
    fe: () => ({ level: "ext", text: "sap.m.WizardStep" }),
    xml: (n, g) => x("WizardStep", { id: n.id, title: n.props.title, icon: n.props.icon ? "sap-icon://" + n.props.icon : undefined }, x("VBox", { class: "uxdContent", renderType: "Bare" }, box(n, "content", g)))
  });

  // --- 레이아웃 ---
  def("vbox", { label: "세로 묶음", icon: "screen-split-two", desc: "위에서 아래로 쌓기", props: [], slots: { content: { label: "내용", accept: CONTENT, dir: "v" } },
    fe: () => ({ level: "free", text: "레이아웃 (커스텀 섹션 안에서 사용)" }), xml: (n, g) => x("VBox", { id: n.id, class: "uxdContent uxdBox", renderType: "Bare" }, box(n, "content", g)) });
  def("hbox", { label: "가로 묶음", icon: "header", desc: "옆으로 나란히", props: [sel("justify", "정렬", { Start: "왼쪽", Center: "가운데", End: "오른쪽", SpaceBetween: "양쪽 끝" }), sel("valign", "세로 맞춤", { Center: "가운데", Start: "위", End: "아래" })], slots: { content: { label: "내용", accept: CONTENT, dir: "h" } },
    fe: () => ({ level: "free", text: "레이아웃 (커스텀 섹션 안에서 사용)" }), xml: (n, g) => x("FlexBox", { id: n.id, wrap: "Wrap", justifyContent: n.props.justify, alignItems: n.props.valign, class: "uxdHBox", renderType: "Bare" }, box(n, "content", g)) });
  def("grid", { label: "그리드 (다단)", icon: "grid", desc: "카드·차트를 열로 배치, 좁으면 자동 줄바꿈", props: [sel("columns", "열 수", { 2: "2열", 3: "3열", 4: "4열" })], slots: { content: { label: "내용", accept: CONTENT, dir: "wrap" } },
    fe: () => ({ level: "free", text: "sap.ui.layout.cssgrid (커스텀 섹션/페이지)" }), xml: (n, g) => x("cssgrid:CSSGrid", { id: n.id, class: "uxdGrid", gridTemplateColumns: `repeat(auto-fill, minmax(min(100%, max(${{ 2: 20, 3: 15, 4: 11 }[n.props.columns]}rem, ${{ 2: 40, 3: 27, 4: 20.5 }[n.props.columns]}%)), 1fr))`, gridGap: "1rem" }, x("items", {}, box(n, "content", g))) });
  def("panel", { label: "패널", icon: "collapse-group", desc: "접고 펼 수 있는 상자", props: [title("패널"), bool("expandable", "접기/펼치기", true), bool("collapsed", "처음에 접힘", false)], slots: { content: { label: "내용", accept: CONTENT, dir: "v" } },
    fe: () => ({ level: "free", text: "sap.m.Panel (커스텀 섹션)" }), xml: (n, g) => x("Panel", { id: n.id, headerText: n.props.title, expandable: n.props.expandable, expanded: g.design || !n.props.collapsed || !n.props.expandable }, x("content", {}, x("VBox", { class: "uxdContent", renderType: "Bare" }, box(n, "content", g)))) });
  def("tabs", { label: "탭", icon: "tab", desc: "탭으로 내용 전환 (탭을 클릭해 선택)", props: [], slots: { tabs: { label: "탭", accept: ["tab"], dir: "h" } },
    fe: () => ({ level: "ext", text: "List Report 다중 뷰(manifest views.paths) 또는 커스텀 IconTabBar" }),
    xml: (n, g) => { const act = g.design && n.children.tabs.find((t) => t.id === g.ui[n.id]); return x("IconTabBar", { id: n.id, selectedKey: act ? act.id : undefined, expandable: false, stretchContentHeight: false }, x("items", {}, g.kids(n, "tabs"))); } });
  def("tab", { label: "탭 항목", icon: "tab", tags: ["tab"], props: [title("탭"), text("icon", "아이콘", "", { kind: "icon" }), text("count", "숫자 표시", "")], slots: { content: { label: "탭 내용", accept: CONTENT, dir: "v" } },
    fe: () => ({ level: "ext", text: "SelectionPresentationVariant 기반 탭" }),
    xml: (n, g) => x("IconTabFilter", { id: n.id, key: n.id, text: n.props.title, icon: n.props.icon ? "sap-icon://" + n.props.icon : undefined, count: n.props.count }, x("content", {}, x("VBox", { class: "uxdContent", renderType: "Bare" }, box(n, "content", g)))) });

  // --- 카드/분석 ---
  def("card", { label: "카드", icon: "card", desc: "대시보드 카드", props: [title("카드 제목"), text("subtitle", "부제목", ""), text("number", "큰 숫자 (선택)", ""), text("unit", "단위", ""), sel("state", "숫자 색상", STATE), p("nav", "누르면 이동할 페이지", "page", "", { group: "동작" })], slots: { content: { label: "카드 내용", accept: CONTENT, dir: "v" } },
    fe: () => ({ level: "ext", text: "Overview Page 카드 또는 sap.f.Card" }),
    xml: (n, g) => x("f:Card", { id: n.id, class: "uxdCard" }, x("header", {}, n.props.number ? x("cards:NumericHeader", { title: n.props.title, subtitle: n.props.subtitle, number: n.props.number, scale: n.props.unit, state: { None: "Neutral", Success: "Good", Warning: "Critical", Error: "Error", Information: "Neutral" }[n.props.state], press: n.props.nav && !g.design ? `.onNav('${n.props.nav}')` : undefined }) : x("cards:Header", { title: n.props.title, subtitle: n.props.subtitle, press: n.props.nav && !g.design ? `.onNav('${n.props.nav}')` : undefined })),
      n.children.content.length || g.design ? x("content", {}, x("VBox", { class: "uxdContent uxdCardBody", renderType: "Bare" }, box(n, "content", g))) : null) });
  def("kpiTile", { label: "KPI 타일", icon: "kpi-corporate-performance", desc: "숫자 하나를 크게", props: [title("지표 이름"), text("subtitle", "설명", ""), text("number", "숫자", "128"), text("unit", "단위", "건"), sel("indicator", "추세", { None: "없음", Up: "상승", Down: "하락" }), sel("color", "색상", { Neutral: "중립", Good: "긍정", Critical: "주의", Error: "부정" }), p("nav", "누르면 이동할 페이지", "page", "", { group: "동작" })],
    fe: () => ({ level: "ext", text: "@UI.kpi (ALP/OVP) 또는 sap.m.GenericTile" }),
    xml: (n, g) => x("GenericTile", { id: n.id, class: "uxdTile", header: n.props.title, subheader: n.props.subtitle, press: n.props.nav && !g.design ? `.onNav('${n.props.nav}')` : undefined }, x("tileContent", {}, x("TileContent", { unit: n.props.unit }, x("content", {}, x("NumericContent", { value: n.props.number, indicator: n.props.indicator, valueColor: n.props.color, withMargin: false }))))) });
  def("chart", { label: "차트", icon: "bar-chart", desc: "막대·선·도넛 차트", props: [title("차트"), sel("kind", "차트 종류", { column: "세로 막대", bar: "가로 막대", line: "선", area: "영역", donut: "도넛" }), p("entity", "표시할 데이터", "entity", ""), p("dimension", "구분 (X축)", "field", ""), p("measure", "값 (Y축, 합계)", "field", "", { num: 1, hint: "비우면 건수로 집계합니다." }), sel("height", "높이", { S: "낮게", M: "보통", L: "높게" }, "M")],
    fe: () => ({ level: "std", text: "@UI.chart (sap.fe.macros.Chart)" }),
    xml: (n, g) => x("VBox", { id: n.id, class: "uxdChartBox", renderType: "Bare" }, n.props.title ? x("Title", { text: n.props.title, level: "H4" }) : null, x("core:HTML", { content: chartSvg(n, g) })) });
  def("list", { label: "리스트", icon: "list", desc: "한 줄 요약 목록", props: [title("목록"), p("entity", "표시할 데이터", "entity", ""), p("titleField", "제목 필드", "field", ""), p("descField", "설명 필드", "field", ""), p("infoField", "오른쪽 정보 필드", "field", ""), text("icon", "아이콘", "", { kind: "icon" }), p("max", "최대 표시 건수", "number", 5), ...navProps],
    fe: () => ({ level: "ext", text: "OVP List 카드 또는 sap.m.List" }),
    xml: (n, g) => { const e = g.entityOf(n), t = g.field(n, "titleField"), d = g.field(n, "descField"), i = g.field(n, "infoField");
      if (!e || !t) return x("List", { id: n.id, headerText: n.props.title, noDataText: "데이터와 제목 필드를 선택하세요" });
      return x("List", { id: n.id, headerText: n.props.title, items: B(`{path:'${g.listPath(e)}',length:${Math.max(1, +n.props.max || 5)},templateShareable:false}`) }, x("StandardListItem", { title: B(textBinding(t, e)), description: d ? B(textBinding(d, e)) : undefined, info: i ? B(textBinding(i, e)) : undefined, infoState: i && i.values && i.values.length ? B(`{${i.name}_State}`) : undefined, icon: n.props.icon ? "sap-icon://" + n.props.icon : undefined, type: n.props.nav ? "Navigation" : undefined, press: n.props.nav && !g.design ? `.onRowPress('${n.id}', $event)` : undefined })); } });
  def("approval", { label: "진행 단계 표시", icon: "process", desc: "결재선·처리 단계", props: [title("진행 현황"), p("steps", "단계 (한 줄에 하나: 이름 | 담당 | 상태)", "area", "요청 | 김민준 | 완료\n팀장 승인 | 이서연 | 진행 중\n구매 확정 | 박도윤 | 대기", { hint: "상태: 완료 / 진행 중 / 대기 / 반려" })],
    fe: () => ({ level: "ext", text: "커스텀 섹션 (sap.suite.ui.commons.ProcessFlow 대안)" }),
    xml: (n) => x("VBox", { id: n.id, renderType: "Bare" }, n.props.title ? x("Title", { text: n.props.title, level: "H4", class: "sapUiSmallMarginBottom" }) : null, x("FlexBox", { wrap: "Wrap", class: "uxdSteps", renderType: "Bare" }, String(n.props.steps || "").split("\n").filter((l) => l.trim()).map((l) => { const [a, b, c] = l.split("|").map((s) => s.trim()); const s = { 완료: ["accept", "Success"], "진행 중": ["pending", "Information"], 반려: ["decline", "Error"] }[c] || ["circle-task", "None"]; return x("VBox", { class: "uxdStep", renderType: "Bare" }, x("ObjectStatus", { icon: "sap-icon://" + s[0], text: c || "대기", state: s[1] }), x("Label", { text: a || "-", design: "Bold" }), x("Text", { text: b || "" })); }))) });
  def("history", { label: "변경 이력", icon: "history", desc: "누가 언제 무엇을 바꿨는지", props: [title("변경 이력"), p("lines", "예시 (한 줄에 하나: 내용 | 사용자 | 시각)", "area", "상태를 '승인'으로 변경 | 이서연 | 2026-12-01 14:20\n금액을 1,200,000 KRW로 변경 | 김민준 | 2026-12-01 09:05\n문서 생성 | 김민준 | 2026-11-30 17:42")],
    fe: () => ({ level: "ext", text: "변경 문서(Change Document) + 커스텀 섹션" }),
    xml: (n) => x("List", { id: n.id, headerText: n.props.title }, String(n.props.lines || "").split("\n").filter((l) => l.trim()).map((l) => { const [a, b, c] = l.split("|").map((s) => s.trim()); return x("StandardListItem", { title: a, description: b, info: c, icon: "sap-icon://history" }); })) });
  def("attachment", { label: "첨부 파일", icon: "attachment", desc: "파일 목록 + 업로드", props: [title("첨부 파일"), text("types", "허용 형식", "pdf, xlsx, png"), bool("upload", "업로드 가능", true)],
    fe: () => ({ level: "ext", text: "@Semantics.largeObject (RAP 스트림) 또는 커스텀 UploadSet" }),
    xml: (n) => x("List", { id: n.id }, x("headerToolbar", {}, x("OverflowToolbar", {}, x("Title", { text: n.props.title + " (2)", level: "H4" }), x("ToolbarSpacer"), n.props.upload ? x("Button", { text: "업로드", icon: "sap-icon://upload", type: "Transparent", press: ".onStandard" }) : null)), x("StandardListItem", { title: "견적서.pdf", description: "1.2 MB · 2026-12-01", icon: "sap-icon://pdf-attachment" }), x("StandardListItem", { title: "내역서.xlsx", description: "84 KB · 2026-12-02", icon: "sap-icon://excel-attachment" })) });
  def("comments", { label: "메모/댓글", icon: "comment", desc: "의견 입력과 대화 목록", props: [title("메모")],
    fe: () => ({ level: "ext", text: "커스텀 섹션 (sap.m.FeedInput) + 하위 엔티티" }),
    xml: (n) => x("VBox", { id: n.id, renderType: "Bare" }, n.props.title ? x("Title", { text: n.props.title, level: "H4", class: "sapUiTinyMarginBottom" }) : null, x("FeedInput", { placeholder: "의견을 입력하세요", post: ".onStandard", icon: "sap-icon://person-placeholder" }), x("List", {}, x("FeedListItem", { sender: "이서연", text: "납기일 확인 부탁드립니다.", timestamp: "2026-12-01 14:20", icon: "sap-icon://person-placeholder", senderActive: false }))) });
  def("custom", { label: "사용자 정의 영역", icon: "puzzle", desc: "목록에 없는 화면은 글로 설명", props: [title("사용자 정의 영역"), p("desc", "무엇이 들어가야 하나요?", "area", "", { ph: "예: 창고 도면 위에 재고 위치를 표시. 위치를 누르면 재고 상세 팝업" }), sel("height", "높이", { 6: "낮게", 12: "보통", 20: "높게" }, "12")],
    fe: () => ({ level: "ext", text: "커스텀 섹션/Building Block — AI가 설명대로 구현" }),
    xml: (n) => x("VBox", { id: n.id, class: "uxdCustom", height: n.props.height + "rem", alignItems: "Center", justifyContent: "Center", renderType: "Bare" }, x("core:Icon", { src: "sap-icon://puzzle", size: "2rem" }), x("Title", { text: n.props.title, level: "H4" }), x("Text", { text: n.props.desc || "오른쪽 속성에서 어떤 화면인지 적어주세요", textAlign: "Center" })) });

  // --- 단순 표시 ---
  def("title", { label: "제목", icon: "heading-1", tags: ["control"], props: [text("text", "문구", "제목", { main: 1 }), sel("level", "크기", { H2: "크게", H4: "보통", H6: "작게" }, "H4")], fe: () => ({ level: "free", text: "sap.m.Title" }), xml: (n) => x("Title", { id: n.id, text: n.props.text, level: n.props.level, titleStyle: n.props.level }) });
  def("text", { label: "텍스트", icon: "text", tags: ["control", "facet"], props: [p("text", "문구", "area", "설명 문구를 입력하세요.", { main: 1 })], fe: () => ({ level: "free", text: "sap.m.Text" }), xml: (n) => x("Text", { id: n.id, text: n.props.text }) });
  def("messageStrip", { label: "안내 메시지", icon: "message-information", tags: ["control"], props: [text("text", "문구", "안내 메시지를 입력하세요.", { main: 1 }), sel("kind", "종류", { Information: "정보", Success: "성공", Warning: "주의", Error: "오류" })], fe: () => ({ level: "free", text: "sap.m.MessageStrip" }), xml: (n) => x("MessageStrip", { id: n.id, text: n.props.text, type: n.props.kind, showIcon: true }) });
  def("status", { label: "상태 표시", icon: "status-positive", tags: ["control", "facet"], props: [text("text", "문구", "승인됨", { main: 1 }), sel("state", "색상", STATE, "Success"), bool("inverted", "배경 채우기", false)], fe: () => ({ level: "free", text: "sap.m.ObjectStatus" }), xml: (n) => x("ObjectStatus", { id: n.id, text: n.props.text, state: n.props.state, inverted: n.props.inverted }) });
  def("link", { label: "링크", icon: "chain-link", tags: ["control", "action"], props: [text("text", "문구", "자세히 보기", { main: 1 }), ...actionProps], fe: () => ({ level: "free", text: "sap.m.Link" }), xml: (n) => x("Link", { id: n.id, text: n.props.text, press: press(n) }) });
  def("progress", { label: "진행률", icon: "electrocardiogram", tags: ["control", "facet"], props: [p("value", "값 (%)", "number", 60, { main: 1 }), sel("state", "색상", STATE, "Success")], fe: () => ({ level: "free", text: "sap.m.ProgressIndicator" }), xml: (n) => { const v = Math.max(0, Math.min(100, +n.props.value || 0)); return x("ProgressIndicator", { id: n.id, percentValue: v, displayValue: v + "%", state: n.props.state, width: "100%" }); } });
  def("image", { label: "이미지 자리", icon: "picture", tags: ["control", "facet"], props: [text("title", "이미지 설명", "이미지", { main: 1 }), sel("size", "크기", { 6: "작게", 12: "보통", 18: "크게" }, "12")], fe: () => ({ level: "free", text: "sap.m.Image / @Semantics.imageUrl" }), xml: (n) => x("VBox", { id: n.id, class: "uxdImage", width: n.props.size * 1.4 + "rem", height: n.props.size + "rem", alignItems: "Center", justifyContent: "Center", renderType: "Bare" }, x("core:Icon", { src: "sap-icon://picture", size: "2rem" }), x("Text", { text: n.props.title })) });

  // --- 입력 (폼 밖) ---
  def("input", { label: "입력 요소", icon: "edit", tags: ["control"], desc: "폼 밖에서 쓰는 라벨+입력", props: [text("label", "라벨", "입력", { main: 1 }), sel("control", "입력 방식", CTRL, "input", { only: Object.keys(CTRL).filter((k) => k !== "auto") }), text("options", "선택지 (쉼표 구분)", "옵션 1, 옵션 2, 옵션 3", { when: (n) => ["select", "combobox", "multi", "radio", "segmented"].includes(n.props.control) }), text("value", "예시 값", ""), text("placeholder", "안내 문구", ""), bool("required", "필수 입력", false)],
    fe: () => ({ level: "free", text: "데이터와 연결되지 않은 입력 — 폼 필드 사용을 권장" }),
    xml: (n) => { const cb = n.props.control === "checkbox"; return x("VBox", { id: n.id, class: "uxdInput", renderType: "Bare" }, n.props.label && !cb ? x("Label", { text: n.props.label, required: n.props.required || undefined, labelFor: n.id + "-c" }) : null, edit(null, null, { id: n.id + "-c", control: n.props.control, options: n.props.options, value: n.props.value, placeholder: n.props.placeholder, required: n.props.required, inlineLabel: n.props.label })); } });

  // --- 버튼 ---
  def("button", { label: "버튼", icon: "media-play", tags: ["action"], desc: "클릭 동작을 지정할 수 있는 버튼", props: [text("text", "문구", "버튼", { main: 1 }), text("icon", "아이콘", "", { kind: "icon" }), sel("style", "모양", { Default: "기본", Emphasized: "강조 (주요 동작)", Transparent: "투명", Accept: "긍정 (초록)", Reject: "부정 (빨강)", Ghost: "테두리" }), ...actionProps],
    fe: (n) => ({ level: ["dialog", "message", "none"].includes(n.props.action) ? "ext" : "std", text: { create: "표준 Create (create 허용)", edit: "표준 Edit (draft)", save: "표준 Save", cancel: "표준 Cancel(Discard)", del: "표준 Delete", addRow: "테이블 표준 Create", delRow: "테이블 표준 Delete", close: "다이얼로그 표준 닫기", back: "표준 뒤로 가기", nav: "행 네비게이션 / @UI.lineItem #WITH_NAVIGATION_PATH", custom: "RAP action + @UI.lineItem/@UI.identification #FOR_ACTION", dialog: "액션 파라미터 다이얼로그 또는 커스텀 액션", none: "동작이 아직 정해지지 않음" }[n.props.action] || "커스텀 액션 (manifest controlConfiguration)" }),
    xml: button });
  def("menuButton", { label: "메뉴 버튼", icon: "slim-arrow-down", tags: ["action"], desc: "여러 동작을 묶은 버튼", props: [text("text", "문구", "더 보기", { main: 1 }), p("items", "메뉴 항목 (한 줄에 하나)", "area", "복사\n인쇄")], fe: () => ({ level: "ext", text: "@UI.lineItem 액션 그룹 / manifest 메뉴 액션" }), xml: (n) => x("MenuButton", { id: n.id, text: n.props.text }, x("menu", {}, x("Menu", {}, x("items", {}, String(n.props.items || "").split("\n").filter((l) => l.trim()).map((l) => x("MenuItem", { text: l.trim(), press: ".onStandard" })))))) });

  UXD.textBinding = textBinding; UXD.isNum = isNum;
  UXD.NS = 'xmlns="sap.m" xmlns:mvc="sap.ui.core.mvc" xmlns:core="sap.ui.core" xmlns:f="sap.f" xmlns:cards="sap.f.cards" xmlns:uxap="sap.uxap" xmlns:form="sap.ui.layout.form" xmlns:cssgrid="sap.ui.layout.cssgrid" xmlns:table="sap.ui.table" xmlns:rowmodes="sap.ui.table.rowmodes" xmlns:u="sap.ui.unified"';
  UXD.REQ = "{DateType:'sap/ui/model/type/Date',TimeType:'sap/ui/model/type/Time',DateTimeType:'sap/ui/model/type/DateTime',FloatType:'sap/ui/model/type/Float',CurrencyType:'sap/ui/model/type/Currency'}";
  /** 페이지 → XMLView(다이얼로그는 Fragment) 문자열 */
  UXD.pageXml = function (project, page, opt) {
    opt = opt || {};
    const g = UXD.gen(project, page, !!opt.design, opt.ui);
    const body = UXD.xml.str(g.xml(page.root), "  ");
    const frag = page.floorplan === "dialog" && !opt.design;
    const ns = UXD.NS.split(" ").filter((s) => { const m = /^xmlns:(\w+)/.exec(s); return !m || m[1] === "core" || (m[1] === "mvc" ? !frag : new RegExp("<" + m[1] + ":").test(body)); }).join(" ");
    return frag ? `<core:FragmentDefinition ${ns} core:require="${UXD.REQ}">\n${body}</core:FragmentDefinition>\n`
      : `<mvc:View${opt.controller ? ` controllerName="${opt.controller}"` : ""} ${ns} height="100%" displayBlock="true" core:require="${UXD.REQ}">\n${body}</mvc:View>\n`;
  };

  // ---------- 팔레트 ----------
  const I = (id, type, props, label, icon) => ({ id, type, props: props || {}, label: label || T[type].label, icon: icon || T[type].icon, desc: T[type].desc || "" });
  const inp = (c, icon) => I("i-" + c, "input", { control: c, label: CTRL[c].replace(/\(.*\)/, "").trim() }, CTRL[c].replace(/\(.*\)/, "").trim(), icon);
  UXD.palette = [
    { label: "Fiori 블록", hint: "FE 표준에 가장 가까운 요소", items: [I("filterBar", "filterBar"), I("table", "table"), I("form", "form"), I("formGroup", "formGroup"), I("section", "section"), I("headerField", "headerField"), I("chart", "chart")] },
    { label: "버튼", items: [I("button", "button"), I("b-pri", "button", { text: "확인", style: "Emphasized" }, "강조 버튼", "accept"), I("menuButton", "menuButton"), I("link", "link")] },
    { label: "업무 요소", items: [I("approval", "approval"), I("history", "history"), I("attachment", "attachment"), I("comments", "comments"), I("list", "list"), I("custom", "custom")] },
    { label: "카드·지표", items: [I("card", "card"), I("kpiTile", "kpiTile")] },
    { label: "레이아웃", items: [I("grid", "grid"), I("hbox", "hbox"), I("vbox", "vbox"), I("panel", "panel"), I("tabs", "tabs"), I("wizardStep", "wizardStep", {}, "마법사 단계")] },
    { label: "표시", items: [I("title", "title"), I("text", "text"), I("messageStrip", "messageStrip"), I("status", "status"), I("progress", "progress"), I("image", "image")] },
    { label: "입력", hint: "폼에 놓으면 폼 필드가 됩니다", items: [inp("input", "edit"), inp("textarea", "document-text"), inp("select", "drop-down-list"), inp("combobox", "search"), inp("multi", "multiselect-all"), inp("vh", "value-help"), inp("date", "appointment-2"), inp("daterange", "date-time"), inp("time", "time-entry-request"), inp("number", "number-sign"), inp("checkbox", "complete"), inp("switch", "switch-views"), inp("radio", "record"), inp("slider", "horizontal-bullet-chart"), inp("rating", "favorite"), inp("segmented", "switch-classes"), inp("search", "search"), inp("file", "upload")] }
  ];
})();
