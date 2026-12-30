# FE V4 필터 → range → RAP 액션 하네스

판매오더 서비스(`ZUI_CIH_SALESORDER_O4`, `/SalesOrder`) 위 최소 List Report 에 커스텀 액션 **"필터 대상 전체 처리"** 를 붙여
테이블 필터를 ABAP range JSON 으로 바꿔 static action `processByFilter` 에 넘긴다. 정리 문서: `docs/fe/filterbar-to-range-action.md`.

- `app/ext/FilterAction.js` : **실제 구현** (필터 → range 변환, 활성 인스턴스 `$count`, 액션 호출). 다른 앱에 옮길 때 `NS`·`ENTITY`·`TABLE_ID` 만 바꾼다.
- `app/ext/SelectionAction.js` : 같은 변환을 **FIELD/SIGN/OPT/LOW/HIGH 행**으로 만들어 `selectByFilter` 바디(`_Selection`)에 넣는 버전. 버튼 "필터 행 전송", E2E `run_sel.js` (`RUN=run_sel.js go.sh ...`). 정리 `docs/fe/filter-to-selection-rows.md`
- `app/manifest_nd.json` + `nd-fixture/` : draft 없는 엔티티 시험용 (`MAN=manifest_nd.json RUN=run_sel.js go.sh ...`). 서비스 `ZUI_CIH_SO_ND_O4` 는 시험 후 삭제했으므로 먼저 `python nd-fixture/deploy_nd.py ddls|bdef|srv|meta` 로 재배포
- `app/manifest_noload.json` + `run_initial.js` : 초기 화면 시나리오 (Go 전 / 조건 없음 / 필터바만 바꾸고 Go 안 누름 / Go 후 / 0건). `MAN=manifest_noload.json` 또는 기본 manifest 로 fwd.py 를 띄우고 실행
- `app/manifest.json` : `controlConfiguration > @UI.LineItem > actions > ProcessByFilter` (press = `zlrtest.ext.FilterAction.onProcessByFilter`)
- `fwd.py` : 127.0.0.1:**8767** 로컬 서버 (`/sap/*` 는 `adt_login` 세션으로 SAP 중계, `UI5V` 로 UI5 버전 고정)
- `run.js` : 케이스별로 필터바 조건(+검색어) 적용 → 버튼 클릭 → 보낸 `FilterJson`/`ExpectedCount` 와 결과 메시지 출력
- `unit.js` : `_toRanges` 단위 테스트 (손으로 만든 `sap.ui.model.Filter` → range / 에러)
- `probe.js` : 연산자별 `FilterBar.getFilterConditions()` 와 테이블 binding 필터 형태 덤프

실행 예:
```bash
tools/ui5-fe-filter-action/go.sh '[{},{"conds":{"SalesOrderID":[{"operator":"NOTLE","values":["0000000004"]}]}},{"search":"credit"}]'
# unit.js / probe.js 는 fwd.py 를 띄운 뒤: NODE_PATH=$(npm root -g) node tools/ui5-fe-filter-action/unit.js
```
