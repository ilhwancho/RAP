/*
 * FE V4 List Report 커스텀 액션: 테이블에 "실제로 적용된" 필터를 FIELD/SIGN/OPT/LOW/HIGH 행으로 바꿔
 * static action selectByFilter 의 바디에 그대로 넣는다.
 *   POST .../SalesOrder/<NS>.selectByFilter
 *   { "ExpectedCount": 3,
 *     "_Selection": [ { "Field": "CustomerID", "Sign": "I", "Opt": "EQ", "Low": "X", "High": "" }, ... ] }
 * 백엔드는 _Selection 을 ZCL_CIH_RANGE_TO_WHERE=>convert 에 그대로 넘겨 동적 WHERE 로 조회한다.
 *   정리: docs/fe/filter-to-selection-rows.md  (변환 규칙·실측 근거: docs/fe/filterbar-to-range-action.md)
 *
 * 조건 출처: FilterBar 조건이 아니라 테이블 row binding 의 Application/Control 필터.
 *   - Go 를 안 누른 조건이 섞이지 않고, 탭/테이블 필터까지 화면과 같으며, TODAY/LASTDAYS 는 이미 BT 로 풀려 있다.
 *   - 형태(UI5 1.148 실측): AND[ 필드별 (OR 그룹 = 포함 조건 | 개별 조건 = 각각 만족해야 함) ..., draft OR 그룹 ]
 *     예) NOTLE 5 → "GT 5" 가 AND 로 붙는다 → 첫 포함 조건 외의 AND 조건은 "여집합의 E 행"으로 만든다.
 * 원칙: 해석할 수 없는 조건은 무시하지 않고 에러 (조건이 빠지면 처리 대상이 늘어난다).
 * draft 유무: 메타데이터에 IsActiveEntity 속성이 있으면 draft 엔티티로 보고 활성 인스턴스만 센다.
 *   draft 없는 엔티티는 IsActiveEntity 가 없으므로 그 조건을 붙이면 $count 요청이 400 이 된다.
 *
 * 다른 앱에 옮길 때: ENTITY / TABLE_ID / ACTION 만 바꾼다 (액션 네임스페이스는 메타데이터에서 읽음).
 */
sap.ui.define(["sap/m/MessageBox", "sap/ui/model/Filter", "sap/ui/model/FilterOperator"], function (MessageBox, Filter, FilterOperator) {
  "use strict";

  const ENTITY = "/SalesOrder";                                   // List Report contextPath
  const ACTION = "selectByFilter";
  // FE 안정 API(TableAPI) ID: fe::table::<EntitySet>::LineItem::Table  ("...::LineItem" 은 내부 컨트롤이라 byId 거부)
  const TABLE_ID = "fe::table::SalesOrder::LineItem::Table";
  const DRAFT_PATH = /^(IsActiveEntity|HasActiveEntity|HasDraftEntity|SiblingEntity\/|DraftAdministrativeData\/)/;

  // 포함(양성) 연산자 → [OPT, CP 패턴(# 자리에 값)]
  const POS = { EQ: ["EQ"], BT: ["BT"], LT: ["LT"], LE: ["LE"], GT: ["GT"], GE: ["GE"],
                Contains: ["CP", "*#*"], StartsWith: ["CP", "#*"], EndsWith: ["CP", "*#"] };
  // 부정 연산자 → 대응 양성 연산자 (E 행)
  const NEG = { NE: "EQ", NB: "BT", NotContains: "Contains", NotStartsWith: "StartsWith", NotEndsWith: "EndsWith" };
  // 양성 연산자를 AND("반드시 만족")로 붙일 때 쓰는 여집합 OPT (E 행)
  const COMPL = { EQ: "NE", BT: "NB", LT: "GE", LE: "GT", GT: "LE", GE: "LT" };

  class SelectionError extends Error {}
  const fail = (msg) => { throw new SelectionError(msg); };

  // AND 를 펼쳐 conjunct 목록으로: 개별 Filter 또는 { or: [Filter...] }
  function flatten(aFilters, aOut) {
    aFilters.forEach((f) => {
      if (f.aFilters) {
        if (f.bAnd) { flatten(f.aFilters, aOut); } else { aOut.push({ or: f.aFilters }); }
      } else { aOut.push(f); }
    });
    return aOut;
  }

  // FE "편집 상태: 전체" 기본 조건: IsActiveEntity eq false or SiblingEntity/IsActiveEntity eq null
  function isDefaultDraftGroup(c) {
    const a = c.or || [];
    return a.length === 2 && a.every((f) => !f.aFilters) &&
      a.some((f) => f.sPath === "IsActiveEntity" && f.sOperator === "EQ" && f.oValue1 === false) &&
      a.some((f) => f.sPath === "SiblingEntity/IsActiveEntity" && f.sOperator === "EQ" && f.oValue1 === null);
  }

  // OData 값 → ABAP 내부 형식 문자열 (날짜 YYYYMMDD, Boolean X/'', CP 패턴은 # 이스케이프)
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
      s = sPattern.replace("#", s.replace(/[#*+]/g, "#$&"));             // ABAP CP 특수문자 이스케이프
    }
    if (s.length > 255) { fail(sPath + ": 값이 255자를 넘습니다"); }
    return s;
  }

  function leafCheck(f) {
    if (f.fnTest) { fail("커스텀 함수 필터는 지원하지 않습니다"); }
    if (f.bCaseSensitive === false) { fail(f.sPath + ": 대소문자 무시 조건은 range 로 표현할 수 없습니다"); }
    if (!f.sPath || f.sPath.includes("/")) { fail((f.sPath || "?") + ": 연관(내비게이션) 경로 조건은 지원하지 않습니다"); }
    if (!POS[f.sOperator] && !NEG[f.sOperator]) { fail(f.sPath + ": 연산자 " + f.sOperator + " 는 지원하지 않습니다"); }
  }

  // 행 하나: op 는 POS 키(양성 연산자) 또는 직접 지정한 ABAP OPT
  function row(oMeta, f, sSign, op) {
    const p = POS[op];
    const sOpt = p ? p[0] : op;
    return {
      Field: f.sPath,
      Sign: sSign,
      Opt: sOpt,
      Low: toAbapValue(oMeta, f.sPath, f.oValue1, p && p[1]),
      High: (sOpt === "BT" || sOpt === "NB") ? toAbapValue(oMeta, f.sPath, f.oValue2) : ""
    };
  }

  /** 테이블 바인딩 필터 → { rows: [{Field,Sign,Opt,Low,High}], fieldFilters: draft 조건을 뺀 원본 Filter($count 용) } */
  function toSelectionRows(aFilters, oMeta) {
    const aConj = flatten(aFilters, []);
    const mField = {}; const aFieldFilters = [];
    aConj.forEach((c) => {
      const aLeaves = c.or || [c];
      if (aLeaves.some((f) => f.aFilters)) { fail("중첩된 AND/OR 조건은 지원하지 않습니다"); }
      if (aLeaves.some((f) => DRAFT_PATH.test(f.sPath || ""))) {
        if (!isDefaultDraftGroup(c)) { fail("편집 상태 필터는 '전체'만 지원합니다"); }
        return;                                                           // 백엔드는 활성 인스턴스만 조회
      }
      aLeaves.forEach(leafCheck);
      const sPath = aLeaves[0].sPath;
      if (aLeaves.some((f) => f.sPath !== sPath)) { fail("여러 필드를 OR 로 묶은 조건은 지원하지 않습니다"); }
      (mField[sPath] = mField[sPath] || []).push(c);
      aFieldFilters.push(c.or ? new Filter({ filters: c.or, and: false }) : c);
    });

    const aRows = [];
    Object.keys(mField).forEach((sPath) => {
      const aC = mField[sPath];
      // 포함 그룹(I): OR 그룹 1개, 없으면 첫 양성 개별 조건
      const aOr = aC.filter((c) => c.or);
      if (aOr.length > 1) { fail(sPath + ": OR 그룹이 2개 이상인 조건은 지원하지 않습니다"); }
      const oInc = aOr[0] || aC.find((c) => POS[c.sOperator]);
      if (oInc) {
        (oInc.or || [oInc]).forEach((f) => {
          if (!POS[f.sOperator]) { fail(sPath + ": OR 그룹 안의 부정 조건은 지원하지 않습니다"); }
          aRows.push(row(oMeta, f, "I", f.sOperator));
        });
      }
      // 나머지 AND 조건은 "반드시 만족" → 여집합의 E 행
      aC.filter((c) => c !== oInc).forEach((f) => {
        if (NEG[f.sOperator]) {                                           // NE x → E EQ x, NotContains → E CP *x*
          aRows.push(row(oMeta, f, "E", NEG[f.sOperator]));
        } else if (COMPL[f.sOperator]) {                                  // GT 5 (NOTLE) → E LE 5
          aRows.push(row(oMeta, f, "E", COMPL[f.sOperator]));
        } else {                                                          // Contains 등 패턴 → E NP
          const r = row(oMeta, f, "E", f.sOperator); r.Opt = "NP"; aRows.push(r);
        }
      });
    });
    return { rows: aRows, fieldFilters: aFieldFilters };
  }

  function getRowBinding(oApi) {
    let oTable = oApi.byId(TABLE_ID);
    if (oTable && !oTable.getRowBinding && oTable.getContent) { oTable = oTable.getContent(); }
    const oBinding = oTable && oTable.getRowBinding && oTable.getRowBinding();
    // 초기 화면(initialLoad 꺼짐)에서는 binding 객체는 있지만 아직 요청 전이라 getDownloadUrl 이 "Result pending" 예외 (실측)
    let sUrl;
    try { sUrl = oBinding && oBinding.getDownloadUrl(); } catch (e) { sUrl = undefined; }
    if (!sUrl) { fail("테이블이 아직 조회되지 않았습니다. 먼저 이동(Go)으로 조회하세요"); }
    return { binding: oBinding, url: sUrl };
  }

  // 필터바 조건을 바꾸고 이동(Go)을 안 누르면 테이블은 이전 조건 그대로 → 화면 필터와 처리 대상이 달라진다.
  // 필터바 현재 조건(ExtensionAPI.getFilters)과 테이블에 적용된 조건을 같은 규칙으로 행으로 바꿔 비교한다.
  function checkApplied(oApi, oBinding, sUrl, aAppliedRows, oMeta) {
    const oFb = oApi.getFilters && oApi.getFilters();
    if (!oFb) { return; }                                                 // 필터바 없음
    const sAppliedSearch = (sUrl.match(/[?&]\$search=([^&]*)/) || [])[1];
    let aFbRows;
    try { aFbRows = toSelectionRows(oFb.filters || [], oMeta).rows; } catch (e) { aFbRows = null; }
    const key = (a) => JSON.stringify(a.map((x) => [x.Field, x.Sign, x.Opt, x.Low, x.High]).sort());
    if ((oFb.search || "") !== decodeURIComponent(sAppliedSearch || "") || !aFbRows || key(aFbRows) !== key(aAppliedRows)) {
      fail("필터 조건이 바뀌었습니다. 이동(Go)을 눌러 테이블에 적용한 뒤 실행하세요");
    }
  }

  function confirmAll(iCount) {
    return new Promise((resolve) => {
      MessageBox.confirm("필터 조건이 없습니다. 전체 " + iCount + "건을 대상으로 실행할까요?", {
        onClose: (sAction) => resolve(sAction === MessageBox.Action.OK)
      });
    });
  }

  // 서비스 스키마 네임스페이스 (예: com.sap.gateway.srvd.zui_cih_salesorder.v0001) = EntityContainer 이름에서 ".Container" 제거
  function serviceNamespace(oMeta) {
    const sContainer = oMeta.getObject("/$EntityContainer");
    return sContainer.slice(0, sContainer.lastIndexOf("."));
  }

  // draft 엔티티인지: 엔티티 타입에 IsActiveEntity 속성이 있는지로 판단
  function isDraftEntity(oMeta) {
    return !!oMeta.getObject(ENTITY + "/IsActiveEntity");
  }

  // 같은 조건(+ draft 면 활성 인스턴스만)으로 OData 가 센 건수 → ExpectedCount (백엔드 조회 건수와 다르면 백엔드가 거부)
  async function countTarget(oModel, aFieldFilters) {
    const aF = isDraftEntity(oModel.getMetaModel())
      ? aFieldFilters.concat([new Filter("IsActiveEntity", FilterOperator.EQ, true)])
      : aFieldFilters;
    const aApp = aF.length ? [new Filter({ filters: aF, and: true })] : [];   // 조건 없음 = 전체
    const oList = oModel.bindList(ENTITY, null, [], aApp, { $count: true, $$groupId: "$direct" });
    await oList.requestContexts(0, 1);
    return oList.getHeaderContext().getProperty("$count");
  }

  return {
    _toSelectionRows: toSelectionRows,   // 하네스 테스트용

    // manifest: controlConfiguration > @com.sap.vocabularies.UI.v1.LineItem > actions > <키> > press
    onSelectByFilter: async function () {
      const oApi = this;                 // FE 커스텀 액션 핸들러의 this = ExtensionAPI
      const oModel = oApi.getModel();
      let oBinding, r, iCount;
      try {
        // 1) 보내기 전 준비: 여기서 난 오류는 FE 가 모르므로 직접 보여 준다
        const oRow = getRowBinding(oApi);
        oBinding = oRow.binding;
        if (/[?&]\$search=/.test(oRow.url)) { fail("검색어($search) 조건은 지원하지 않습니다. 검색창을 비우세요"); }
        const oMeta = oModel.getMetaModel();
        r = toSelectionRows(oBinding.getFilters("Application").concat(oBinding.getFilters("Control")), oMeta);
        checkApplied(oApi, oBinding, oRow.url, toSelectionRows(oBinding.getFilters("Application"), oMeta).rows, oMeta);
        iCount = await countTarget(oModel, r.fieldFilters);
      } catch (e) {
        MessageBox.error("실행 불가: " + (e && e.message || String(e)));
        return { error: e && e.message || String(e) };
      }
      // 조건이 하나도 없으면 전체가 대상 → 한 번 더 확인
      if (r.rows.length === 0 && !(await confirmAll(iCount))) {
        return { cancelled: true };
      }
      try {
        // 2) 호출은 FE editFlow.invokeAction: 백엔드 메시지(reported)를 FE 가 표준 방식으로 보여 준다
        //    (성공 메시지 → 토스트, 실패 → 에러 다이얼로그). static action 은 테이블 header context 에 바운드.
        return await oApi.editFlow.invokeAction(serviceNamespace(oModel.getMetaModel()) + "." + ACTION, {
          contexts: oBinding.getHeaderContext(),
          parameterValues: [
            { name: "ExpectedCount", value: iCount },
            { name: "_Selection", value: r.rows }      // ← FIELD/SIGN/OPT/LOW/HIGH 행
          ],
          skipParameterDialog: true
        });
      } catch (e) {
        // 백엔드 오류 메시지는 FE 가 이미 다이얼로그로 보여 줬다 → 여기서 또 띄우지 않는다
        return { error: e && e.message || String(e) };
      }
    }
  };
});
