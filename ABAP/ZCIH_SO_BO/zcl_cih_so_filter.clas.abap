"! <p class="shorttext synchronized">Sales Order - FE 필터(JSON) → range 변환·대상 조회</p>
"! 프론트(FE V4 커스텀 액션)가 테이블 바인딩 필터를 range 행 JSON 으로 보낸다.
"! 형식: {"ranges":[{"field":"CustomerID","sign":"I","option":"EQ","low":"X","high":""}]}
"! 지원하지 않는 필드·SIGN·OPTION·값은 무시하지 않고 에러로 돌려준다 (조건이 빠지면 대상이 늘어나므로).
"! 에러 문구는 50자 이내 (new_message_with_text 메시지가 50자에서 잘림).
CLASS zcl_cih_so_filter DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.

    TYPES:
      BEGIN OF ty_json_range,
        field  TYPE string,
        sign   TYPE string,
        option TYPE string,
        low    TYPE string,
        high   TYPE string,
      END OF ty_json_range,
      tt_json_range TYPE STANDARD TABLE OF ty_json_range WITH EMPTY KEY,
      BEGIN OF ty_json,
        ranges TYPE tt_json_range,
      END OF ty_json.

    " 필드별 range. 컴포넌트 이름 = OData 속성 이름 (대문자)
    TYPES:
      BEGIN OF ty_ranges,
        salesorderid  TYPE RANGE OF zc_cih_salesorder-salesorderid,
        customerid    TYPE RANGE OF zc_cih_salesorder-customerid,
        description   TYPE RANGE OF zc_cih_salesorder-description,
        orderdate     TYPE RANGE OF zc_cih_salesorder-orderdate,
        deliverydate  TYPE RANGE OF zc_cih_salesorder-deliverydate,
        overallstatus TYPE RANGE OF zc_cih_salesorder-overallstatus,
        totalamount   TYPE RANGE OF zc_cih_salesorder-totalamount,
        currencycode  TYPE RANGE OF zc_cih_salesorder-currencycode,
      END OF ty_ranges.

    TYPES:
      BEGIN OF ty_key,
        salesorderuuid TYPE zc_cih_salesorder-salesorderuuid,
        salesorderid   TYPE zc_cih_salesorder-salesorderid,
      END OF ty_key,
      tt_key TYPE STANDARD TABLE OF ty_key WITH EMPTY KEY.

    "! JSON → 필드별 range. 문제가 있으면 ev_error 에 사유 (es_ranges 는 쓰지 말 것)
    CLASS-METHODS parse
      IMPORTING iv_json   TYPE string
      EXPORTING es_ranges TYPE ty_ranges
                ev_error  TYPE string.

    "! 화면과 같은 projection(ZC_)에서 활성 인스턴스 조회 (DCL 동일 적용)
    CLASS-METHODS select_keys
      IMPORTING is_ranges     TYPE ty_ranges
      RETURNING VALUE(rt_key) TYPE tt_key.

  PRIVATE SECTION.
    "! 행 하나를 해당 필드 range 에 추가. 문제가 있으면 사유를 반환
    CLASS-METHODS add_row
      IMPORTING is_row          TYPE ty_json_range
      CHANGING  cs_ranges       TYPE ty_ranges
      RETURNING VALUE(rv_error) TYPE string.
    CLASS-METHODS set_value
      IMPORTING iv_value        TYPE string
                iv_what         TYPE string
      CHANGING  cv_field        TYPE any
      RETURNING VALUE(rv_error) TYPE string.
    "! 금액 range 를 화면(외부) 값 → DB 내부 값으로 (KRW 6000 → 60.00).
    "! 통화 소수점에 따라 달라지므로 통화 조건이 EQ 1개일 때만 허용
    CLASS-METHODS amount_to_internal
      CHANGING  cs_ranges       TYPE ty_ranges
      RETURNING VALUE(rv_error) TYPE string.
ENDCLASS.



CLASS zcl_cih_so_filter IMPLEMENTATION.

  METHOD parse.
    DATA ls_json TYPE ty_json.
    CLEAR: es_ranges, ev_error.
    IF iv_json IS INITIAL.
      RETURN.   " 조건 없음 = 전체
    ENDIF.
    TRY.
        xco_cp_json=>data->from_string( iv_json )->write_to( REF #( ls_json ) ).
      CATCH cx_root INTO DATA(lx_json).
        ev_error = |필터 JSON 해석 실패|.
        RETURN.
    ENDTRY.
    LOOP AT ls_json-ranges INTO DATA(ls_row).
      ev_error = add_row( EXPORTING is_row = ls_row CHANGING cs_ranges = es_ranges ).
      IF ev_error IS NOT INITIAL.
        CLEAR es_ranges.
        RETURN.
      ENDIF.
    ENDLOOP.
    ev_error = amount_to_internal( CHANGING cs_ranges = es_ranges ).
    IF ev_error IS NOT INITIAL.
      CLEAR es_ranges.
    ENDIF.
  ENDMETHOD.

  METHOD add_row.
    FIELD-SYMBOLS <lt_range> TYPE STANDARD TABLE.
    DATA lr_line TYPE REF TO data.

    DATA(lv_field) = to_upper( is_row-field ).
    ASSIGN COMPONENT lv_field OF STRUCTURE cs_ranges TO <lt_range>.
    IF sy-subrc <> 0.
      rv_error = |일괄 처리 미지원 필터 필드: { is_row-field }|.
      RETURN.
    ENDIF.

    DATA(lv_sign)   = to_upper( is_row-sign ).
    DATA(lv_option) = to_upper( is_row-option ).
    IF lv_sign <> 'I' AND lv_sign <> 'E'.
      rv_error = |{ is_row-field }: SIGN 오류 '{ is_row-sign }'|.
      RETURN.
    ENDIF.
    IF NOT matches( val = lv_option pcre = `EQ|NE|BT|NB|LT|LE|GT|GE|CP|NP` ).
      rv_error = |{ is_row-field }: OPTION 오류 '{ is_row-option }'|.
      RETURN.
    ENDIF.

    CREATE DATA lr_line LIKE LINE OF <lt_range>.
    ASSIGN lr_line->* TO FIELD-SYMBOL(<ls_line>).
    ASSIGN COMPONENT 'SIGN'   OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_sign>).
    ASSIGN COMPONENT 'OPTION' OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_option>).
    ASSIGN COMPONENT 'LOW'    OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_low>).
    ASSIGN COMPONENT 'HIGH'   OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_high>).
    <lv_sign>   = lv_sign.
    <lv_option> = lv_option.

    rv_error = set_value( EXPORTING iv_value = is_row-low iv_what = |{ is_row-field } LOW| CHANGING cv_field = <lv_low> ).
    IF rv_error IS INITIAL AND ( lv_option = 'BT' OR lv_option = 'NB' ).
      rv_error = set_value( EXPORTING iv_value = is_row-high iv_what = |{ is_row-field } HIGH| CHANGING cv_field = <lv_high> ).
    ENDIF.
    IF rv_error IS NOT INITIAL.
      RETURN.
    ENDIF.
    INSERT <ls_line> INTO TABLE <lt_range>.
  ENDMETHOD.

  METHOD set_value.
    " 대상 타입에 맞게 변환. 잘리거나 형식이 틀린 값은 조건이 바뀌므로 에러
    DATA(lo_type) = cl_abap_typedescr=>describe_by_data( cv_field ).
    CASE lo_type->type_kind.
      WHEN cl_abap_typedescr=>typekind_char.
        IF strlen( iv_value ) > lo_type->length / cl_abap_char_utilities=>charsize.
          rv_error = |{ iv_what }: 길이 초과 '{ iv_value }'|.
          RETURN.
        ENDIF.
        cv_field = iv_value.
      WHEN cl_abap_typedescr=>typekind_date.
        IF iv_value IS NOT INITIAL AND NOT matches( val = iv_value pcre = `\d{8}` ).
          rv_error = |{ iv_what }: 날짜 형식 오류 '{ iv_value }'|.
          RETURN.
        ENDIF.
        cv_field = iv_value.
      WHEN cl_abap_typedescr=>typekind_packed.
        TRY.
            cv_field = EXACT #( iv_value ).
          CATCH cx_sy_conversion_error.
            rv_error = |{ iv_what }: 숫자 오류 '{ iv_value }'|.
            RETURN.
        ENDTRY.
      WHEN OTHERS.
        rv_error = |{ iv_what }: 미지원 타입|.
        RETURN.
    ENDCASE.
  ENDMETHOD.

  METHOD amount_to_internal.
    IF cs_ranges-totalamount IS INITIAL.
      RETURN.
    ENDIF.
    IF lines( cs_ranges-currencycode ) <> 1
       OR cs_ranges-currencycode[ 1 ]-sign <> 'I' OR cs_ranges-currencycode[ 1 ]-option <> 'EQ'.
      rv_error = |금액 조건은 통화 1개(EQ)와 함께 지정하세요|.
      RETURN.
    ENDIF.
    DATA(lv_currency) = cs_ranges-currencycode[ 1 ]-low.
    SELECT SINGLE Decimals FROM I_Currency WHERE Currency = @lv_currency INTO @DATA(lv_decimals).
    IF sy-subrc <> 0.
      rv_error = |알 수 없는 통화 '{ lv_currency }'|.
      RETURN.
    ENDIF.
    " curr 필드는 소수 2자리로 저장 → 소수 0자리 통화는 /100, 3자리는 *10
    DATA(lv_factor) = ipow( base = CONV decfloat34( 10 ) exp = 2 - lv_decimals ).
    LOOP AT cs_ranges-totalamount ASSIGNING FIELD-SYMBOL(<ls_amount>).
      TRY.
          DATA(lv_low)  = CONV decfloat34( <ls_amount>-low ) / lv_factor.
          DATA(lv_high) = CONV decfloat34( <ls_amount>-high ) / lv_factor.
          <ls_amount>-low  = EXACT #( lv_low ).
          <ls_amount>-high = EXACT #( lv_high ).
        CATCH cx_sy_conversion_error.
          rv_error = |금액이 { lv_currency } 소수 자릿수를 넘습니다|.
          RETURN.
      ENDTRY.
    ENDLOOP.
  ENDMETHOD.

  METHOD select_keys.
    SELECT FROM zc_cih_salesorder
      FIELDS salesorderuuid, salesorderid
      WHERE salesorderid  IN @is_ranges-salesorderid
        AND customerid    IN @is_ranges-customerid
        AND description   IN @is_ranges-description
        AND orderdate     IN @is_ranges-orderdate
        AND deliverydate  IN @is_ranges-deliverydate
        AND overallstatus IN @is_ranges-overallstatus
        AND totalamount   IN @is_ranges-totalamount
        AND currencycode  IN @is_ranges-currencycode
      ORDER BY salesorderid
      INTO TABLE @rt_key.
  ENDMETHOD.

  METHOD if_oo_adt_classrun~main.
    " 수동 확인용: JSON → range → 조회
    DATA(lv_json) = `{"ranges":[` &&
      `{"field":"CustomerID","sign":"I","option":"EQ","low":"ZCIHTEST01","high":""},` &&
      `{"field":"CustomerID","sign":"I","option":"EQ","low":"ZCIHNOLIM","high":""},` &&
      `{"field":"SalesOrderID","sign":"E","option":"LE","low":"0000000004","high":""},` &&
      `{"field":"OrderDate","sign":"I","option":"BT","low":"20261101","high":"20261130"}]}`.
    parse( EXPORTING iv_json = lv_json IMPORTING es_ranges = DATA(ls_ranges) ev_error = DATA(lv_error) ).
    out->write( |error: { lv_error }| ).
    out->write( ls_ranges ).
    out->write( select_keys( ls_ranges ) ).
    parse( EXPORTING iv_json = `{"ranges":[{"field":"LocalCreatedBy","sign":"I","option":"EQ","low":"X"}]}`
           IMPORTING ev_error = lv_error ).
    out->write( |unknown field → { lv_error }| ).
    parse( EXPORTING iv_json = `{"ranges":[{"field":"OrderDate","sign":"I","option":"EQ","low":"2026-11-03"}]}`
           IMPORTING ev_error = lv_error ).
    out->write( |bad date → { lv_error }| ).
    parse( EXPORTING iv_json = `{"ranges":[{"field":"TotalAmount","sign":"I","option":"GT","low":"abc"}]}`
           IMPORTING ev_error = lv_error ).
    out->write( |bad number → { lv_error }| ).
  ENDMETHOD.

ENDCLASS.
