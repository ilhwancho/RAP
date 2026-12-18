# 10. `new_message` / `new_message_with_text` 메시지 길이 한도

## 요약

| 방식 | 한도 | 이유 |
|---|---|---|
| `new_message( id number v1..v4 )` | 고정 텍스트 **73자** + 변수 **각 50자** (최대 4개) | T100 메시지 텍스트 CHAR 73, `IF_T100_DYN_MSG~MSGV1..4` 는 `SYMSGV` (CHAR 50) |
| `new_message_with_text( text )` | **50자** (넘으면 잘림) | 내부에서 `SABP_BEHV`/100 (`&1`) 에 `v1 = text` 하나만 넘김 |

- 50자를 넘는 자유 텍스트가 필요하면: 직접 메시지 클래스에 `&1&2&3&4` 메시지를 만들고 텍스트를 50자씩 잘라 v1~v4 로 넘기면 최대 200자.
  - 조각 끝의 공백은 CHAR 필드라 사라지므로, 자를 위치가 공백이면 다음 조각 앞에 붙이는 식으로 처리.
- 치환 후 최종 텍스트는 `get_text( )` (CX_ROOT, string) 로 만들어지므로 73자를 넘을 수 있다 (`&1 &2 &3 &4` 형태면 50×4 + 고정부).
- ⚠️ OData 응답/Fiori 표시 쪽 추가 길이 제한은 확인하지 않음.

## 근거 (✅, Z5U 2026-12-18)

- `CL_ABAP_BEHV->NEW_MESSAGE`: `v1..v4 TYPE simple` → `msgv1 = |{ v1 }|` 로 `lcl_abap_behv_msg` 생성자에 전달.
- `lcl_abap_behv_msg` (locals_def): `cx_no_check` 상속 + `IF_ABAP_BEHV_MESSAGE`, `MSGV1..4` 는 `IF_T100_DYN_MSG~MSGV1..4` 별칭.
- `IF_T100_DYN_MSG`: `data MSGV1 type SYMSGV` (CHAR 50) → 대입 시 50자 초과분 잘림.
- `CL_ABAP_BEHV->NEW_MESSAGE_WITH_TEXT`: `new_message( id = 'SABP_BEHV' number = 100 severity = severity v1 = text )`.
- 메시지 클래스 `SABP_BEHV` 100 텍스트 = `&1` (ADT `/sap/bc/adt/messageclass/sabp_behv`).

## 200자 이상 — OData 로 나가는 경로별 한도 (✅ 2026-12-18)

`CL_SADL_GW_V4_DPC_ADAPTER` 에서 RAP 메시지를 Gateway 메시지로 바꾸는 방식이 경로마다 다르다.

| 경로 | 변환 메서드 | 넘기는 값 | 실질 한도 |
|---|---|---|---|
| 성공 응답 (헤더 `sap-messages` / `SAP__Messages`) | `map_message_to_gw_message` | `/IWBEP/IF_V4_RUNTIME_TYPES=>TY_S_MESSAGE`: class, number, variable_1~4(`SYMSGV`) — **텍스트 필드 없음** | T100 텍스트(73) 안에서 고정부 + 변수 4×50. 예: `&1&2&3&4` + 고정 65자 ≈ 265자 |
| 오류 응답 (failed → `_raise`) | `_write_msg_into_msg_container` → `add_t100( iv_msg_text = get_text( ) … )` | 메시지 ID/번호/변수 + **`if_message~get_text( )` 결과(string)** | ⚠️ Gateway 가 `iv_msg_text` 를 그대로 쓰는지(T100 재조립 안 하는지)는 `/IWBEP/*` 구현 미확인 |

- 변수 추출: `CL_SADL_ENTITY_UTIL=>extract_converted_t100_msgvs` → `cl_message_helper=>set_msg_vars_for_if_t100_msg` → `sy-msgv1..4` (CHAR 50).
  → 자체 메시지 클래스(`IF_ABAP_BEHV_MESSAGE` 구현)에서 STRING 속성을 placeholder 에 연결해도 **성공 경로에서는 50자씩 잘린다**.
- 더 긴 설명이 필요하면 표준 방식은 (1) 메시지를 여러 개로 나누기, (2) 메시지 클래스 **긴 텍스트(long text, 문서화)** 를 쓰는 것.
  ⚠️ RAP/Gateway V4 가 긴 텍스트용 `longtextUrl` 을 채우는지는 미확인.
