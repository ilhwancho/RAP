/*
 * FE V4 List Report 커스텀 액션: 테이블에 "실제로 적용된" 필터를 ABAP range 행(JSON)으로 바꿔
 * static action processByFilter 에 넘긴다. 페이징 때문에 화면에 다 안 올라온 행까지 백엔드가 다시 조회해 처리.
 *   설계·실측 정리: docs/fe/filterbar-to-range-action.md
 *
 * 조건 출처: FilterBar.getConditions() 가 아니라 테이블 row binding 의 Application 필터.
 *   - Go 를 안 누른 조건·탭/테이블 필터까지 실제 화면과 같고, TODAY/LASTDAYS 등 날짜 연산자는 이미 BT 로 풀려 있다.
 *   - 실측(UI5 1.148) 형태: AND[ 필드별 (OR 그룹 = 포함 조건 | 개별 조건 = 각각 만족해야 함) ..., draft OR 그룹 ]
 *     예) NOTLE 5 → "GT 5" 가 AND 로 붙는다. 그래서 첫 포함 조건 외의 AND 조건은 "반대 연산자의 E 행"으로 만든다.
 * 원칙: 해석할 수 없는 조건은 무시하지 않고 에러 (조건이 빠지면 처리 대상이 늘어난다).
 *       백엔드는 화면 OData $count(활성 인스턴스)와 SELECT 건수가 다르면 처리하지 않는다.
 */
sap.ui.define(["sap/m/MessageBox", "sap/ui/model/Filter", "sap/ui/model/FilterOperator"], function (MessageBox, Filter, FilterOperator) {
  "use strict";

  const NS = "com.sap.gateway.srvd.zui_cih_salesorder.v0001";
  const ENTITY = "/SalesOrder";
  // FE 안정 API(TableAPI) ID. "...::LineItem" 은 내부 MDC 테이블이라 ExtensionAPI.byId 가 거부함 (UI5 1.148 실측)
  const TABLE_ID = "fe::table::SalesOrder::LineItem::Table";
  const DRAFT_PATH = /^(IsActiveEntity|HasActiveEntity|HasDraftEntity|SiblingEntity\/|DraftAdministrativeData\/)/;

  // 포함(양성) 연산자 → ABAP option (+ CP 패턴, # 자리에 값)
  const POS = { EQ: ["EQ"], BT: ["BT"], LT: ["LT"], LE: ["LE"], GT: ["GT"], GE: ["GE"],
                Contains: ["CP", "*#*"], StartsWith: ["CP", "#*"], EndsWith: ["CP", "*#"] };
  // 부정 연산자 → 대응하는 양성 연산자 (E 행으로 만든다)
  const NEG = { NE: "EQ", NB: "BT", NotContains: "Contains", NotStartsWith: "StartsWith", NotEndsWith: "EndsWith" };
  // 양성 연산자를 "반드시 만족" 조건으로 AND 할 때 쓰는 여집합 option (E 행)
  const COMPL = { EQ: "NE", BT: "NB", LT: "GE", LE: "GT", GT: "LE", GE: "LT" };

  class RangeError_ extends Error {}
  const fail = (msg) => { throw new RangeError_(msg); };

  // AND 를 펼쳐 conjunct 목록으로: 개별 Filter 또는 { or: [Filter...] }
  function flatten(aFilters, aOut) {
    aFilters.forEach((f) => {
      if (f.aFilters) {
        if (f.bAnd) { flatten(f.aFilters, aOut); } else { aOut.push({ or: f.aFilters }); }
      } else { aOut.push(f); }
    });
    return aOut;
  }

  function isDefaultDraftGroup(c) {
    // FE "편집 상태: 전체" 기본 조건: IsActiveEntity eq false or SiblingEntity/IsActiveEntity eq null
    const a = c.or || [];
    return a.length === 2 && a.every((f) => !f.aFilters) &&
      a.some((f) => f.sPath === "IsActiveEntity" && f.sOperator === "EQ" && f.oValue1 === false) &&
      a.some((f) => f.sPath === "SiblingEntity/IsActiveEntity" && f.sOperator === "EQ" && f.oValue1 === null);
  }

  function toAbapValue(oMeta, sPath, v, sPattern) {
    const sType = oMeta.getObject(ENTITY + "/" + sPath + "/$Type");
    if (v === null || v === undefined) { fail(sPath + ": null 값 조건은 지원하지 않습니다"); }
    let s;
    switch (sType) {
      case "Edm.String": s = String(v); break;
      case "Edm.Date": s = String(v).replace(/-/g, ""); break;          // 2026-11-03 → 20261103
      case "Edm.Decimal": case "Edm.Int16": case "Edm.Int32": case "Edm.Int64": case "Edm.Byte": case "Edm.Double":
        s = String(v); break;
      case "Edm.Boolean": s = v ? "X" : ""; break;
      default: fail(sPath + ": 타입 " + sType + " 은 지원하지 않습니다");
    }
    if (sPattern) {
      if (sType !== "Edm.String") { fail(sPath + ": 문자열이 아닌 필드의 패턴 조건"); }
      s = sPattern.replace("#", s.replace(/[#*+]/g, "#$&"));             // CP 특수문자 이스케이프
    }
    return s;
  }

  function leafCheck(f) {
    if (f.fnTest) { fail("커스텀 함수 필터는 지원하지 않습니다"); }
    if (f.bCaseSensitive === false) { fail(f.sPath + ": 대소문자 무시 조건은 range 로 표현할 수 없습니다"); }
    if (!f.sPath || f.sPath.includes("/")) { fail((f.sPath || "?") + ": 연관(내비게이션) 경로 조건은 지원하지 않습니다"); }
    if (!POS[f.sOperator] && !NEG[f.sOperator]) { fail(f.sPath + ": 연산자 " + f.sOperator + " 는 지원하지 않습니다"); }
  }

  function row(oMeta, f, sign, op) {
    // op: 양성 연산자 이름 (POS 키) 또는 직접 지정한 ABAP option
    const p = POS[op];
    const opt = p ? p[0] : op;
    const low = toAbapValue(oMeta, f.sPath, f.oValue1, p && p[1]);
    const high = (opt === "BT" || opt === "NB") ? toAbapValue(oMeta, f.sPath, f.oValue2) : "";
    return { field: f.sPath, sign: sign, option: opt, low: low, high: high };
  }

  /** 테이블 바인딩 필터 → { ranges, fieldFilters } (fieldFilters: draft 조건을 뺀 원본 Filter, $count 용) */
  function toRanges(aFilters, oMeta) {
    const aConj = flatten(aFilters, []);
    const mField = {}; const aFieldFilters = [];
    aConj.forEach((c) => {
      const aLeaves = c.or || [c];
      if (aLeaves.some((f) => f.aFilters)) { fail("중첩된 AND/OR 조건은 지원하지 않습니다"); }
      if (aLeaves.some((f) => DRAFT_PATH.test(f.sPath || ""))) {
        if (!isDefaultDraftGroup(c)) { fail("편집 상태 필터는 '전체'만 지원합니다"); }
        return;                                                           // 백엔드는 활성 인스턴스만 처리
      }
      aLeaves.forEach(leafCheck);
      const sPath = aLeaves[0].sPath;
      if (aLeaves.some((f) => f.sPath !== sPath)) { fail("여러 필드를 OR 로 묶은 조건은 지원하지 않습니다"); }
      (mField[sPath] = mField[sPath] || []).push(c);
      aFieldFilters.push(c.or ? new Filter({ filters: c.or, and: false }) : c);
    });

    const aRanges = [];
    Object.keys(mField).forEach((sPath) => {
      const aC = mField[sPath];
      // 포함 그룹(I): OR 그룹 1개, 없으면 첫 양성 개별 조건
      const aOr = aC.filter((c) => c.or);
      if (aOr.length > 1) { fail(sPath + ": OR 그룹이 2개 이상인 조건은 지원하지 않습니다"); }
      let oInc = aOr[0] || aC.find((c) => POS[c.sOperator]);
      if (oInc) {
        (oInc.or || [oInc]).forEach((f) => {
          if (!POS[f.sOperator]) { fail(sPath + ": OR 그룹 안의 부정 조건은 지원하지 않습니다"); }
          aRanges.push(row(oMeta, f, "I", f.sOperator));
        });
      }
      // 나머지 AND 조건은 "반드시 만족" → 여집합의 E 행
      aC.filter((c) => c !== oInc).forEach((f) => {
        if (NEG[f.sOperator]) {                                           // NE x → E EQ x, NotContains → E CP *x*
          aRanges.push(row(oMeta, f, "E", NEG[f.sOperator]));
        } else if (COMPL[f.sOperator]) {                                  // GT 5 (NOTLE) → E LE 5
          aRanges.push(row(oMeta, f, "E", COMPL[f.sOperator]));
        } else {                                                          // Contains 등 패턴 → E NP
          const r = row(oMeta, f, "E", f.sOperator); r.option = "NP"; aRanges.push(r);
        }
      });
    });
    return { ranges: aRanges, fieldFilters: aFieldFilters };
  }

  function getRowBinding(oApi) {
    let oTable = oApi.byId(TABLE_ID);
    if (oTable && !oTable.getRowBinding && oTable.getContent) { oTable = oTable.getContent(); }
    const oBinding = oTable && oTable.getRowBinding && oTable.getRowBinding();
    if (!oBinding) { fail("테이블이 아직 조회되지 않았습니다 (Go 를 먼저 누르세요)"); }
    return oBinding;
  }

  async function countActive(oModel, aFieldFilters) {
    // 같은 조건(원본 Filter 그대로) + 활성 인스턴스만 → OData 가 센 건수. 백엔드 SELECT 와 비교용
    const aF = aFieldFilters.concat([new Filter("IsActiveEntity", FilterOperator.EQ, true)]);
    const oList = oModel.bindList(ENTITY, null, [], [new Filter({ filters: aF, and: true })], { $count: true, $$groupId: "$direct" });
    await oList.requestContexts(0, 1);
    return oList.getHeaderContext().getProperty("$count");
  }

  return {
    _toRanges: toRanges,   // 하네스 테스트용

    onProcessByFilter: async function () {
      const oApi = this;   // FE 커스텀 액션 핸들러의 this = ExtensionAPI
      const oModel = oApi.getModel();
      try {
        const oBinding = getRowBinding(oApi);
        if (/[?&]\$search=/.test(oBinding.getDownloadUrl())) { fail("검색어($search) 조건은 지원하지 않습니다. 검색창을 비우세요"); }
        const r = toRanges(oBinding.getFilters("Application").concat(oBinding.getFilters("Control")), oModel.getMetaModel());
        const iCount = await countActive(oModel, r.fieldFilters);

        const oOp = oModel.bindContext(ENTITY + "/" + NS + ".processByFilter(...)");
        oOp.setParameter("FilterJson", JSON.stringify({ ranges: r.ranges }));
        oOp.setParameter("ExpectedCount", iCount);
        await oOp.execute();
        const o = oOp.getBoundContext().getObject();
        MessageBox.success("필터 대상 " + o.MatchedCount + "건 처리\n" + (o.SalesOrderIDs || ""));
        return o;
      } catch (e) {
        MessageBox.error(e instanceof RangeError_ ? "일괄 처리 불가: " + e.message : (e.message || String(e)));
        return { error: e.message || String(e) };
      }
    }
  };
});
