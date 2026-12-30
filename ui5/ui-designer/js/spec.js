/* AI 전달용 산출물: 마크다운 명세 · CDS 메타데이터 확장 · 점검 · 앱 ZIP */
(function () {
  "use strict";
  const UXD = window.UXD, T = UXD.tree;
  const cell = (s) => String(s === undefined || s === null || s === "" ? "-" : s).replace(/\|/g, "\\|").replace(/\s*\n\s*/g, "<br>");
  const FP = (UXD.floorplans = {
    listReport: { label: "리스트 리포트", icon: "list", type: "dynamicPage", desc: "조회 조건 + 목록 (가장 많이 쓰는 시작 화면)" },
    objectPage: { label: "오브젝트 페이지", icon: "detail-view", type: "objectPage", desc: "한 건의 상세 — 헤더·섹션·편집" },
    worklist: { label: "워크리스트", icon: "activity-items", type: "dynamicPage", desc: "처리할 일 목록 (필터바 없음)" },
    overview: { label: "대시보드", icon: "business-objects-experience", type: "dynamicPage", desc: "카드·차트·지표 모음" },
    wizard: { label: "마법사", icon: "begin", type: "wizardPage", desc: "단계별 등록" },
    dialog: { label: "다이얼로그", icon: "popup-window", type: "dialogPage", desc: "버튼으로 여는 팝업" },
    freestyle: { label: "빈 페이지", icon: "document", type: "dynamicPage", desc: "자유롭게 배치" }
  });
  UXD.targets = { "fe-v4": "Fiori Elements V4 + RAP (표준 우선)", fpm: "Fiori Elements V4 + 확장(FPM)", freestyle: "자유 UI5 앱 (freestyle)" };

  // ---------- 점검 ----------
  UXD.validate = function (project) {
    const out = [];
    const add = (sev, msg, pageId, nodeId, fix) => out.push({ sev, msg, pageId, nodeId, fix });
    const names = {};
    for (const e of project.entities) {
      if (names[e.name.toLowerCase()]) add("error", `데이터 이름 '${e.name}' 이 중복됩니다.`, null, null, "이름을 다르게 바꾸세요.");
      names[e.name.toLowerCase()] = 1;
      if (!e.fields.length) add("warn", `데이터 '${e.label}' 에 필드가 없습니다.`, null, null, "데이터 탭에서 필드를 추가하세요.");
      else if (!e.fields.some((f) => f.key)) add("warn", `데이터 '${e.label}' 에 키 필드가 없습니다.`, null, null, "건을 구분하는 필드를 키로 지정하세요.");
      const fn = {};
      for (const f of e.fields) { if (fn[f.name.toLowerCase()]) add("error", `'${e.label}' 의 필드 이름 '${f.name}' 이 중복됩니다.`); fn[f.name.toLowerCase()] = 1; }
      for (const f of e.fields) if (f.type === "amount" && !f.unit) add("info", `'${e.label}.${f.label}' 금액의 통화가 없습니다.`, null, null, "필드 편집에서 통화 필드 또는 통화 코드를 지정하세요.");
    }
    const reach = new Set([(project.pages.find((p) => p.floorplan !== "dialog") || project.pages[0]).id]);
    for (const pg of project.pages) T.walk(pg.root, (n) => { if (n.props.nav) reach.add(n.props.nav); if (["nav", "create", "dialog"].includes(n.props.action) && n.props.target) reach.add(n.props.target); });
    for (const pg of project.pages) {
      const g = UXD.gen(project, pg, false);
      if (!reach.has(pg.id)) add("warn", `페이지 '${pg.name}' 로 가는 경로가 없습니다.`, pg.id, pg.root.id, "버튼이나 테이블 행의 '이동할 페이지'로 연결하세요.");
      if (pg.floorplan === "objectPage" && !pg.entity) add("warn", `오브젝트 페이지 '${pg.name}' 에 연결된 데이터가 없습니다.`, pg.id, pg.root.id, "페이지 속성에서 데이터를 선택하세요.");
      if (pg.floorplan === "wizard" && (pg.root.children.steps.length < 3 || pg.root.children.steps.length > 8)) add("info", `마법사 '${pg.name}' 는 3~8단계를 권장합니다 (현재 ${pg.root.children.steps.length}단계).`, pg.id, pg.root.id, "단계가 적으면 다이얼로그나 한 화면 폼이 더 편합니다.");
      let edit = false, save = false;
      T.walk(pg.root, (n) => {
        const d = UXD.types[n.type], q = n.props, nm = `${d.label} '${UXD.nodeName(project, pg, n)}'`;
        if (d.bound && q.field && !g.field(n)) add("error", `${nm} 이 가리키는 필드 '${q.field}' 가 데이터에 없습니다.`, pg.id, n.id, "연결된 필드를 다시 선택하세요.");
        if (d.bound && !q.field) add(n.type === "field" ? "info" : "warn", `${nm} 에 연결된 데이터 필드가 없습니다.`, pg.id, n.id, "AI가 필드를 추측해야 합니다. 필드를 연결하면 더 정확해집니다.");
        if (n.type === "table" && !n.children.columns.length) add("warn", `${nm} 에 컬럼이 없습니다.`, pg.id, n.id, "오른쪽 '컬럼' 목록에서 체크하거나 필드를 끌어다 놓으세요.");
        if (["table", "list", "chart"].includes(n.type) && !g.entityOf(n)) add("warn", `${nm} 에 표시할 데이터가 없습니다.`, pg.id, n.id, "오른쪽 속성에서 데이터를 선택하세요.");
        if (n.type === "filterBar" && !Object.values(UXD.appConfig(project).pages.find((x) => x.id === pg.id).lists).some((l) => { const e = g.entityOf(n); return e && l.entity === e.name; })) add("info", `${nm} 와 같은 데이터를 보여주는 목록이 이 페이지에 없습니다.`, pg.id, n.id);
        if (["nav", "create", "dialog"].includes(q.action)) {
          const t = project.pages.find((x) => x.id === q.target);
          if (!t) add("error", `${nm} 의 대상 페이지가 없습니다.`, pg.id, n.id, "'동작 > 대상 페이지'를 선택하세요.");
          else if (q.action === "dialog" && t.floorplan !== "dialog") add("warn", `${nm} 이 여는 '${t.name}' 은 다이얼로그 페이지가 아닙니다.`, pg.id, n.id);
        }
        if (n.type === "button" && q.action === "none") add("info", `${nm} 의 동작이 정해지지 않았습니다.`, pg.id, n.id, "'클릭하면'에서 동작을 고르거나 메모로 설명하세요.");
        if (q.action === "custom" && !q.logic && !n.note) add("warn", `${nm} 의 처리 로직 설명이 없습니다.`, pg.id, n.id, "무엇을 해야 하는지 적어야 AI가 구현할 수 있습니다.");
        if (n.type === "custom" && !q.desc) add("warn", `${nm} 의 설명이 비어 있습니다.`, pg.id, n.id, "어떤 화면인지 글로 적어주세요.");
        if (q.action === "edit") edit = true; if (q.action === "save") save = true;
        for (const s of Object.keys(d.slots || {})) if (["section", "wizardStep", "tab", "panel", "formGroup"].includes(n.type) && !n.children[s].length) add("info", `${nm} 이(가) 비어 있습니다.`, pg.id, n.id);
      });
      if (edit && !save) add("warn", `'${pg.name}' 에 편집 버튼은 있는데 저장 버튼이 없습니다.`, pg.id, pg.root.id, "하단에 저장·취소 버튼을 추가하세요.");
    }
    const o = { error: 0, warn: 1, info: 2 };
    return out.sort((a, b) => o[a.sev] - o[b.sev]);
  };

  /** 화면에 보이는 짧은 이름 */
  UXD.nodeName = function (project, page, n) {
    const q = n.props;
    if (q.label) return q.label;
    if (q.field) {
      const path = T.path(page.root, n.id);
      let eid = page.entity;
      for (const k of path) if (k.props.entity) eid = k.props.entity;
      const e = project.entities.find((x) => x.id === eid), f = e && e.fields.find((x) => x.name === q.field);
      return f ? f.label : q.field;
    }
    const s = q.title || q.text || "";
    return s ? (s.length > 24 ? s.slice(0, 23) + "…" : s) : UXD.types[n.type].label;
  };

  // ---------- FE 적합도 ----------
  UXD.feFit = function (project) {
    let std = 0, ext = 0; const items = [];
    for (const pg of project.pages) { const g = UXD.gen(project, pg, false); T.walk(pg.root, (n) => { const f = UXD.types[n.type].fe(n, g); if (f.level === "std") std++; else if (f.level === "ext") { ext++; items.push({ page: pg, node: n, text: f.text }); } }); }
    return { std, ext, items, pct: std + ext ? Math.round((std / (std + ext)) * 100) : 100 };
  };

  // ---------- CDS 메타데이터 확장 ----------
  const q1 = (s) => String(s || "").replace(/'/g, "''").replace(/[\r\n]+/g, " ").slice(0, 60);
  UXD.cdsName = (project, e, pre) => {
    const pf = (project.settings.prefix || "Z").toUpperCase(), i = pf.indexOf("_");
    // Z → ZC_X, ZCIH → ZC_CIH_X (레포 규칙: ZR_/ZC_ 가 접두)
    const rest = pf.replace(/^Z_?/, "").replace(/_$/, "");
    return ("Z" + pre + "_" + (rest ? rest + "_" : "") + e.name).slice(0, 30);
  };
  UXD.cdsMde = function (project, e) {
    const L = {}, S = {}, F = {}, H = {}, head = { title: "", desc: "" }, facets = [], fieldActs = [], idActs = [], warn = [];
    let pos = 0, fpos = 0;
    const crit = (f) => (f.values && f.values.some((v) => v.state && v.state !== "None") ? `, criticality: '${f.name}Criticality'` : "");
    const importance = { High: ", importance: #HIGH", Low: ", importance: #LOW" };
    const objPages = project.pages.filter((p) => p.floorplan === "objectPage" && p.entity === e.id);
    let tableDone = false, filterDone = false;
    for (const pg of project.pages) {
      const g = UXD.gen(project, pg, false);
      const op = pg.floorplan === "objectPage" && pg.entity === e.id && objPages[0] === pg;
      T.walk(pg.root, (n, par) => {
        const own = g.entityOf(n) === e;
        if (n.type === "table" && own && !tableDone && n.children.columns.length && pg.floorplan !== "dialog") {
          tableDone = true;
          n.children.columns.forEach((c) => {
            const f = g.field(c); if (!f || L[f.name]) return; pos += 10;
            const dp = c.props.as === "progress" || c.props.as === "rating";
            if (dp) H[f.name] = `dataPoint: { qualifier: '${f.name}', title: '${q1(f.label)}', visualization: #${c.props.as === "rating" ? "RATING" : "PROGRESS"}, targetValue: ${c.props.as === "rating" ? 5 : 100} }`;
            L[f.name] = `{ position: ${pos}${dp ? `, type: #AS_DATAPOINT, valueQualifier: '${f.name}'` : ""}${importance[c.props.importance] || ""}${c.props.label ? `, label: '${q1(c.props.label)}'` : ""}${dp ? "" : crit(f)} }`;
          });
          n.children.actions.forEach((b) => { if (b.props.action === "custom") fieldActs.push(`{ type: #FOR_ACTION, dataAction: '${UXD.actionName(b)}', label: '${q1(b.props.text)}' }`); });
        }
        if (n.type === "filterBar" && own && !filterDone) { filterDone = true; n.children.fields.forEach((c, i) => { const f = g.field(c); if (f) S[f.name] = (i + 1) * 10; }); }
        if (op && n.type === "objectPage") {
          head.title = n.props.titleField; head.desc = n.props.subField;
          // 제목·하단 버튼 모두 표준에서는 identification 액션이다 (같은 액션은 한 번만)
          [...(n.children.actions || []), ...(n.children.footer || [])].forEach((b) => { if (b.props.action !== "custom") return; const t = `{ type: #FOR_ACTION, dataAction: '${UXD.actionName(b)}', label: '${q1(b.props.text)}' }`; if (!idActs.some((x) => x.includes(`'${UXD.actionName(b)}'`))) idActs.push(t); });
        }
        if (op && n.type === "headerField") {
          const f = g.field(n);
          if (f) { facets.push(`{ id: 'Hdr${f.name}', purpose: #HEADER, type: #DATAPOINT_REFERENCE, targetQualifier: '${f.name}', position: ${facets.length * 10 + 10} }`); if (!H[f.name]) H[f.name] = `dataPoint: { qualifier: '${f.name}', title: '${q1(n.props.label || f.label)}'${n.props.as === "progress" ? ", visualization: #PROGRESS, targetValue: 100" : n.props.as === "rating" ? ", visualization: #RATING, targetValue: 5" : crit(f)} }`; }
        }
        if (op && n.type === "section") {
          const forms = n.children.content.filter((c) => c.type === "form" && g.entityOf(c) === e), tabs = n.children.content.filter((c) => c.type === "table");
          const groups = forms.flatMap((f) => f.children.groups);
          const sid = "Sec" + n.id.replace(/\D/g, "");
          const ps = () => facets.length * 10 + 10;
          if (groups.length) facets.push(`{ id: '${sid}', purpose: #STANDARD, type: #COLLECTION, label: '${q1(n.props.title)}', position: ${ps()} }`);
          groups.forEach((gr) => {
            const qn = "FG" + gr.id.replace(/\D/g, "");
            facets.push(`{ id: '${qn}', parentId: '${sid}', purpose: #STANDARD, type: #FIELDGROUP_REFERENCE, targetQualifier: '${qn}', label: '${q1(gr.props.title || n.props.title)}', position: ${ps()} }`);
            gr.children.fields.forEach((c, i) => { const f = g.field(c); if (f) (F[f.name] = F[f.name] || []).push(`{ qualifier: '${qn}', position: ${(i + 1) * 10}${c.props.label ? `, label: '${q1(c.props.label)}'` : ""}${crit(f)} }`); });
          });
          tabs.forEach((t) => { const te = g.entityOf(t); if (te && te.parent === e.id) facets.push(`{ id: 'Tab${t.id.replace(/\D/g, "")}', purpose: #STANDARD, type: #LINEITEM_REFERENCE, label: '${q1(n.props.title)}', position: ${ps()}, targetElement: '_${te.name}' }`); else warn.push(`섹션 '${n.props.title}' 의 테이블은 하위 데이터가 아니어서 facet 으로 만들지 못했습니다. association 을 정하세요.`); });
          if (!groups.length && !tabs.length) warn.push(`섹션 '${n.props.title}' 은 커스텀 섹션이 필요합니다.`);
        }
      });
    }
    const key = e.fields.find((f) => f.key) || e.fields[0];
    const nameTitle = head.title || (key && key.name) || "";
    const used = Object.keys(L).length + Object.keys(S).length + facets.length;
    let s = "";
    if (warn.length) s += warn.map((w) => "// 확인 필요: " + w).join("\n") + "\n";
    s += `@Metadata.layer: #CORE\n@UI.headerInfo: { typeName: '${q1(e.label)}', typeNamePlural: '${q1(e.label)}',\n                  title: { type: #STANDARD, value: '${nameTitle}' }${head.desc ? `,\n                  description: { type: #STANDARD, value: '${head.desc}' }` : ""} }\n`;
    s += `annotate entity ${UXD.cdsName(project, e, "C")} with\n{\n`;
    let first = true;
    for (const f of e.fields) {
      const a = [], li = [L[f.name], ...(first ? fieldActs : [])].filter(Boolean);
      if (first && facets.length) s += `  @UI.facet: [\n    ${facets.join(",\n    ")} ]\n`;
      if (li.length) a.push(`lineItem: [ ${li.join(",\n                    ")} ]`);
      if (S[f.name]) a.push(`selectionField: [ { position: ${S[f.name]} } ]`);
      if (F[f.name]) a.push(`fieldGroup: [ ${F[f.name].join(", ")} ]`);
      if (first && idActs.length) a.push(`identification: [ ${idActs.join(",\n                          ")} ]`);
      if (H[f.name]) a.push(H[f.name]);
      if (a.length) s += `  @UI: { ${a.join(",\n         ")} }\n`;
      s += `  @EndUserText.label: '${q1(f.label)}'\n  ${f.name};\n\n`;
      first = false;
    }
    s = s.replace(/\n\n$/, "\n") + "}\n";
    return used || e.fields.length ? s : "";
  };
  UXD.actionName = (n) => UXD.ident(n.props.actionName) || "action" + n.id.replace(/\D/g, "");

  // ---------- 마크다운 ----------
  UXD.spec = function (project) {
    const S = project.settings, o = [], w = (...l) => o.push(...l);
    const pname = (id) => { const p = project.pages.find((q) => q.id === id); return p ? `${p.name} (\`${p.id}\`)` : "(미지정)"; };
    const fit = UXD.feFit(project), issues = UXD.validate(project);
    w(`# ${project.name} — UI 설계 명세`, "", "> UI5 화면 설계기에서 만든 설계입니다. 이 문서와 `design.json` 만으로 앱을 구현할 수 있도록 작성되었습니다.", "");
    if (project.description) w("## 1. 업무 목적", "", project.description, ""); else w("## 1. 업무 목적", "", "(작성되지 않음 — 화면 구성으로 추정하고, 추정한 내용을 결과에 적어주세요)", "");
    w("## 2. AI 구현 지침", "",
      `- **구현 방식**: ${UXD.targets[S.target]}`,
      `- **화면 배치**: ${S.layout === "fcl" ? "Flexible Column Layout (목록 옆에 상세를 나란히 표시)" : "전체 화면 전환"}`,
      `- **개체 접두어**: \`${S.prefix}\` (예: ${project.entities.slice(0, 1).map((e) => "`" + UXD.cdsName(project, e, "R") + "`, `" + UXD.cdsName(project, e, "C") + "`").join("") || "-"})`);
    if (S.target !== "freestyle") w("- 각 요소의 **FE 구현** 칸을 우선 따르고, `표준` 은 CDS 어노테이션(@UI)으로 해결하세요. `확장` 만 커스텀 섹션/컬럼/액션으로 구현합니다.",
      "- 데이터 모델은 RAP(managed, draft) 기준으로 `ZR_`(루트/하위 뷰) → `ZC_`(프로젝션) → 메타데이터 확장 → 서비스 정의/바인딩(OData V4 UI) 순서로 만드세요.",
      "- 색상(criticality)은 `<필드>Criticality` 계산 필드를 CDS 에 추가해 연결하세요 (중립 0, 부정 1, 주의 2, 긍정 3, 정보 5).");
    else w("- `prototype/webapp/view/*.view.xml` 의 컨트롤 구조를 시작점으로 쓰고, JSON 목업 모델을 OData V4 모델로 바꾸세요.");
    w("- 요소의 `ID` 는 `design.json` 과 같습니다. 구현 결과를 보고할 때 이 ID 로 대응 관계를 적어주세요.",
      "- **메모** 는 컨설턴트의 요구사항입니다. 화면 속성과 충돌하면 메모를 우선하세요.",
      "- 명세에 없는 내용을 임의로 정했다면 목록으로 남기세요. 샘플 데이터는 예시일 뿐입니다.");
    if (S.extra) w("", "**추가 지시**", "", S.extra);
    w("", "## 3. 데이터 모델", "");
    if (!project.entities.length) w("(정의된 데이터가 없습니다)", "");
    for (const e of project.entities) {
      const par = project.entities.find((q) => q.id === e.parent);
      w(`### ${e.label} — \`${e.name}\``, "", par ? `- 상위 데이터: ${par.label} (\`${par.name}\`) 의 하위 항목, composition \`_${e.name}\` [0..*]` : "- 최상위(root) 엔티티");
      if (e.note) w(`- 메모: ${cell(e.note)}`);
      w("", "| 필드 | 라벨 | 유형 | 제안 ABAP 타입 | 속성 | 코드값 / 값 도움말 / 단위 | 메모 |", "|---|---|---|---|---|---|---|");
      for (const f of e.fields) w(`| \`${f.name}\` | ${cell(f.label)} | ${UXD.fieldTypes[f.type].label} | \`${UXD.fieldTypes[f.type].abap(f)}\` | ${[f.key && "키", f.required && "필수", f.readonly && "읽기전용"].filter(Boolean).join(", ") || "-"} | ${cell([(f.values || []).map((v) => `${v.key}=${v.text || v.key}${v.state && v.state !== "None" ? "(" + v.state + ")" : ""}`).join(", "), f.vh && "VH: " + f.vh, f.unit && "단위/통화: " + f.unit].filter(Boolean).join("; "))} | ${cell(f.note)} |`);
      w("");
    }
    w("## 4. 화면 흐름", "", "```mermaid", "flowchart LR");
    project.pages.forEach((p) => w(`  ${p.id}["${p.name.replace(/["\[\]]/g, "'")}<br/>${FP[p.floorplan] ? FP[p.floorplan].label : ""}"]`));
    const edges = new Set();
    for (const p of project.pages) T.walk(p.root, (n) => {
      const nm = UXD.nodeName(project, p, n).replace(/["|\[\]]/g, "'");
      if (n.props.nav) edges.add(`  ${p.id} -->|"${n.type === "table" || n.type === "list" ? nm + " 행 선택" : nm}"| ${n.props.nav}`);
      if (["nav", "create", "dialog"].includes(n.props.action) && n.props.target) edges.add(`  ${p.id} ${n.props.action === "dialog" ? "-.->" : "-->"}|"${nm}"| ${n.props.target}`);
    });
    w(...edges, "```", "");
    w("## 5. 화면 상세", "");
    project.pages.forEach((p, i) => {
      const g = UXD.gen(project, p, false), e = project.entities.find((q) => q.id === p.entity);
      w(`### 5.${i + 1} ${p.name} (\`${p.id}\`)`, "", `- 유형: ${FP[p.floorplan] ? FP[p.floorplan].label : p.floorplan}${i === 0 ? " · **시작 화면**" : ""}`, `- 주 데이터: ${e ? `${e.label} (\`${e.name}\`)` : "-"}`);
      if (p.note) w(`- 메모: ${cell(p.note)}`);
      w("", "**구성** (들여쓰기 = 포함 관계)", "");
      T.walk(p.root, (n, par, slot, dep) => {
        const d = UXD.types[n.type], fe = d.fe(n, g), attrs = [];
        for (const pr of d.props) {
          const v = n.props[pr.k];
          if (v === undefined || v === "" || (pr.when && !pr.when(n)) || pr.k === "logic") continue;
          if (pr.main && !["field"].includes(pr.k)) continue;
          if (pr.kind === "bool") { if (v !== pr.def || v) attrs.push(v ? pr.label : `${pr.label}: 아니요`); continue; }
          if (pr.kind === "select" && String(v) === String(pr.def)) continue;
          attrs.push(`${pr.label.replace(/\s*\(비우면.*\)/, "")}: ${pr.kind === "page" ? pname(v) : pr.kind === "entity" ? (g.ent(v) || {}).name || v : pr.kind === "field" ? "`" + v + "`" : pr.kind === "select" ? pr.opts[v] : String(v).replace(/\n/g, " / ")}`);
        }
        const slotLabel = par ? UXD.types[par.type].slots[slot].label : "";
        const showSlot = par && Object.keys(UXD.types[par.type].slots).length > 1;
        w(`${"  ".repeat(dep)}- ${showSlot ? "[" + slotLabel + "] " : ""}**${d.label}** ${UXD.nodeName(project, p, n)} \`${n.id}\`${attrs.length ? " — " + attrs.join("; ") : ""} _(${{ std: "표준", ext: "확장", free: "자유" }[fe.level]}: ${fe.text})_`);
        if (n.props.logic) w(`${"  ".repeat(dep + 1)}- 처리 로직: ${n.props.logic.replace(/\n+/g, " / ")}`);
        if (n.note) w(`${"  ".repeat(dep + 1)}- 📝 메모: ${n.note.replace(/\n+/g, " / ")}`);
      });
      w("");
    });
    const acts = [];
    for (const p of project.pages) T.walk(p.root, (n) => { if (n.props.action === "custom") acts.push([p, n]); });
    w("## 6. 업무 액션", "");
    if (acts.length) { w("| 액션 | 버튼 | 화면 | 확인 문구 | 완료 메시지 | 처리 로직 |", "|---|---|---|---|---|---|"); acts.forEach(([p, n]) => w(`| \`${UXD.actionName(n)}\` | ${cell(n.props.text)} | ${cell(p.name)} | ${cell(n.props.confirm)} | ${cell(n.props.message)} | ${cell([n.props.logic, n.note].filter(Boolean).join("\n"))} |`)); } else w("(없음)");
    w("", "## 7. Fiori Elements 적합도", "", `표준 요소 ${fit.std}개 / 확장 필요 ${fit.ext}개 (표준 비율 ${fit.pct}%)`, "");
    if (fit.items.length) { w("| 확장 필요 요소 | 화면 | 방법 |", "|---|---|---|"); fit.items.forEach((q) => w(`| ${UXD.types[q.node.type].label} ${cell(UXD.nodeName(project, q.page, q.node))} \`${q.node.id}\` | ${cell(q.page.name)} | ${cell(q.text)} |`)); w(""); }
    w("## 8. 미결 사항", "");
    if (issues.length) issues.forEach((q) => w(`- [${{ error: "오류", warn: "확인", info: "참고" }[q.sev]}] ${q.msg}${q.nodeId ? ` \`${q.nodeId}\`` : ""}`)); else w("(없음)");
    if (S.target !== "freestyle" && project.entities.length) {
      w("", "## 9. CDS 메타데이터 확장 초안", "", "설계에서 자동 생성한 초안입니다. 뷰 이름과 `...Criticality` 필드는 실제 모델에 맞추세요.", "");
      project.entities.forEach((e) => w("```abap", UXD.cdsMde(project, e).trimEnd(), "```", ""));
    }
    return o.join("\n").trimEnd() + "\n";
  };

  // ---------- ZIP (무압축) ----------
  const CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  UXD.zip = function (files) {
    const enc = new TextEncoder(), parts = [], cd = []; let off = 0;
    const d = new Date(), dt = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate(), tm = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1);
    for (const [name, txt] of Object.entries(files)) {
      const nb = enc.encode(name), b = enc.encode(txt); let c = 0xffffffff;
      for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8);
      c = (c ^ 0xffffffff) >>> 0;
      const h = (central) => {
        const v = new DataView(new ArrayBuffer(central ? 46 : 30)); let p = 0;
        const u4 = (x) => { v.setUint32(p, x, true); p += 4; }, u2 = (x) => { v.setUint16(p, x, true); p += 2; };
        u4(central ? 0x02014b50 : 0x04034b50); if (central) u2(20); u2(20); u2(0x0800); u2(0); u2(tm); u2(dt); u4(c); u4(b.length); u4(b.length); u2(nb.length); u2(0);
        if (central) { u2(0); u2(0); u2(0); u4(0); u4(off); }
        return new Uint8Array(v.buffer);
      };
      cd.push(h(true), nb); parts.push(h(false), nb, b); off += 30 + nb.length + b.length;
    }
    const size = cd.reduce((a, x) => a + x.length, 0), v = new DataView(new ArrayBuffer(22)), n = Object.keys(files).length;
    v.setUint32(0, 0x06054b50, true); v.setUint16(8, n, true); v.setUint16(10, n, true); v.setUint32(12, size, true); v.setUint32(16, off, true);
    return new Blob([...parts, ...cd, new Uint8Array(v.buffer)], { type: "application/zip" });
  };

  /** 전달 패키지 파일 목록 */
  UXD.package = function (project) {
    const cfg = UXD.appConfig(project), f = {};
    f["AI_SPEC.md"] = UXD.spec(project);
    f["design.json"] = JSON.stringify(project, null, 2);
    if (project.settings.target !== "freestyle") project.entities.forEach((e) => { f[`cds/${UXD.cdsName(project, e, "C").toLowerCase()}.ddlx.asddlxs`] = UXD.cdsMde(project, e); });
    const W = "prototype/webapp/";
    project.pages.forEach((p) => { const dlg = p.floorplan === "dialog"; f[W + "view/" + p.id + (dlg ? ".fragment.xml" : ".view.xml")] = '<?xml version="1.0" encoding="UTF-8"?>\n' + UXD.pageXml(project, p); });
    f[W + "Runtime.js"] = "/* 화면 설계기가 만든 프로토타입 런타임 (목업 데이터로 동작). 실제 구현 시 참고용 */\nsap.ui.define(" + JSON.stringify(UXD.runtimeDeps, null, 2) + ", " + UXD.runtimeFactory.toString() + ");\n";
    f[W + "model/config.json"] = JSON.stringify(cfg, null, 2);
    f[W + "model/data.json"] = JSON.stringify(UXD.mockData(project), null, 2);
    f[W + "css/style.css"] = UXD.appCss();
    f[W + "index.html"] = `<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n<title>${project.name.replace(/[&<>]/g, "")}</title>\n<link rel="stylesheet" href="css/style.css">\n<script id="sap-ui-bootstrap" src="https://sdk.openui5.org/${UXD.UI5V}/resources/sap-ui-core.js" data-sap-ui-theme="${project.settings.theme}" data-sap-ui-language="ko" data-sap-ui-compat-version="edge" data-sap-ui-async="true" data-sap-ui-libs="sap.m,sap.f,sap.uxap,sap.ui.layout,sap.ui.table,sap.ui.unified" data-sap-ui-resource-roots='{"uxd.proto":"./"}' data-sap-ui-on-init="module:uxd/proto/main"></script>\n<style>html,body,#content{height:100%;margin:0}</style></head>\n<body class="sapUiBody sapUiSizeCompact"><div id="content"></div></body></html>\n`;
    f[W + "main.js"] = `sap.ui.define(["uxd/proto/Runtime", "sap/ui/core/Lib"], async function (Runtime, Lib) {\n  "use strict";\n  await Promise.all(["sap.m", "sap.f", "sap.uxap", "sap.ui.layout", "sap.ui.table", "sap.ui.unified"].map(function (n) { return Lib.load({ name: n }); }));\n  const get = async function (u) { return (await fetch(sap.ui.require.toUrl("uxd/proto/" + u))).json(); };\n  const cfg = await get("model/config.json");\n  cfg.data = await get("model/data.json");\n  cfg.viewName = function (p) { return "uxd.proto.view." + p.id; };\n  window.app = Runtime.start(cfg, "content");\n});\n`;
    f["README.md"] = `# ${project.name}\n\n화면 설계기에서 내보낸 AI 전달 패키지입니다.\n\n| 파일 | 용도 |\n|---|---|\n| \`AI_SPEC.md\` | **AI 에게 먼저 읽히는 문서.** 목적·지침·데이터·화면·액션·미결 사항 |\n| \`design.json\` | 설계 원본. 화면 설계기에서 '가져오기'로 다시 열 수 있음 |\n| \`cds/\` | CDS 메타데이터 확장 초안 |\n| \`prototype/webapp/\` | 목업 데이터로 동작하는 UI5 프로토타입 (화면 참고용) |\n\n## AI 에게 이렇게 요청하세요\n\n> 첨부한 AI_SPEC.md 를 읽고 명세대로 앱을 구현해줘. 화면 구조가 애매하면 design.json 과 prototype 을 참고하고, 임의로 정한 내용은 목록으로 알려줘.\n\n## 프로토타입 실행\n\n\`\`\`bash\ncd prototype/webapp && python3 -m http.server 8080   # http://localhost:8080\n\`\`\`\n`;
    return f;
  };
})();
