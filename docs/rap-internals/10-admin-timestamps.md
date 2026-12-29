# 10. 관리 타임스탬프 (`LastChangedAt` vs `LocalLastChangedAt`) 갱신 시점

managed + draft BO `ZR_CIH_SalesOrder` 에 EML 로 실측 (2026-12-29, Z5U). 값 채우기 소스는 아래 절 참조.
단계마다 `COMMIT ENTITIES` 후 active/draft 테이블을 직접 SELECT 해 비교. 측정용 클래스와 데이터는 삭제함.

- `LocalLastChangedAt`: `@Semantics.systemDateTime.localInstanceLastChangedAt` (루트·아이템 각각, `etag master`)
- `LastChangedAt`: `@Semantics.systemDateTime.lastChangedAt` (루트만, `total etag`)

## 결과 ✅ (실측)

| 작업 | 헤더 Local | 헤더 LastChangedAt | 아이템 A Local | 아이템 B Local |
|---|---|---|---|---|
| active 생성 (헤더+A+B) | 변경 | 변경 | 변경 | 변경 |
| active: 헤더 필드 수정 | 변경 | 변경 | - | - |
| active: A 의 `ProductID` 수정 (determination 없음) | **-** | **변경** | 변경 | - |
| active: A 의 `Quantity` 수정 (determination 이 헤더 총액 UPDATE) | 변경 | 변경 | 변경 | - |
| `Edit` (draft 생성, draft 값) | active 값 복사 | active 값 복사 | active 값 복사 | active 값 복사 |
| draft: 헤더 필드 수정 (draft 값) | 변경 | **-** | - | - |
| draft: A 의 `ProductID` 수정 (draft 값) | - | **-** | 변경 | - |
| `Activate` (헤더+A 변경분, active 값) | 변경 | 변경 | 변경 | - |
| `Activate` (A 만 변경, active 값) | **-** | **변경** | 변경 | - |

- 한 LUW 에서 함께 바뀐 값들은 같은 시각이다.
- draft 수정 중에는 active 테이블의 시각이 전혀 바뀌지 않는다.
- `Activate` 후 active 값은 draft 수정 시각이 아니라 활성화 시점의 새 시각이다.
- 자식만 바뀌어도 루트 `LastChangedAt` 은 프레임워크가 갱신한다 (determination 불필요).

## 참고
- EML 로 `Edit`, `Activate` 를 실행할 때 `%cid` 를 안 주면 `BEHAVIOR_CONTRACT_VIOLATION` (`CC/C:MISSING_CID`) 덤프.

## DATS / TIMS 필드에 넣기

- ✅ managed 런타임이 관리 필드를 채우는 곳: `CL_CSP_ACT_SET_ADMIN_DATA` (로컬 `lcla_admin_data_strategy`).
  채우는 종류는 created/lastChanged/localLastChanged 의 **At, By** 뿐이고, 날짜·시간을 나눠 채우는 로직은 없다.
- ✅ `add_mapping_for_timestamp`: At 필드는 `UTCLONG` 또는 `TIMESTAMP(L)` 만 기대한다. 변환할 수 없는 타입이면 `cx_csp_act_request=>incomp_type_for_timestamp` 숏덤프.
- ✅ draft 전략은 `lastChangedAt/By` 를 대상에서 제외한다 (위 실측의 "draft 수정 때 LastChangedAt 그대로" 와 일치).
- 방법 1 (권장): 타임스탬프만 저장하고 CDS 에서 분리. `tstmp_to_dats/tims( cast( ts as abap.dec(15,0) ), ... )`
  - ✅ check run 오류 없음. ✅ TIMESTAMPL → `dec(15,0)` cast 는 소수 초를 버린다 (데이터 프리뷰: `...15.8767520` → `...15`).
- 방법 2: 테이블에 실제 컬럼이 필요하면 `on save` determination. `update` 대신 업무 필드를 `field` 트리거로 나열해 자기 재트리거를 피한다. ⚠️ 이 BO 에서 실행해 보지는 않음.

## `LocalLastChangedAt` 을 determination 트리거 필드로 쓸 수 있나

- ✅ 관리 필드는 **save 단계**에서 채워진다: `CL_CSP_RUNTIME_CATALOG` 의 프로세스 `SAVE_ACTIVE` / `SAVE_DRAFT` 가 `get_buf_changes_to_save` → `set_admin_data` → DB 매핑 순으로 실행. 호출은 `CL_CSP_BEHV_A_HANDLER_FOR_SAVE->save`.
- ✅ on save determination 은 그보다 앞선 `finalize` (`CL_ABAP_BEHV_SAVER_DVM->finalize`), on modify 는 interaction phase 에서 실행된다.
- 따라서 active 저장에서는 determination 이 도는 시점에 이 필드가 아직 안 바뀌어 트리거가 되지 않는다 (소스 순서 기준).
- ⚠️ draft 는 `SAVE_DRAFT` 에서 채운 값이 Activate 때 트리거로 잡히는지 미확인.

## 자식만 바뀔 때 루트 컬럼을 갱신하되 루트 `LocalLastChangedAt` 은 그대로 두기

- determination 에서 루트를 EML UPDATE 하면 루트 인스턴스 변경이 되어 `LocalLastChangedAt` 도 바뀐다 (위 실측의 `Quantity` 케이스).
- 대안: 자식 엔티티에만 `with additional save with full data` 를 붙이고 `save_modified` 에서 루트 테이블 컬럼을 ABAP SQL 로 UPDATE. 버퍼를 안 거치므로 관리 필드가 갱신되지 않는다.
  - ✅ 저장 옵션은 엔티티별로 지정할 수 있다 (키워드 문서 `ABENBDL_SAVING`).
  - ✅ 프레임워크의 DB 쓰기는 update task 이고 (`CL_CSP_ACT_SAVE_TO_UPDATE_TASK`), UPDATE 는 indicator 방식 (`CL_CSP_ACT_SAVE_TO_DB` `update_with_indicators`) 이라 바뀐 컬럼만 쓴다.
  - ⚠️ 조합 전체(덮어쓰기 없음, 자식 삭제, Activate, 저장 직후 버퍼 값)는 미실측.

## CBO 관리필드(ERNAM/ERDAT/ERTIMS/AENAM/AEDAT/AETIMS/AEDAT_LO/AETIMS_LO) 와 RAP 관리필드 함께 쓰기 ✅ (실측 2026-12-29)

임시 managed + draft BO(루트+자식)로 검증 후 삭제. `_LO` 는 사용자 현지 시간대이며 RAP 의 local instance 와 다른 개념이다.

- RAP 필드: CDS `@Semantics...` 어노테이션. CBO 필드: 루트·자식에 각각 `determination ... on save { create; field <업무 필드 전부>; }`.
- 트리거에 관리필드를 넣지 않는다. 자식 determination 은 자식만 UPDATE 한다.

| 작업 | determination 호출 (루트/자식) | 루트 AE* | 루트 Local | 루트 LastChangedAt | 자식 AE* |
|---|---|---|---|---|---|
| active 생성 | 1 / 1 | 기록 | 기록 | 기록 | 기록 |
| active 루트 수정 | 1 / 0 | 변경 | 변경 | 변경 | - |
| active 자식 수정 | 0 / 1 | - | - | 변경 | 그 자식만 변경 |
| active 자식 추가 | 0 / 1 | - | - | 변경 | 새 자식만 기록 |
| active 자식 삭제 | 0 / 0 | - | - | 변경 | - |
| Edit, draft 수정 저장 | 0 / 0 | - | - | - | - (active 기준) |
| Activate (자식만 변경) | 0 / 1 | - | - | 변경 | 그 자식만 변경 |
| Activate (루트만 변경) | 1 / 0 | 변경 | 변경 | 변경 | - |

ER* 는 수정·활성화 후에도 유지됐고, 재실행(루프)은 없었다.

```abap
CLASS lhc_Root DEFINITION INHERITING FROM cl_abap_behavior_handler.
  PRIVATE SECTION.
    METHODS setCboAdmin FOR DETERMINE ON SAVE IMPORTING keys FOR Root~setCboAdmin.
ENDCLASS.
CLASS lhc_Root IMPLEMENTATION.
  METHOD setCboAdmin.
    READ ENTITIES OF zr_xxx IN LOCAL MODE
      ENTITY Root FIELDS ( Ernam Erdat Ertims ) WITH CORRESPONDING #( keys )
      RESULT DATA(rows).
    CHECK rows IS NOT INITIAL.

    DATA(user) = cl_abap_context_info=>get_user_technical_name( ).
    DATA(now)  = utclong_current( ).
    CONVERT UTCLONG now INTO DATE DATA(d)    TIME DATA(t)    TIME ZONE 'UTC'.
    CONVERT UTCLONG now INTO DATE DATA(d_lo) TIME DATA(t_lo) TIME ZONE 'UTC+9'.

    MODIFY ENTITIES OF zr_xxx IN LOCAL MODE
      ENTITY Root
        UPDATE FIELDS ( Ernam Erdat Ertims Aenam Aedat Aetims AedatLo AetimsLo )
        WITH VALUE #( FOR r IN rows
          ( %tky    = r-%tky
            Ernam   = COND #( WHEN r-Erdat IS INITIAL THEN user ELSE r-Ernam )
            Erdat   = COND #( WHEN r-Erdat IS INITIAL THEN d    ELSE r-Erdat )
            Ertims  = COND #( WHEN r-Erdat IS INITIAL THEN t    ELSE r-Ertims )
            Aenam   = user
            Aedat   = d     Aetims   = t
            AedatLo = d_lo  AetimsLo = t_lo ) ).
  ENDMETHOD.
ENDCLASS.
```
