"! 레인지 테이블 → ABAP SQL 동적 WHERE 문자열 (CL_SHDB_SELTAB 대체, ABAP Cloud 용)
CLASS zcl_cih_range_to_where DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    "! 레인지 테이블 → ABAP SQL 동적 WHERE 조건 문자열
    "! @parameter iv_field | DB 필드명 (CDS 요소명)
    "! @parameter it_range | SIGN/OPTION/LOW/HIGH 를 가진 레인지 테이블
    "! @parameter rv_where | 조건 문자열. 레인지가 비면 빈 문자열
    CLASS-METHODS convert
      IMPORTING iv_field        TYPE csequence
                it_range        TYPE ANY TABLE
      RETURNING VALUE(rv_where) TYPE string
      RAISING   cx_sy_create_data_error.
    TYPES: BEGIN OF ty_named_range,
             field TYPE string,
             range TYPE REF TO data,
           END OF ty_named_range,
           tt_named_range TYPE STANDARD TABLE OF ty_named_range WITH EMPTY KEY.
    "! 여러 필드를 AND 로 결합. 빈 레인지는 건너뜀
    CLASS-METHODS combine
      IMPORTING it_ranges       TYPE tt_named_range
      RETURNING VALUE(rv_where) TYPE string
      RAISING   cx_sy_create_data_error.
  PRIVATE SECTION.
    CLASS-METHODS literal
      IMPORTING iv_value      TYPE any
                iv_prefix     TYPE string
      RETURNING VALUE(rv_lit) TYPE string.
    CLASS-METHODS like_pattern
      IMPORTING iv_value      TYPE any
      RETURNING VALUE(rv_pat) TYPE string.
    CLASS-METHODS line_condition
      IMPORTING iv_field       TYPE string
                iv_option      TYPE csequence
                iv_low         TYPE any
                iv_high        TYPE any
                iv_prefix      TYPE string
      RETURNING VALUE(rv_cond) TYPE string.
ENDCLASS.

CLASS zcl_cih_range_to_where IMPLEMENTATION.
  METHOD convert.
    CHECK it_range IS NOT INITIAL.

    " RTTS: 레인지 구조 확인 + LOW 가 숫자 타입인지
    DATA(lo_table) = CAST cl_abap_tabledescr( cl_abap_typedescr=>describe_by_data( it_range ) ).
    DATA(lo_line_type) = lo_table->get_table_line_type( ).
    IF lo_line_type->kind <> cl_abap_typedescr=>kind_struct.
      RAISE EXCEPTION TYPE cx_sy_create_data_error.
    ENDIF.
    DATA(lo_line)  = CAST cl_abap_structdescr( lo_line_type ).
    DATA(lt_comp)  = lo_line->get_components( ).
    IF NOT ( line_exists( lt_comp[ name = 'SIGN' ] ) AND line_exists( lt_comp[ name = 'OPTION' ] )
         AND line_exists( lt_comp[ name = 'LOW' ] )  AND line_exists( lt_comp[ name = 'HIGH' ] ) ).
      RAISE EXCEPTION TYPE cx_sy_create_data_error.
    ENDIF.
    " 숫자 타입은 ABAP SQL 타입 리터럴(DEC`1.5`, INT4`-5` ...) 로 써야 함 (소수 리터럴 1.5 는 파싱 오류)
    DATA(lv_prefix) = SWITCH string( lt_comp[ name = 'LOW' ]-type->type_kind
      WHEN cl_abap_typedescr=>typekind_int OR cl_abap_typedescr=>typekind_int1
        OR cl_abap_typedescr=>typekind_int2       THEN `INT4`
      WHEN cl_abap_typedescr=>typekind_int8       THEN `INT8`
      WHEN cl_abap_typedescr=>typekind_packed     THEN `DEC`
      WHEN cl_abap_typedescr=>typekind_float      THEN `FLTP`
      WHEN cl_abap_typedescr=>typekind_decfloat16 THEN `D16N`
      WHEN cl_abap_typedescr=>typekind_decfloat34 THEN `D34N` ).

    DATA(lv_field) = to_upper( condense( val = CONV string( iv_field ) del = ` ` ) ).
    DATA: lt_incl TYPE string_table,
          lt_excl TYPE string_table.

    LOOP AT it_range ASSIGNING FIELD-SYMBOL(<ls_line>).
      ASSIGN COMPONENT 'SIGN'   OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_sign>).
      ASSIGN COMPONENT 'OPTION' OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_option>).
      ASSIGN COMPONENT 'LOW'    OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_low>).
      ASSIGN COMPONENT 'HIGH'   OF STRUCTURE <ls_line> TO FIELD-SYMBOL(<lv_high>).
      DATA(lv_cond) = line_condition( iv_field = lv_field iv_option = <lv_option>
                                      iv_low = <lv_low> iv_high = <lv_high> iv_prefix = lv_prefix ).
      IF <lv_sign> = 'E'.
        APPEND lv_cond TO lt_excl.
      ELSE.
        APPEND lv_cond TO lt_incl.
      ENDIF.
    ENDLOOP.

    " SELECT-OPTIONS 의미: (I1 OR I2 ...) AND NOT (E1 OR E2 ...)
    DATA(lv_incl) = concat_lines_of( table = lt_incl sep = ` OR ` ).
    DATA(lv_excl) = concat_lines_of( table = lt_excl sep = ` OR ` ).
    rv_where = COND #(
      WHEN lv_incl IS NOT INITIAL AND lv_excl IS NOT INITIAL THEN |( ( { lv_incl } ) AND NOT ( { lv_excl } ) )|
      WHEN lv_incl IS NOT INITIAL                            THEN |( { lv_incl } )|
      ELSE                                                        |NOT ( { lv_excl } )| ).
  ENDMETHOD.

  METHOD combine.
    DATA lt_parts TYPE string_table.
    LOOP AT it_ranges INTO DATA(ls_range).
      ASSIGN ls_range-range->* TO FIELD-SYMBOL(<lt_range>).
      DATA(lv_part) = convert( iv_field = ls_range-field it_range = <lt_range> ).
      IF lv_part IS NOT INITIAL.
        APPEND lv_part TO lt_parts.
      ENDIF.
    ENDLOOP.
    rv_where = concat_lines_of( table = lt_parts sep = ` AND ` ).
  ENDMETHOD.

  METHOD line_condition.
    CASE iv_option.
      WHEN 'EQ' OR 'NE' OR 'GT' OR 'GE' OR 'LT' OR 'LE'.
        rv_cond = |{ iv_field } { iv_option } { literal( iv_value = iv_low iv_prefix = iv_prefix ) }|.
      WHEN 'BT'.
        rv_cond = |{ iv_field } BETWEEN { literal( iv_value = iv_low iv_prefix = iv_prefix ) }| &&
                  | AND { literal( iv_value = iv_high iv_prefix = iv_prefix ) }|.
      WHEN 'NB'.
        rv_cond = |{ iv_field } NOT BETWEEN { literal( iv_value = iv_low iv_prefix = iv_prefix ) }| &&
                  | AND { literal( iv_value = iv_high iv_prefix = iv_prefix ) }|.
      WHEN 'CP' OR 'NP'.
        DATA(lv_not) = COND string( WHEN iv_option = 'NP' THEN `NOT ` ).
        rv_cond = |{ iv_field } { lv_not }LIKE { like_pattern( iv_low ) } ESCAPE '#'|.
      WHEN OTHERS.
        rv_cond = |{ iv_field } = { literal( iv_value = iv_low iv_prefix = iv_prefix ) }|.
    ENDCASE.
  ENDMETHOD.

  METHOD literal.
    IF iv_prefix IS INITIAL.
      rv_lit = cl_abap_dyn_prg=>quote( CONV string( iv_value ) ).  " '...' + 내부 ' 이중화
    ELSE.
      rv_lit = |{ iv_prefix }`{ iv_value }`|.                       " 예: DEC`-5.000`
    ENDIF.
  ENDMETHOD.

  METHOD like_pattern.
    " ABAP CP 패턴(* + #) → SQL LIKE(% _ , ESCAPE '#')
    DATA(lv_in) = CONV string( iv_value ).
    DATA(lv_out) = ``.
    DATA(lv_len) = strlen( lv_in ).
    DATA(lv_i) = 0.
    WHILE lv_i < lv_len.
      DATA(lv_c) = substring( val = lv_in off = lv_i len = 1 ).
      CASE lv_c.
        WHEN '#'.                                   " CP 이스케이프: 다음 글자를 그대로
          lv_i += 1.
          IF lv_i < lv_len.
            DATA(lv_n) = substring( val = lv_in off = lv_i len = 1 ).
            lv_out &&= COND string( WHEN lv_n CA '%_#' THEN |#{ lv_n }| ELSE lv_n ).
          ENDIF.
        WHEN '*'. lv_out &&= `%`.
        WHEN '+'. lv_out &&= `_`.
        WHEN '%' OR '_'. lv_out &&= |#{ lv_c }|.    " SQL 와일드카드 문자는 이스케이프
        WHEN OTHERS. lv_out &&= lv_c.
      ENDCASE.
      lv_i += 1.
    ENDWHILE.
    rv_pat = cl_abap_dyn_prg=>quote( lv_out ).
  ENDMETHOD.
ENDCLASS.
