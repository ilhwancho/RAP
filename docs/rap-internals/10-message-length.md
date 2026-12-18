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

## 실무용: `ZCL_CIH_BEHV_MSG` — 문자열 하나를 v1~v4 로 (✅ 2026-12-18)

```abap
APPEND VALUE #( %tky = order-%tky
                %msg = zcl_cih_behv_msg=>new_message( iv_text     = lv_long_text          " 최대 200자
                                                      iv_severity = if_abap_behv_message=>severity-error ) )
       TO reported-salesorder.
```
- 기본 메시지 `ZCIH_MSG/000` = `&1&2&3&4`. ⚠️ 직접 만든 메시지를 쓸 때도 `& & & &` 처럼 공백을 넣으면 조각 사이에 공백이 생긴다. 고정 문구가 필요하면 `iv_msgid`/`iv_msgno` 로 다른 메시지(텍스트가 `…&1&2&3&4` 꼴)를 넘긴다.
- static 메서드에서는 `CL_ABAP_BEHV->new_message`(protected 인스턴스 메서드)를 못 부르므로, SAP 의 `lcl_abap_behv_msg` 와 같은 방식으로
  로컬 클래스 `lcl_msg`(`cx_no_check` + `IF_ABAP_BEHV_MESSAGE`, attr = `IF_T100_DYN_MSG~MSGV1..4`)를 만들어 돌려준다.
- `split`: 최대 50자씩, **단어 중간에서 자르지 않는다** — 50자 안의 마지막 공백 앞에서 자르고 공백은 다음 조각 앞에 둔다
  (끝 공백은 치환 때 사라지고 앞 공백은 남음). 공백이 없으면 50자에서 자른다. 200자를 넘으면 마지막 글자를 `…` 로.
  - 계기 (2026-12-18): `… no recipi|ent` 가 네트워크 응답에서도 `recipi ent` 로 나왔다.
    ✅ 원인은 사용자가 쓴 메시지 클래스 텍스트가 `& & & &` (자리표시자 사이 **공백**) 였기 때문. 그 공백이 그대로 변수 사이에 들어간다.
    → **메시지 텍스트는 반드시 `&1&2&3&4` (공백 없이, 번호 붙여)**. `&&` 는 리터럴 `&` 이스케이프라 `&&&&` 는 안 된다.
    단어 경계 분할은 그대로 둠 (올바른 메시지 텍스트에서도 결과 동일, 공백 있는 텍스트에서는 공백이 두 칸이 되는 정도).
- ABAP Unit 9/9 PASS (`ABAP/ZCIH_SO_BO/zcl_cih_behv_msg.clas.testclasses.abap`): 경계 공백·한글 원문이 `get_text( )` 와 같음.
  Gateway 도 T100 + 변수로 같은 방식으로 텍스트를 만든다 (위 실측). ⚠️ 이 클래스로 만든 메시지의 OData 응답은 따로 찍어 보지 않음.

## 200자 이상 — OData 로 나가는 경로 (✅ 소스 + HTTP 실측 2026-12-18)

### 소스
- 성공 응답(헤더 `sap-messages` / `SAP__Messages`): `CL_SADL_GW_V4_DPC_ADAPTER->map_message_to_gw_message` →
  `/IWBEP/IF_V4_RUNTIME_TYPES=>TY_S_MESSAGE` (class, number, variable_1~4 `SYMSGV`) — **텍스트 필드가 없다**.
- 오류 응답: `_write_msg_into_msg_container` → `add_t100( iv_msg_text = get_text( ) … iv_msg_v1..4 )`.
- 변수 추출: `CL_SADL_ENTITY_UTIL=>extract_converted_t100_msgvs` → `CL_MESSAGE_HELPER=>set_msg_vars_for_if_t100_msg` → `sy-msgv1..4` (CHAR 50).
- 기본 `get_text( )` (`CX_ROOT` → `CL_MESSAGE_HELPER=>get_t100_text_for`) 도 속성을 `sy-msgv1..4` 로 옮겨 치환 → STRING 속성도 50자에서 잘림.

### HTTP 실측 (UI `ZUI_CIH_SALESORDER_O4`, static action `testFlatParam` 에 임시 분기)
v1~v4 는 각 60자(`V1:` + 57자), 메시지 클래스 `ZCIH_MSGLEN3`: 001 = `&1&2&3&4` + 고정 65자(총 73), 003 = `&1&2&3&4`.

| 시험 | 메시지 | 성공(204, 헤더) | 오류(400, `error`) |
|---|---|---|---|
| `new_message( ZCIH_MSGLEN3/001 v1..v4 )` | 고정 65 + 변수 4×60 | **265자** (변수 각 50자로 잘림) | **265자** |
| `ZCX_CIH_LONG_MSG`, `get_text( )` 재정의로 508자 반환 | 003 + STRING 속성 4×60 | **200자** | **200자** — 재정의한 `get_text` **무시됨** |
| 같은 클래스, 재정의 없이 STRING 속성만 | 003 | 200자 | 200자 |
| `new_message( SABP_BEHV/041 )` (긴 텍스트 있는 SAP 메시지) | 69자 | `longtextUrl` 있음 | `@SAP__common.longtextUrl` 있음 |

- 결론: **한 메시지의 화면 텍스트 최대 = T100 텍스트 73자 안의 고정부 + 변수 4×50 ≈ 265자.**
  Gateway 는 오류 응답에서도 T100 키 + 변수로 텍스트를 다시 만든다 (`iv_msg_text`/`get_text` 재정의로 늘릴 수 없음).
- 긴 텍스트: 메시지에 문서(long text)가 있으면 Gateway 가 자동으로 상대 URL
  `longtextUrl = ../../../../../default/iwbep/common/0001/T100Longtexts(MessageClass='…',MessageNumber='…',Variable1..4)/Documentation` 를 붙인다
  (성공: 헤더/`SAP__Messages` 의 `longtextUrl`, 오류: `error.@SAP__common.longtextUrl`).
  - ✅ **요청 URL 기준**으로 풀어야 한다: `…/0001/SalesOrder/<ns>.testFlatParam` 기준 →
    `/sap/opu/odata4/sap/zui_cih_salesorder_o4/default/iwbep/common/0001/T100Longtexts(…)/Documentation` = **200, HTML 긴 텍스트** (변수 치환됨).
    서비스 루트 기준(`/sap/opu/odata4/sap/default/iwbep/…`)으로 풀면 403.
  - ✅ UI5 1.154 소스: `ODataModel.createUI5Message` → `_Helper.makeAbsolute(longtextUrl, sServiceUrl + sResourcePath)`,
    오류는 `_Helper.createError` 에서 `@…longtextUrl` 을 `oError.requestUrl` 기준으로 절대화 → `Message.descriptionUrl`.
  - ✅ FE V4 (`sap.fe.core` library-preload): 메시지 다이얼로그의 `MessageItem` 이 `longtextUrl:"{descriptionUrl}"` 로 바인딩,
    `sap.m.MessageView` 기본 `asyncDescriptionHandler` 가 그 URL 을 GET 해 설명(description)으로 표시.
    메시지 1건이어도 `descriptionUrl` 이 있으면 MessageBox 대신 Dialog 로 띄움. 단 **성공 1건은 Toast** 라 긴 텍스트가 안 보임.
  - → 앱 쪽 코드는 필요 없다. 메시지 클래스에 긴 텍스트만 있으면 FE 가 "상세" 화면에 보여 준다. ⚠️ 실제 브라우저 화면 확인은 안 함.
- ⚠️ 이 시스템에서는 **Z 메시지 클래스에 긴 텍스트를 만들 수 없었다**: ADT `PUT /sap/bc/adt/messageclass/{mc}/messages/{no}/longtext` → 405 (읽기 전용 HTML), `vit/docu` 경로 404.
  → 실무에서 265자를 넘기려면 **메시지를 여러 개로 나눈다.**

시험 코드(`testFlatParam` 앞부분에 넣었다가 원복함, `Remark` 로 분기: `I`/`E` + `265`/`CX`/`CXP`/`LT`):
```abap
DATA(v1) = |V1:{ repeat( val = 'a' occ = 57 ) }|.   " v2~v4 동일
DATA(full) = |FULL:{ repeat( val = '0123456789' occ = 50 ) }:END|.
CASE key-%param-Remark+1.
  WHEN '265'. lo_msg = new_message( id = 'ZCIH_MSGLEN3' number = '001' severity = sev v1 = v1 v2 = v2 v3 = v3 v4 = v4 ).
  WHEN 'CX'.  lo_msg = NEW zcx_cih_long_msg( severity = sev p1 = v1 p2 = v2 p3 = v3 p4 = v4 full_text = full ).
  WHEN 'LT'.  lo_msg = new_message( id = 'SABP_BEHV' number = '041' severity = sev v1 = 'ROOT' v2 = 'UPDATE' v3 = '1' ).
ENDCASE.
IF sev = if_abap_behv_message=>severity-error.
  APPEND VALUE #( %cid = key-%cid %fail-cause = if_abap_behv=>cause-unspecific ) TO failed-salesorder.
ENDIF.
APPEND VALUE #( %cid = key-%cid %msg = lo_msg ) TO reported-salesorder.
```
시험 객체(시스템에 남김): 메시지 클래스 `ZCIH_MSGLEN3`, 클래스 `ZCX_CIH_LONG_MSG` (`ABAP/ZCIH_SO_BO/zcx_cih_long_msg.clas.abap`).
