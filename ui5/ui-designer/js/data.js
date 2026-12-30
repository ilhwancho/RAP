/* 필드 유형 + 샘플 데이터 생성 (결정적: 같은 설계 → 같은 데이터) */
(function () {
  "use strict";
  const UXD = window.UXD;
  // abap: AI/개발자에게 제안하는 기본 타입
  UXD.fieldTypes = {
    string: { label: "텍스트", icon: "text", abap: (f) => `abap.char(${f.length || 40})` },
    text: { label: "긴 텍스트", icon: "document-text", abap: (f) => `abap.sstring(${f.length || 1000})` },
    integer: { label: "정수", icon: "number-sign", num: 1, abap: () => "abap.int4" },
    decimal: { label: "소수", icon: "measure", num: 1, abap: (f) => `abap.dec(${f.length || 15},${f.decimals || 2})` },
    amount: { label: "금액", icon: "money-bills", num: 1, abap: () => "abap.curr(15,2)" },
    quantity: { label: "수량", icon: "product", num: 1, abap: () => "abap.quan(13,3)" },
    percent: { label: "퍼센트", icon: "electrocardiogram", num: 1, abap: () => "abap.dec(5,2)" },
    date: { label: "날짜", icon: "appointment-2", abap: () => "abap.dats" },
    time: { label: "시간", icon: "time-entry-request", abap: () => "abap.tims" },
    datetime: { label: "일시", icon: "history", abap: () => "abap.utclong" },
    boolean: { label: "예/아니요", icon: "complete", abap: () => "abap_boolean" },
    status: { label: "상태/코드", icon: "status-positive", abap: (f) => `abap.char(${f.length || 2})` },
    email: { label: "이메일", icon: "email", abap: () => "abap.char(241)" },
    phone: { label: "전화번호", icon: "phone", abap: () => "abap.char(30)" },
    url: { label: "링크(URL)", icon: "chain-link", abap: () => "abap.string" },
    rating: { label: "평점", icon: "favorite", num: 1, abap: () => "abap.int1" }
  };
  UXD.states = { None: "회색(중립)", Success: "초록(긍정)", Warning: "주황(주의)", Error: "빨강(부정)", Information: "파랑(정보)" };

  const NAMES = ["김민준", "이서연", "박도윤", "최지우", "정하준", "강서윤", "조은우", "윤지민"];
  const COMP = ["한빛전자", "대성물산", "미래산업", "세종테크", "동방기계", "우리유통", "새한상사", "태양에너지"];
  const PROD = ["산업용 펌프", "제어 모듈", "스테인리스 밸브", "LED 패널", "베어링 세트", "유압 실린더", "온도 센서", "전원 케이블"];
  const CITY = ["서울", "부산", "대전", "인천", "광주", "울산", "수원", "대구"];
  const DEPT = ["구매팀", "영업1팀", "생산관리팀", "재무팀", "품질보증팀", "물류팀"];
  const TXT = ["정기 발주 건", "긴급 요청", "연간 계약 물량", "신규 거래처 건", "샘플 확인 후 진행", "분할 납품 예정"];

  function one(e, f, i) {
    const n = f.name.toLowerCase(), l = f.label, h = (i * 7 + f.name.length * 3) % 97;
    const pick = (a) => a[(i + (f.name.length % 3)) % a.length];
    const day = (k) => { const d = new Date(Date.UTC(2026, (i * 2 + 1) % 12, ((i * 5 + k) % 27) + 1)); return d.toISOString().slice(0, 10); };
    switch (f.type) {
      case "integer": return /item|pos|line|순번|항목/.test(n + l) ? (i + 1) * 10 : (h % 40) + 1;
      case "decimal": return Math.round((h + 1) * 137.5) / 10;
      case "amount": return (h + 3) * 12500;
      case "quantity": return (h % 50) + 1;
      case "percent": return (h * 13) % 101;
      case "rating": return (h % 5) + 1;
      case "date": return day(f.name.length);
      case "time": return String(8 + (h % 10)).padStart(2, "0") + ":" + String((h * 5) % 60).padStart(2, "0");
      case "datetime": return day(3) + "T" + String(8 + (h % 10)).padStart(2, "0") + ":30:00";
      case "boolean": return h % 3 !== 0;
      case "status": { const v = f.values && f.values.length ? f.values : [{ key: "A" }]; return v[i % v.length].key; }
      case "email": return ["minjun", "seoyeon", "doyun", "jiwoo", "hajun"][i % 5] + "@example.com";
      case "phone": return "02-555-0" + (100 + h);
      case "url": return "https://example.com/doc/" + (1000 + i);
      case "text": return pick(TXT) + ". 세부 내용은 담당자 확인 바랍니다.";
    }
    if (f.values && f.values.length) return f.values[i % f.values.length].key;
    if (/currency|통화/.test(n + l)) return "KRW";
    if (/unit|uom|단위/.test(n + l)) return "EA";
    if (f.key || /id$|no$|number|번호|코드/.test(n + l)) {
      const len = Math.min(f.length || 10, 10);
      return String(4500000120 + i * 3 + f.name.length).slice(-len);
    }
    if (/customer|vendor|supplier|partner|company|고객|거래처|공급|업체|회사/.test(n + l)) return pick(COMP);
    if (/product|material|item|제품|자재|품목|품명/.test(n + l)) return pick(PROD);
    if (/dept|team|org|부서|조직/.test(n + l)) return pick(DEPT);
    if (/city|region|plant|address|도시|지역|플랜트|주소|창고/.test(n + l)) return pick(CITY);
    if (/user|person|name|by$|owner|담당|요청자|승인자|이름|성명|사원/.test(n + l)) return pick(NAMES);
    return pick(TXT);
  }

  /** 상태 텍스트/색상 등 파생 값 */
  UXD.derive = function (e, row) {
    for (const f of e.fields) if (f.values && f.values.length) {
      const v = f.values.find((x) => String(x.key) === String(row[f.name]));
      row[f.name + "_Text"] = v ? v.text || v.key : row[f.name] === undefined ? "" : String(row[f.name]);
      row[f.name + "_State"] = (v && v.state) || "None";
    }
    return row;
  };
  UXD.sampleRows = function (e, count, offset) {
    const rows = [];
    if (e.rows && e.rows.length && !offset) for (const r of e.rows) rows.push(UXD.derive(e, Object.assign({}, r)));
    else for (let i = 0; i < count; i++) {
      const r = {};
      for (const f of e.fields) r[f.name] = one(e, f, i + (offset || 0));
      rows.push(UXD.derive(e, r));
    }
    return rows;
  };
  /** 전체 목업 데이터: 최상위 엔티티는 /이름, 하위는 부모 행 안 _이름 (OData 네비게이션과 같은 모양) */
  UXD.mockData = function (project) {
    const out = {};
    const childs = (e) => project.entities.filter((c) => c.parent === e.id);
    const fill = (e, rows, depth) => {
      for (const c of childs(e)) rows.forEach((r, i) => {
        const cr = UXD.sampleRows(c, 3 + (i % 3), depth === 1 ? i * 2 : 0);
        r["_" + c.name] = cr;
        if (depth < 3) fill(c, cr, depth + 1);
      });
    };
    for (const e of project.entities) {
      const rows = UXD.sampleRows(e, 12, 0);
      if (!e.parent) fill(e, rows, 1);
      out[e.name] = rows;
    }
    return out;
  };
})();
