# RAP 작성 노트

코드는 Z5U 의 판매오더 BO(`ZR_CIH_SalesOrder`)에서 가져왔다. 816 에서 다르면 `check` 와 `docu` 를 따른다.

## BDEF 뼈대 (managed + draft, 루트)
```abap
managed implementation in class zbp_r_cih_salesorder unique;
strict ( 2 );
with draft;

define behavior for ZR_CIH_SalesOrder alias SalesOrder
persistent table zat_cih_soh
draft table zdt_cih_soh
etag master LocalLastChangedAt
lock master total etag LastChangedAt
authorization master ( global )
{
  field ( readonly ) SalesOrderUUID, SalesOrderID, TotalAmount;
  field ( numbering : managed ) SalesOrderUUID;
  field ( mandatory ) CustomerID, OrderDate;

  create; update; delete;
  association _Item { create ( features : instance ); with draft; }
  action ( features : instance ) acceptOrder result [1] $self;

  determination setSalesOrderID on save { create; }
  validation validateDates on save { create; field OrderDate, DeliveryDate; }

  draft action Resume; draft action Edit; draft action Discard;
  draft action Activate optimized;
  draft determine action Prepare { validation validateDates; }
  // mapping for zat_cih_soh { ... } 필수
}
```

## validation
```abap
METHOD validateDates.
  READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
    ENTITY SalesOrder
      FIELDS ( OrderDate DeliveryDate ) WITH CORRESPONDING #( keys )
    RESULT DATA(orders).

  LOOP AT orders INTO DATA(order).
    " 이전 오류 메시지를 지운다
    APPEND VALUE #( %tky = order-%tky %state_area = 'VALIDATE_DATES' ) TO reported-salesorder.

    IF order-DeliveryDate IS NOT INITIAL AND order-DeliveryDate < order-OrderDate.
      APPEND VALUE #( %tky = order-%tky ) TO failed-salesorder.
      APPEND VALUE #( %tky                  = order-%tky
                      %state_area           = 'VALIDATE_DATES'
                      %msg                  = new_message_with_text(
                                                severity = if_abap_behv_message=>severity-error
                                                text     = '납품일은 주문일 이후여야 합니다.' )
                      %element-DeliveryDate = if_abap_behv=>mk-on ) TO reported-salesorder.
    ENDIF.
  ENDLOOP.
ENDMETHOD.
```

## determination
```abap
METHOD calcNetAmount.
  READ ENTITIES OF zr_cih_salesorder IN LOCAL MODE
    ENTITY SalesOrderItem
      FIELDS ( Quantity UnitPrice ) WITH CORRESPONDING #( keys )
    RESULT DATA(items).

  MODIFY ENTITIES OF zr_cih_salesorder IN LOCAL MODE
    ENTITY SalesOrderItem
      UPDATE FIELDS ( NetAmount )
      WITH VALUE #( FOR item IN items ( %tky      = item-%tky
                                        NetAmount = item-Quantity * item-UnitPrice ) ).
ENDMETHOD.
```
자기가 바꾸는 필드를 자기 트리거에 넣지 않는다. 반복 실행된다.

## 알아둘 것
- draft 를 수정하는 동안에는 on save validation 이 돌지 않는다. `Prepare` 에 넣어야 저장 버튼에서 검사된다.
- `new_message_with_text` 의 문구는 50자에서 잘린다.
- 화면에서 다른 필드가 바로 갱신되려면 BDEF 의 `side effects` 가 필요하다.
- 표준 BO 를 EML 로 바꾸는 배치에서는 `COMMIT ENTITIES` 실패 뒤 `ROLLBACK ENTITIES` 를 한다. 안 하면 다음 커밋에서 덤프가 날 수 있다.
- 표준 BO 의 필수 필드는 문서만 믿지 말고 샌드박스에서 한 건 만들어 확인한다.

## 테스트
| 대상 | 방법 |
|---|---|
| 업무 규칙 클래스 | 인터페이스로 가짜 데이터 주입 (`src/zcl_cih_credit_check.clas.testclasses.abap`) |
| DB 조회 클래스 | `cl_osql_test_environment` (`src/zcl_cih_credit_data_db.clas.testclasses.abap`) |
| 핸들러 메서드 | 핸들러 정의에 `FRIENDS ltc_...` 를 붙이고 `CREATE OBJECT ... FOR TESTING` |
