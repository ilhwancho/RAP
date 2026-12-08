# 04. OData V4 `$batch` / changeset 처리 (Gateway → SADL → RAP)

## 흐름

### ① Gateway `/IWBEP` ⚠️ (소스 비공개, ADT 404)
- `$batch` 를 changeset 단위와 changeset 밖 개별 요청(GET 등)으로 분해.
- changeset 마다 DPC 의 `/iwbep/if_v4_dp_batch~process_change_set( io_request, io_response )` 호출,
  batch 전체는 `/iwbep/if_v4_dp_batch~process_batch` (SADL 어댑터가 redefine 후 super 호출).

### ② `CL_SADL_GW_V4_DPC_ADAPTER` ✅
- `process_batch`: `io_request->get_todos` 로 JSON batch 의존성(`ids_of_prerequisites`) 확인, `_batch_check_state_relev_ops` 후 `super->process_batch`.
- `process_change_set` (~L1876):
  1. `_prepare_change_set` → changeset 내 모든 operation 을 **종류별로 분리**: `ls_change_set-create / update / delete / action` (+ deep create, bulk action, operation dependency)
  2. sticky discard 면 `_sticky_call_badi_for_discard` 만
  3. bulk action 이면 `mo_dpc->execute_bulk_action`
  4. 아니면 **`mo_dpc->process_change_set(...)` 1회 호출**
  5. `_post_process_change_set` (응답 구성)
  6. 성공 + idempotency 요청이면 `io_response->save_for_idempotency( )` 후 `COMMIT WORK` 한 번 더

### ③ `CL_SADL_GW_V4_GENERIC_DPC->if_sadl_gw_v4_generic_dpc~process_change_set` ✅ (~L793)
- update: `_check_up_nav_path_and_add_src` (내비게이션 경로 update 가 사실상 create 면 implicit create 로 전환), `SAP__Messages` 요청 여부 플래그, `_reject_hidden_elements`
- create: `_check_cr_nav_path_and_add_src` (예: `SalesOrder(...)/_Item` POST → create-by-association)
- delete/action: nav path 해석, action 의 requested elements 계산
- **`lo_changeset->modify( it_create, it_update, it_delete, it_action, iv_is_sticky_session, iv_strict_handling_requested, it_operation_dependency )` 1회**
- 실패: `_get_and_clear_messages` (transition + state messages)
- 성공: `_postprocess_changeset` → `CL_SADL_GW_DPC_BATCH->register_entity_for_read / read_modified_entities` 로 변경 엔티티 재조회, 메시지 매핑

### ④ `CL_RAP_TRANSACTION_MANAGER->if_sadl_changeset~modify` ✅ (~L185)
```abap
RAISE EVENT before_modify_sadl ...
_prepare_operations( ... )        " RAP(bhv) 와 레거시 BOPF(ai) 요청 분리
" (JSON batch 의존성이 있는데 ai 요청이 섞이면 cx_rap_non_rap_dependency)
mo_ai_changeset->modify( ... )    " ai 요청이 있으면
mo_bhv_transaction_processor->modify( ... it_operation_dependency ... )   " = 02 의 interaction phase 와 같은 처리
IF ev_failed = abap_false AND ( 비sticky OR sticky save 액션 ).
  _save( ... )                    " = 03 의 세이브 시퀀스 전체 + COMMIT WORK
ENDIF.
IF ev_failed = abap_true AND 비sticky.
  discard_changes( )              " 버퍼 전부 폐기 (자동 롤백)
ENDIF.
lo_changeset_smsgs->handle_state_messages( ... )
```

## 결론 ✅
- **changeset 1개 = modify 1회 + 세이브 시퀀스 1회 = LUW 1개**, all-or-nothing.
- changeset 여러 개 → 각각 독립 LUW. 뒤 changeset 실패가 앞서 커밋된 changeset 을 되돌리지 않음.
- changeset 안 operation 은 요청 순서대로 1건씩이 아니라 **종류별로 묶여 한 번에** 처리. content-ID(`$1`) 참조는 cid registry / `it_operation_dependency` 로 연결.
- 실패 처리 차이: EML `COMMIT ENTITIES` 실패 → 버퍼 유지 / OData changeset 실패 → `discard_changes` 자동.
- sticky session(BOPF 레거시 draft 등): 세이브는 "sticky save" 액션일 때만, 실패해도 discard 안 함.

## 단일 POST 에 다건(배열 body) ✅ HTTP 실측 (2026-12-07)
- `POST .../SalesOrder` (ZUI_CIH_SALESORDER_O4) body `[{}, {}]` → **400** `CX_SXML_PARSE_ERROR` / `/IWCOR/CX_OD_BAD_REQUEST` ("malformed syntax").
- body `{"value":[{}, {}]}` → **400** `/IWCOR/CX_OD_EP_PROPERTY_ERROR` ("Property 'val...' is invalid") — 엔티티 1건으로 파싱 후 `value` 를 속성으로 봄.
- 둘 다 Gateway(`/IWCOR`) 요청 파싱 단계에서 거부 → RAP(BDEF) 까지 가지 않음. 따라서 managed/unmanaged/custom entity 무관.
- 다건 create 방법: `$batch` changeset 에 POST N개(→ create 핸들러 `entities` 에 N건, LUW 1개), 또는 composition 이 있으면 deep create.
  단일 요청 배열이 꼭 필요하면 테이블 파라미터 static action 으로 설계.

## Custom entity + unmanaged create ✅ HTTP 실측 (2026-12-07, `ABAP/ZCIH_CE_TEST`)
- 구성: `define root custom entity ZR_CIH_CE_DEMO` (query `ZCL_CIH_CE_DEMO_QUERY`) + `unmanaged` BDEF `create;` + saver `save` 에서 `INSERT zat_cih_ce`.
  BDEF `read` 는 `Source='BDEF_READ'`, query 는 `Source='QUERY'` 를 채워 응답 출처를 구분.
- **POST 응답 = 요청 body 위에 query 결과를 덮어쓴 것** ✅ (소스 + 실측)
  1. `CL_SADL_GW_V4_GENERIC_DPC->create_entity`: `rs_entity_data = ir_data` (**파싱된 요청 body**)
  2. `_postprocess_changeset` (~L2303 "re-read entities after creation"): `register_entity_for_read( ir_data_line = rs_entity_data, it_key_names = 그 키 )`
  3. `CL_SADL_GW_DPC_BATCH->read_modified_entities` → `_fetch_data` → `get_entity_set` (키 value-set 조건) → custom entity 면 **query 클래스 호출**
  4. `_map_data_to_registered_refs`: query 결과 중 **키가 같은 행이 있으면 `MOVE-CORRESPONDING` 으로 body 구조를 덮어씀**.
     **없으면 아무것도 안 함** (트레이스 켜져 있을 때만 "Instance could not be read after 'successful' modification") → **요청 body 가 그대로 201 응답**.
  - 실측: query 가 `X*` Id 를 빼도록 바꾼 뒤 POST → `XA957` 은 201 + `Source=""`(body 그대로), `NA957` 은 201 + `Source="QUERY"`.
  - 즉 "body 를 그대로 뱉는다" = **query 가 그 키로 행을 못 돌려준 것** (키 불일치, 필터 처리 누락, 다른 테이블/스키마에서 못 찾음 등). 에러가 나지 않으므로 알아채기 어렵다.
  - BDEF `read` 는 이 경로에 없음 (응답 구성은 SADL query 경로). ⚠️ 키는 body 의 값 기준 — early numbering 으로 키를 바꿀 때 `rs_entity_data` 에 반영되는지는 미확인.
- create 핸들러에서 `failed`+`reported` → **400**, 메시지 `SABP_BEHV/100` + 텍스트, `ExceptionCategory = Provider_Application_Error`.
- `$batch` 한 changeset 에 POST 2건 → 둘 다 201. 정상 1건 + 중복 1건 → changeset 응답 400 하나로 묶이고 정상 건도 **저장 안 됨** (all-or-nothing 확인).

## Draft (Fiori Elements) ⚠️ 부분 확인
- 편집 중 PATCH 도 각각 changeset → modify + 세이브 시퀀스. 단 draft 인스턴스는 DSP 세이버(`CL_ABAP_BEHV_SAVER_MNGD_DSP`)가 draft 테이블에 기록.
- active 저장과 validation 은 `Prepare`(draft determine action) / `Activate` 액션 처리 시. BDEF `draft determine action Prepare { validation ... }` 가 `cl_abap_behv_detval=>exec_determine_action( is_draft = abap_true )` 로 연결되는 것으로 보임 (호출점 미확인).
- activate 시 락/프리체크/권한 일부 생략은 ✅ (`m_draft_activate`, 02 참조).

## 메시지
- 실패 시 `et_message` (transition), 성공 시 `SAP__Messages` 요청 엔티티에 state message 재조회 (`_postprocess_changeset`, `_upsert_elist_get_state_msgs`).

## 액션 파라미터
액션 파라미터 처리(필수 필드, flat vs deep)는 [06-action-parameters.md](06-action-parameters.md) 참조.
