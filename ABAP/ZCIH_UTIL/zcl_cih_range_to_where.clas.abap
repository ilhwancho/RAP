"! 선택 조건 테이블(FIELD/SIGN/OPT/LOW/HIGH) → ABAP SQL 동적 WHERE 문자열 (CL_SHDB_SELTAB 대체, ABAP Cloud 용)
CLASS zcl_cih_range_to_where DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    " 참고용 기본 행 타입. 같은 이름의 컴포넌트(FIELD/SIGN/OPT/LOW/HIGH)만 있으면 다른 구조도 사용 가능
    TYPES: BEGIN OF ty_selection,
             field TYPE string,
             sign  TYPE c LENGTH 1,
             opt   TYPE c LENGTH 2,
             low   TYPE string,
             high  TYPE string,
           END OF ty_selection,
           tt_selection TYPE STANDARD TABLE OF ty_selection WITH EMPTY KEY.

    "! @parameter it_selection | FIELD/SIGN/OPT/LOW/HIGH 컴포넌트를 가진 테이블
    "! @parameter iv_entity    | (선택) 조회 대상 CDS 엔티티/테이블명. 주면 필드 존재 확인 + 필드 타입으로 리터럴 결정
    "! @parameter rv_where     | FIELD 별 (I OR ...) AND NOT (E OR ...) 를 AND 로 결합. 테이블이 비면 빈 문자열
    "! @raising cx_sy_create_data_error | 컴포넌트 누락, 잘못된 필드명, 엔티티에 없는 필드
    "! @raising cx_sy_conversion_error  | LOW/HIGH 를 필드 타입으로 변환할 수 없음
    CLASS-METHODS convert
      IMPORTING it_selection    TYPE ANY TABLE
                iv_entity       TYPE csequence OPTIONAL
      RETURNING VALUE(rv_where) TYPE string
      RAISING   cx_sy_create_data_error
                cx_sy_conversion_error.

  PRIVATE SECTION.
    TYPES: BEGIN OF ty_field_cond,
             field TYPE string,
             incl  TYPE string_table,
             excl  TYPE string_table,
           END OF ty_field_cond,
           tt_field_cond TYPE STANDARD TABLE OF ty_field_cond WITH EMPTY KEY.

    CLASS-METHODS literal
      IMPORTING iv_value      TYPE any
                io_type       TYPE REF TO cl_abap_datadescr
      RETURNING VALUE(rv_lit) TYPE string
      RAISING   cx_sy_conversion_error.
    CLASS-METHODS numeric_prefix
      IMPORTING io_type          TYPE REF TO cl_abap_datadescr
      RETURNING VALUE(rv_prefix) TYPE string.
    CLASS-METHODS like_pattern
      IMPORTING iv_value      TYPE any
      RETURNING VALUE(rv_pat) TYPE string.
ENDCLASS.

CLASS zcl_cih_range_to_where IMPLEMENTATION.
  METHOD convert.
    CHECK it_selection IS NOT INITIAL.

    " RTTS 1: 입력 테이블 행 구조 확인
    DATA(lo_line_type) = CAST cl_abap_tabledescr(
                           cl_abap_typedescr=>describe_by_data( it_selection ) )->get_table_line_type( ).
    IF lo_line_type->kind <> cl_abap_typedescr=>kind_struct.
      RAISE EXCEPTION TYPE cx_sy_create_data_error.
    ENDIF.
    DATA(lt_comp) = CAST cl_abap_structdescr( lo_line_type )->get_components( ).
    LOOP AT VALUE string_table( ( `FIELD` ) ( `SIGN` ) ( `OPT` ) ( `LOW` ) ( `HIGH` ) ) INTO DATA(lv_name).
      IF NOT line_exists( lt_comp[ name = lv_name ] ).
        RAISE EXCEPTION TYPE cx_sy_create_data_error.
      ENDIF.
    ENDLOOP.
    DATA(lo_low_type) = CAST cl_abap_datadescr( lt_comp[ name = `LOW` ]-type ).

    " RTTS 2: 대상 엔티티의 필드 목록 (선택)
    DATA lt_entity_comp TYPE abap_component_tab.
    IF iv_entity IS NOT INITIAL.
      cl_abap_typedescr=>describe_by_name( EXPORTING  p_name         = to_upper( iv_entity )
                                           RECEIVING  p_descr_ref    = DATA(lo_entity)
                                           EXCEPTIONS type_not_found = 1 ).
      IF sy-subrc <> 0 OR lo_entity->kind <> cl_abap_typedescr=>kind_struct.
        RAISE EXCEPTION TYPE cx_sy_create_data_error.
      ENDIF.
      lt_entity_comp = CAST cl_abap_structdescr( lo_entity )->get_components( ).
    ENDIF.

    DATA lt_fields TYPE tt_field_cond.
    LOOP AT it_selection ASSIGNING FIELD-SYMBOL(<ls_sel>).
      ASSIGN COMPONENT `FIELD` OF STRUCTURE <ls_sel> TO FIELD-SYMBOL(<lv_field>).
      ASSIGN COMPONENT `SIGN`  OF STRUCTURE <ls_sel> TO FIELD-SYMBOL(<lv_sign>).
      ASSIGN COMPONENT `OPT`   OF STRUCTURE <ls_sel> TO FIELD-SYMBOL(<lv_opt>).
      ASSIGN COMPONENT `LOW`   OF STRUCTURE <ls_sel> TO FIELD-SYMBOL(<lv_low>).
      ASSIGN COMPONENT `HIGH`  OF STRUCTURE <ls_sel> TO FIELD-SYMBOL(<lv_high>).

      " 필드명은 따옴표 없이 SQL 에 들어가므로 식별자 형식만 허용 (SQL 인젝션 방지)
      DATA(lv_field) = to_upper( condense( val = CONV string( <lv_field> ) del = ` ` ) ).
      IF NOT matches( val = lv_field pcre = `[A-Z_/][A-Z0-9_/]*` ).
        RAISE EXCEPTION TYPE cx_sy_create_data_error.
      ENDIF.

      " 리터럴 타입: 엔티티 필드 타입 > LOW 컴포넌트 타입
      DATA(lo_type) = lo_low_type.
      IF iv_entity IS NOT INITIAL.
        IF NOT line_exists( lt_entity_comp[ name = lv_field ] ).
          RAISE EXCEPTION TYPE cx_sy_create_data_error.
        ENDIF.
        lo_type = lt_entity_comp[ name = lv_field ]-type.
      ENDIF.

      DATA(lv_sql_field) = COND string( WHEN lv_field CA '/' THEN |"{ lv_field }"| ELSE lv_field ).
      DATA(lv_cond) = SWITCH string( <lv_opt>
        WHEN 'EQ' OR 'NE' OR 'GT' OR 'GE' OR 'LT' OR 'LE'
          THEN |{ lv_sql_field } { <lv_opt> } { literal( iv_value = <lv_low> io_type = lo_type ) }|
        WHEN 'BT'
          THEN |{ lv_sql_field } BETWEEN { literal( iv_value = <lv_low> io_type = lo_type ) }| &&
               | AND { literal( iv_value = <lv_high> io_type = lo_type ) }|
        WHEN 'NB'
          THEN |{ lv_sql_field } NOT BETWEEN { literal( iv_value = <lv_low> io_type = lo_type ) }| &&
               | AND { literal( iv_value = <lv_high> io_type = lo_type ) }|
        WHEN 'CP'
          THEN |{ lv_sql_field } LIKE { like_pattern( <lv_low> ) } ESCAPE '#'|
        WHEN 'NP'
          THEN |{ lv_sql_field } NOT LIKE { like_pattern( <lv_low> ) } ESCAPE '#'|
        ELSE |{ lv_sql_field } = { literal( iv_value = <lv_low> io_type = lo_type ) }| ).

      " FIELD 별로 모음 (처음 나온 순서 유지)
      READ TABLE lt_fields WITH KEY field = lv_field ASSIGNING FIELD-SYMBOL(<ls_fc>).
      IF sy-subrc <> 0.
        APPEND VALUE #( field = lv_field ) TO lt_fields ASSIGNING <ls_fc>.
      ENDIF.
      IF <lv_sign> = 'E'.
        APPEND lv_cond TO <ls_fc>-excl.
      ELSE.
        APPEND lv_cond TO <ls_fc>-incl.
      ENDIF.
    ENDLOOP.

    " 필드 내부: (I OR ...) AND NOT (E OR ...), 필드 간: AND
    DATA lt_parts TYPE string_table.
    LOOP AT lt_fields INTO DATA(ls_fc).
      DATA(lv_incl) = concat_lines_of( table = ls_fc-incl sep = ` OR ` ).
      DATA(lv_excl) = concat_lines_of( table = ls_fc-excl sep = ` OR ` ).
      APPEND COND string(
        WHEN lv_incl IS NOT INITIAL AND lv_excl IS NOT INITIAL THEN |( ( { lv_incl } ) AND NOT ( { lv_excl } ) )|
        WHEN lv_incl IS NOT INITIAL                            THEN |( { lv_incl } )|
        ELSE                                                        |NOT ( { lv_excl } )| ) TO lt_parts.
    ENDLOOP.
    rv_where = concat_lines_of( table = lt_parts sep = ` AND ` ).
  ENDMETHOD.

  METHOD literal.
    DATA(lv_prefix) = numeric_prefix( io_type ).
    IF lv_prefix IS INITIAL.
      rv_lit = cl_abap_dyn_prg=>quote( CONV string( iv_value ) ).   " '...' + 내부 ' 이중화
      RETURN.
    ENDIF.
    " 숫자: 필드 타입으로 변환(정규화) 후 ABAP SQL 타입 리터럴로 (소수 리터럴 1.5 는 파싱 오류)
    DATA lr_num TYPE REF TO data.
    CREATE DATA lr_num TYPE HANDLE io_type.
    ASSIGN lr_num->* TO FIELD-SYMBOL(<lv_num>).
    <lv_num> = iv_value.                                            " 변환 불가 → cx_sy_conversion_error
    rv_lit = |{ lv_prefix }`{ <lv_num> }`|.                         " 예: DEC`-5.000`
  ENDMETHOD.

  METHOD numeric_prefix.
    rv_prefix = SWITCH #( io_type->type_kind
      WHEN cl_abap_typedescr=>typekind_int OR cl_abap_typedescr=>typekind_int1
        OR cl_abap_typedescr=>typekind_int2       THEN `INT4`
      WHEN cl_abap_typedescr=>typekind_int8       THEN `INT8`
      WHEN cl_abap_typedescr=>typekind_packed     THEN `DEC`
      WHEN cl_abap_typedescr=>typekind_float      THEN `FLTP`
      WHEN cl_abap_typedescr=>typekind_decfloat16 THEN `D16N`
      WHEN cl_abap_typedescr=>typekind_decfloat34 THEN `D34N` ).
  ENDMETHOD.

  METHOD like_pattern.
    " ABAP CP 패턴(* + #) → SQL LIKE(% _ , ESCAPE '#')
    DATA(lv_in)  = CONV string( iv_value ).
    DATA(lv_out) = ``.
    DATA(lv_len) = strlen( lv_in ).
    DATA(lv_i)   = 0.
    WHILE lv_i < lv_len.
      DATA(lv_c) = substring( val = lv_in off = lv_i len = 1 ).
      CASE lv_c.
        WHEN '#'.                                   " CP 이스케이프: 다음 글자를 그대로
          lv_i += 1.
          IF lv_i < lv_len.
            DATA(lv_n) = substring( val = lv_in off = lv_i len = 1 ).
            lv_out &&= COND string( WHEN lv_n CA '%_#' THEN |#{ lv_n }| ELSE lv_n ).
          ENDIF.
        WHEN '*'.        lv_out &&= `%`.
        WHEN '+'.        lv_out &&= `_`.
        WHEN '%' OR '_'. lv_out &&= |#{ lv_c }|.    " SQL 와일드카드 문자는 이스케이프
        WHEN OTHERS.     lv_out &&= lv_c.
      ENDCASE.
      lv_i += 1.
    ENDWHILE.
    rv_pat = cl_abap_dyn_prg=>quote( lv_out ).
  ENDMETHOD.
ENDCLASS.
