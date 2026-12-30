# RAP 프레임워크 내부 동작 지식 베이스

RAP 런타임(EML, 트랜잭션, 세이브 시퀀스)과 OData/Gateway 요청 처리를 **실제 시스템 소스를 읽고** 분석한 결과를 모아 둔 곳입니다.
새 세션에서 RAP 내부 동작 질문을 받으면 **여기부터 읽고**, 부족한 부분만 소스로 확인한 뒤 결과를 다시 여기에 반영합니다.

- 분석 대상 시스템: `Z5U` (S/4HANA Cloud, client 080) — 접속은 `tools/adt/README.md`
- 소스 조회 도구: `python tools/adt/adt_source.py search|get|methods|show ...`

## 문서 목록

| 파일 | 주제 | 핵심 질문 |
|---|---|---|
| [01-architecture.md](01-architecture.md) | 전체 계층 구조, 클래스 지도 | EML/OData 가 어떤 클래스를 거쳐 핸들러·세이버에 도달하나 |
| [02-interaction-phase.md](02-interaction-phase.md) | MODIFY 처리 (권한·락·프리체크·핸들러·on-modify determination) | MODIFY 한 번에 내부에서 무슨 순서로 무엇이 실행되나 |
| [03-save-sequence.md](03-save-sequence.md) | COMMIT / 세이브 시퀀스, DVM | finalize~save 순서, 실패 처리, point of no return |
| [04-odata-batch.md](04-odata-batch.md) | OData V4 `$batch` / changeset 처리 (Gateway → SADL → RAP) | changeset 이 어떻게 LUW 가 되나 |
| [05-open-questions.md](05-open-questions.md) | 미분석 주제, 읽을 수 없는 소스 | 다음에 무엇을 더 파야 하나 |
| [06-action-parameters.md](06-action-parameters.md) | 액션 파라미터 (abstract entity/BDEF, flat vs deep, 필수 처리) | 파라미터 필드를 필수로 만들 수 있나, OData 에서 어떻게 검사되나 |
| [07-unit-testing.md](07-unit-testing.md) | RAP BO 유닛 테스트 (ABAP Unit, test double, handler 단위 vs EML 통합) | BO 테스트 클래스를 어디에 어떻게 만드나, 키워드 문서는 뭐라 하나 |
| [08-odata-messages.md](08-odata-messages.md) | 성공 응답의 메시지 (`sap-messages` 헤더 vs `SAP__Messages`, state/transition) | `reported` 메시지가 응답의 어디로 가나 |
| [09-draft-validation-prepare.md](09-draft-validation-prepare.md) | draft 에서 validation 시점, Prepare 내부, `draftfieldchanges` | draft PATCH 때 validation 이 왜 안 도나, Prepare 는 무엇인가 |
| [10-message-length.md](10-message-length.md) | `new_message` / `new_message_with_text` 길이 한도 | 메시지를 최대 몇 자까지 내보낼 수 있나 |
| [11-admin-timestamps.md](11-admin-timestamps.md) | `LastChangedAt` / `LocalLastChangedAt` 갱신 시점 (실측) | 자식·draft 수정 때 루트의 두 시각이 각각 바뀌나 |
| [12-business-events.md](12-business-events.md) | RAP 이벤트 발행·핸들러 실행 시점 | `RAISE ENTITY EVENT` 와 핸들러는 세이브 시퀀스의 언제 도나 |

## 표기 규칙

- ✅ **확인**: 시스템 소스를 직접 읽고 확인한 내용. 근거로 `클래스->메서드` 를 적는다.
- ⚠️ **추정**: 문서·일반 지식·간접 증거 기반. 소스로 확인하지 못함 (이유 기재).
- 줄번호(`~L702`)는 분석 당시 버전 기준 참고값이다. 릴리스가 바뀌면 달라질 수 있으니 **메서드 이름으로 찾는다**.

## 업데이트 규칙 (Claude 용)

1. 질문을 받으면 관련 문서를 먼저 읽고, 문서로 답할 수 있으면 소스 재분석 없이 답한다 (답변에 "문서 기준"임을 밝히고, 필요하면 핵심 메서드 1~2개만 재확인).
2. 문서에 없거나 ⚠️ 인 부분을 소스로 분석했다면, 같은 세션에서 해당 문서를 갱신한다.
   - 새 주제면 `0N-주제.md` 를 추가하고 위 목록에 등록한다.
   - 확인된 사실은 ⚠️ → ✅ 로 바꾸고 근거 메서드를 적는다.
   - `05-open-questions.md` 에서 해결된 항목은 지우고, 새로 생긴 의문은 추가한다.
3. 아래 "분석 이력" 에 한 줄 추가한다.
4. 문서와 실제 소스가 다르면(릴리스 변경 등) 소스를 따르고 문서를 고친다.

## 분석 이력

| 날짜 | 내용 |
|---|---|
| 2026-11-03 | 최초 작성: 아키텍처, interaction phase, save sequence, DVM, OData V4 changeset 처리 (`CL_ABAP_BEHV_CTRL`, `CL_RAP_BHV_PROCESSOR`, `CL_RAP_TRANSACTION_MANAGER`, `CL_ABAP_BEHV_SAVER_DVM`, `CL_ABAP_BEHV_DETVAL`, `CL_SADL_GW_V4_DPC_ADAPTER`, `CL_SADL_GW_V4_GENERIC_DPC`) |
| 2026-11-04 | 세이버 수집 조건(acc_modify), managed `save_modified` 빈 변경 시 호출, rollback/discard 시 cleanup 경로, 앱 class-data 수명 (`GROUP_BEHV_BY_CLSS`, `COLLECT_SAVERS`, `CL_ABAP_BEHV_SAVER_MNGD_CSP`, `_discard_changes`, `EXECUTE_ROLLBACK`) |
| 2026-11-04 | 액션 파라미터 필수 처리 실측 (flat vs deep, `mandatory : execute`, 대조 시험, Web API 응답) → 06 문서로 분리 |
| 2026-11-05 | 하위 엔티티 필수 `association ( mandatory : execute )` 실측 (빈 배열 통과, 아이템 필드 누락은 SADL_GW/053 400) → 06 문서 |
| 2026-11-09 | RAP BO 유닛 테스트 정리 → 07 문서 (키워드 문서 `ABAPCREATE_OBJECT_FOR_TESTING`·`ABAPCLASS_FOR_TESTING`·`ABENTEST_RELATIONS`, `BP_DEMO_MANAGED_ROOT_2`·`CL_SD_BEHV_SALESORDER` test include) |
| 2026-11-09 | OData V4 성공 응답 메시지 경로: `SAP__Messages` 요청 여부, state/transition, 헤더 메시지 (`CL_SADL_GW_V4_DPC_ADAPTER`, `CL_SADL_GW_V4_GENERIC_DPC`, `CL_RAP_RT_MESSAGE_HANDLER`) → 08 문서 |
| 2026-11-09 | 08 HTTP 실측: 헤더 `Sap-Messages` vs 본문 `SAP__Messages`(이동), state 메시지 동작, `sap-messages=transientOnly` 무효과 (`acceptOrder` 에 시험용 success 메시지 추가) |
| 2026-11-09 | draft 세이버(`CL_ABAP_BEHV_SAVER_MNGD_DSP`)는 DVM 미상속 → PATCH 시 on save validation 미실행, 트리거는 `draftfieldchanges` 에 저장, Prepare(`exec_determine_action is_draft`) 내부 → 09 문서 |
| 2026-11-09 | 07: 방식 A / A' / fixture 4개를 ZCIH_SO_BO 에 적용해 실측 (13 테스트 PASS), 확인된 사실·전체 코드 수록 |
| 2026-12-16 | 06: `deep table parameter` 는 OData 노출 불가(`SADL_EXPOSURE/315`, `$metadata` 500) → 루트 + composition 행 `deep parameter` 로 대체 (`selectByFilter`) |
| 2026-12-18 | 메시지 길이 한도: `new_message` 변수 CHAR 50 (`IF_T100_DYN_MSG`), `new_message_with_text` 는 `SABP_BEHV`/100 `&1` → 50자 (`CL_ABAP_BEHV`) → 10 문서 |
| 2026-12-18 | 10: 200자 초과 경로 — 성공 메시지는 `TY_S_MESSAGE`(텍스트 없음, 변수 SYMSGV), 오류는 `add_t100( iv_msg_text = get_text( ) )` (`CL_SADL_GW_V4_DPC_ADAPTER`, `CL_SADL_ENTITY_UTIL`) |
| 2026-12-18 | 10 HTTP 실측: 메시지 최대 ≈265자(73 고정 + 4×50), 오류 응답도 `get_text` 재정의 무시, 긴 텍스트 있으면 `longtextUrl` 자동 (`ZCIH_MSGLEN3`, `ZCX_CIH_LONG_MSG`) |
| 2026-12-18 | 10: `longtextUrl` 은 요청 URL 기준으로 풀림(200 HTML), UI5 `createUI5Message`/`createError` → `descriptionUrl`, FE MessageItem `longtextUrl` 바인딩으로 자동 표시 |
| 2026-12-18 | 10: `ZCL_CIH_BEHV_MSG`(문자열→v1~v4, 최대 200자, 메시지 `ZCIH_MSG/000`) 추가, ABAP Unit 7/7 |
| 2026-12-18 | 10: `ZCL_CIH_BEHV_MSG=>split` 단어 경계 분할로 변경 (`recipi ent` 사례, OData 응답 자체는 정상), ABAP Unit 9/9 |
| 2026-12-29 | 관리 타임스탬프 갱신 시점 EML 실측 (`ZR_CIH_SalesOrder`, active/draft/Activate) → 11 문서 |
| 2026-12-29 | 관리 필드 채우기 소스 분석, DATS/TIMS 분리 방법 (`CL_CSP_ACT_SET_ADMIN_DATA`) → 11 문서 |
| 2026-12-29 | 관리 필드가 채워지는 시점: save 단계 `SAVE_ACTIVE` 프로세스 (`CL_CSP_RUNTIME_CATALOG`) → 11 문서 |
| 2026-12-29 | 자식 변경 시 루트 Local 을 안 바꾸고 루트 컬럼 갱신 (additional save), 프레임워크 DB 쓰기 방식 (`CL_CSP_ACT_SAVE_TO_UPDATE_TASK`, `CL_CSP_ACT_SAVE_TO_DB`) → 11 문서 |
| 2026-12-29 | CBO 관리필드(ERDAT/AEDAT/`_LO` 등)와 RAP 관리필드 병행: on save determination 실측 (임시 BO) → 11 문서 |
| 2026-12-29 | on save determination 반복 루프 재확인: 상한 20, `exec_t`·`no_change_count` 동작 (`CL_ABAP_BEHV_DETVAL` 로컬) → 03 문서 |
| 2026-12-30 | 이벤트 발행(late save)·핸들러 비동기 실행(bgPF) 분석 (`CL_ABAP_BEHV_EVENTS`, `CL_RAP_EVENT_MANAGER`, `CL_RAP_EVENT_PROCESSOR_*`) → 12 문서 |
