"! <p class="shorttext synchronized">Generic custom entity query (RTTS + dynamic SQL)</p>
"! 커스텀 엔티티 쿼리 요청(IF_RAP_QUERY_REQUEST)을 OData 쿼리 옵션과 같은 의미로 범용 처리한다.
"! <ul>
"! <li>$filter  : get_as_sql_string( ) → 동적 WHERE. 값 매퍼(ZIF_CIH_CE_VALUE_MAPPER)를 주면 get_as_tree( ) 로 직접 만들고
"!                값은 RTTC 동적 구조(@&lt;LS_PARAMS&gt;-Vn) 호스트 변수로 바인딩</li>
"! <li>$search  : 문자형 요소 전체(또는 지정 요소)에 대한 UPPER( ) LIKE OR 조건</li>
"! <li>$orderby : get_sort_elements( ) → 동적 ORDER BY</li>
"! <li>$top/$skip : get_paging( ) → UP TO n ROWS / OFFSET</li>
"! <li>$count / $inlinecount : 같은 WHERE 로 COUNT(*)</li>
"! <li>$select  : get_requested_elements( ) → 동적 SELECT 목록</li>
"! <li>$apply groupby/aggregate : get_aggregation( ) → GROUP BY + 집계식</li>
"! </ul>
"! 요소 이름은 RTTS(엔티티 행 타입의 컴포넌트)로 검증한 뒤에만 SQL 에 넣는다.
"! 데이터 소스: 내부 테이블(select_from_itab) 또는 같은 요소 이름을 가진 DB 테이블/CDS 엔티티(select_from_db).
CLASS zcl_cih_ce_query_helper DEFINITION
  PUBLIC
  FINAL
  CREATE PRIVATE.

  PUBLIC SECTION.
    TYPES:
      BEGIN OF ty_sql,
        select     TYPE string,
        where      TYPE string,
        group_by   TYPE string,
        order_by   TYPE string,
        offset     TYPE int8,
        "! 0 = 제한 없음
        max_rows   TYPE int8,
        "! $top=0 처럼 데이터를 한 건도 돌려주지 않아야 하는 경우
        no_rows    TYPE abap_bool,
        is_grouped TYPE abap_bool,
        "! WHERE 의 @&lt;LS_PARAMS&gt;-Vn 이 가리키는 값 구조 (트리 방식일 때만)
        params     TYPE REF TO data,
      END OF ty_sql.

    "! 전체 데이터를 담은 내부 테이블에 요청 옵션을 적용해 response 를 채운다.
    "! @parameter it_data            | 필터 전 전체 데이터 (행 타입 = 커스텀 엔티티 타입 권장, string 컴포넌트 불가)
    "! @parameter it_search_elements | $search 대상 요소 (비우면 문자형(C) 요소 전체)
    "! @parameter io_mapper          | $filter 값 변환 훅 (주면 필터 트리 방식)
    CLASS-METHODS select_from_itab
      IMPORTING io_request         TYPE REF TO if_rap_query_request
                io_response        TYPE REF TO if_rap_query_response
                it_data            TYPE ANY TABLE
                it_search_elements TYPE string_table OPTIONAL
                io_mapper          TYPE REF TO zif_cih_ce_value_mapper OPTIONAL
      RAISING   cx_rap_query_provider.

    "! DB 테이블/CDS 엔티티를 직접 동적 SELECT 한다 (요소 이름이 커스텀 엔티티와 같아야 함).
    "! @parameter iv_source | DB 테이블 또는 CDS 엔티티 이름
    CLASS-METHODS select_from_db
      IMPORTING io_request         TYPE REF TO if_rap_query_request
                io_response        TYPE REF TO if_rap_query_response
                iv_source          TYPE csequence
                it_search_elements TYPE string_table OPTIONAL
                io_mapper          TYPE REF TO zif_cih_ce_value_mapper OPTIONAL
      RAISING   cx_rap_query_provider.

    "! 요청을 동적 SQL 조각으로 변환 (요청의 모든 get_* 를 호출하므로 "not fully implemented" 오류가 나지 않음)
    CLASS-METHODS build_sql
      IMPORTING io_request         TYPE REF TO if_rap_query_request
                io_line            TYPE REF TO cl_abap_structdescr
                it_search_elements TYPE string_table OPTIONAL
                io_mapper          TYPE REF TO zif_cih_ce_value_mapper OPTIONAL
      RETURNING VALUE(rs_sql)      TYPE ty_sql
      RAISING   cx_rap_query_provider.

  PRIVATE SECTION.
    TYPES:
      BEGIN OF ty_param,
        name  TYPE string,
        value TYPE REF TO data,
      END OF ty_param,
      tt_params TYPE STANDARD TABLE OF ty_param WITH EMPTY KEY.

    CLASS-METHODS filter_node_to_sql
      IMPORTING io_node   TYPE REF TO if_rap_query_filter_tree_node
                io_line   TYPE REF TO cl_abap_structdescr
                io_mapper TYPE REF TO zif_cih_ce_value_mapper
      EXPORTING ev_sql    TYPE string
      CHANGING  ct_params TYPE tt_params
      RAISING   cx_rap_query_provider.

    CLASS-METHODS identifier_name
      IMPORTING io_node        TYPE REF TO if_rap_query_filter_tree_node
                io_line        TYPE REF TO cl_abap_structdescr
      RETURNING VALUE(rv_name) TYPE string
      RAISING   cx_rap_query_provider.

    "! CP 패턴(* + #) → LIKE 패턴(% _ #), CL_SADL_SQL_STATEMENT->map_pattern 과 같은 규칙
    CLASS-METHODS cp_to_like
      IMPORTING iv_pattern          TYPE string
      EXPORTING ev_like             TYPE string
                ev_case_insensitive TYPE abap_bool.

    CLASS-METHODS execute
      IMPORTING io_request         TYPE REF TO if_rap_query_request
                io_response        TYPE REF TO if_rap_query_response
                io_line            TYPE REF TO cl_abap_structdescr
                iv_from            TYPE string
                it_search_elements TYPE string_table OPTIONAL
                it_data            TYPE ANY TABLE OPTIONAL
                io_mapper          TYPE REF TO zif_cih_ce_value_mapper OPTIONAL
      RAISING   cx_rap_query_provider.

    CLASS-METHODS check_element
      IMPORTING io_line        TYPE REF TO cl_abap_structdescr
                iv_name        TYPE csequence
      RETURNING VALUE(rv_name) TYPE string
      RAISING   cx_rap_query_provider.

    CLASS-METHODS build_search
      IMPORTING io_line            TYPE REF TO cl_abap_structdescr
                iv_search          TYPE string
                it_search_elements TYPE string_table
      RETURNING VALUE(rv_cond)     TYPE string
      RAISING   cx_rap_query_provider.
ENDCLASS.


CLASS zcl_cih_ce_query_helper IMPLEMENTATION.

  METHOD select_from_itab.
    " 행 타입은 넘어온 내부 테이블에서 RTTS 로 얻는다
    DATA(lo_table) = CAST cl_abap_tabledescr( cl_abap_typedescr=>describe_by_data( it_data ) ).
    DATA(lo_line)  = CAST cl_abap_structdescr( lo_table->get_table_line_type( ) ).

    " 동적 FROM 에 호스트 변수로 내부 테이블 지정 (제네릭 파라미터는 동적 FROM 에서만 가능)
    execute( io_request         = io_request
             io_response        = io_response
             io_line            = lo_line
             iv_from            = `@IT_DATA AS SRC`
             it_search_elements = it_search_elements
             it_data            = it_data
             io_mapper          = io_mapper ).
  ENDMETHOD.


  METHOD select_from_db.
    " 결과 행 타입 = 커스텀 엔티티 자체의 구조 (CDS 엔티티 이름으로 RTTS)
    DATA(lv_entity) = to_upper( io_request->get_entity_id( ) ).
    cl_abap_typedescr=>describe_by_name( EXPORTING  p_name         = lv_entity
                                         RECEIVING  p_descr_ref    = DATA(lo_descr)
                                         EXCEPTIONS type_not_found = 1
                                                    OTHERS         = 2 ).
    IF sy-subrc <> 0.
      RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = |Entity type { lv_entity } not found| ).
    ENDIF.

    execute( io_request         = io_request
             io_response        = io_response
             io_line            = CAST cl_abap_structdescr( lo_descr )
             iv_from            = to_upper( iv_source )
             it_search_elements = it_search_elements
             io_mapper          = io_mapper ).
  ENDMETHOD.


  METHOD execute.
    DATA(ls_sql) = build_sql( io_request         = io_request
                              io_line            = io_line
                              it_search_elements = it_search_elements
                              io_mapper          = io_mapper ).

    " 트리 방식 WHERE 는 @<LS_PARAMS>-Vn 으로 값을 참조 → 동적 SQL 이 이 필드 심볼을 이름으로 찾는다
    FIELD-SYMBOLS <ls_params> TYPE any.
    IF ls_sql-params IS BOUND.
      ASSIGN ls_sql-params->* TO <ls_params>.
    ENDIF.

    " 결과 테이블을 엔티티 행 타입으로 동적 생성 (RTTC)
    DATA lr_result TYPE REF TO data.
    DATA(lo_result_type) = cl_abap_tabledescr=>get( p_line_type  = io_line
                                                    p_table_kind = cl_abap_tabledescr=>tablekind_std ).
    CREATE DATA lr_result TYPE HANDLE lo_result_type.
    ASSIGN lr_result->* TO FIELD-SYMBOL(<lt_result>).

    TRY.
        IF io_request->is_data_requested( ).
          IF ls_sql-no_rows = abap_false.
            SELECT (ls_sql-select)
              FROM (iv_from)
              WHERE (ls_sql-where)
              GROUP BY (ls_sql-group_by)
              ORDER BY (ls_sql-order_by)
              INTO CORRESPONDING FIELDS OF TABLE @<lt_result>
              UP TO @ls_sql-max_rows ROWS
              OFFSET @ls_sql-offset.
          ENDIF.
          io_response->set_data( <lt_result> ).
        ENDIF.

        IF io_request->is_total_numb_of_rec_requested( ).
          DATA lv_count TYPE int8.
          IF ls_sql-is_grouped = abap_true.
            " 그룹 수 = 페이징 없이 GROUP BY 결과 건수
            DATA lr_groups TYPE REF TO data.
            CREATE DATA lr_groups TYPE HANDLE lo_result_type.
            ASSIGN lr_groups->* TO FIELD-SYMBOL(<lt_groups>).
            SELECT (ls_sql-group_by)
              FROM (iv_from)
              WHERE (ls_sql-where)
              GROUP BY (ls_sql-group_by)
              INTO CORRESPONDING FIELDS OF TABLE @<lt_groups>.
            lv_count = lines( <lt_groups> ).
          ELSE.
            SELECT COUNT(*)
              FROM (iv_from)
              WHERE (ls_sql-where)
              INTO @lv_count.
          ENDIF.
          io_response->set_total_number_of_records( lv_count ).
        ENDIF.

      CATCH cx_sy_dynamic_osql_error cx_sy_open_sql_data_error INTO DATA(lx_sql).
        RAISE EXCEPTION NEW zcx_cih_ce_query( previous = lx_sql ).
    ENDTRY.
  ENDMETHOD.


  METHOD build_sql.
    DATA lt_conditions TYPE string_table.

    " ---- $filter -----------------------------------------------------------
    DATA lv_filter TYPE string.
    IF io_mapper IS NOT BOUND.
      " 요소 이름(대문자) 기준 ABAP SQL 조건식. 값은 프레임워크가 리터럴로 이스케이프한다.
      lv_filter = io_request->get_filter( )->get_as_sql_string( ).
    ELSE.
      " 필터 트리를 직접 SQL 로: 값마다 매퍼 호출, 값은 호스트 변수 구조로 바인딩
      DATA(lo_tree) = io_request->get_filter( )->get_as_tree( ).
      IF lo_tree IS BOUND.
        DATA lt_params TYPE tt_params.
        filter_node_to_sql( EXPORTING io_node   = lo_tree->get_root_node( )
                                      io_line   = io_line
                                      io_mapper = io_mapper
                            IMPORTING ev_sql    = lv_filter
                            CHANGING  ct_params = lt_params ).
        IF lt_params IS NOT INITIAL.
          DATA(lo_params_type) = cl_abap_structdescr=>get(
                                   VALUE #( FOR ls_par IN lt_params
                                            ( name = ls_par-name
                                              type = CAST cl_abap_datadescr( cl_abap_typedescr=>describe_by_data_ref( ls_par-value ) ) ) ) ).
          CREATE DATA rs_sql-params TYPE HANDLE lo_params_type.
          ASSIGN rs_sql-params->* TO FIELD-SYMBOL(<ls_params>).
          LOOP AT lt_params INTO DATA(ls_param).
            ASSIGN COMPONENT ls_param-name OF STRUCTURE <ls_params> TO FIELD-SYMBOL(<lv_param>).
            <lv_param> = ls_param-value->*.
          ENDLOOP.
        ENDIF.
      ENDIF.
    ENDIF.
    IF lv_filter IS NOT INITIAL.
      APPEND |( { lv_filter } )| TO lt_conditions.
    ENDIF.

    " ---- $search -----------------------------------------------------------
    DATA(lv_search) = io_request->get_search_expression( ).
    IF lv_search IS NOT INITIAL.
      DATA(lv_search_cond) = build_search( io_line            = io_line
                                           iv_search          = lv_search
                                           it_search_elements = it_search_elements ).
      IF lv_search_cond IS NOT INITIAL.
        APPEND lv_search_cond TO lt_conditions.
      ENDIF.
    ENDIF.
    rs_sql-where = concat_lines_of( table = lt_conditions sep = ` AND ` ).

    " ---- $apply (groupby / aggregate) -------------------------------------
    DATA lt_select   TYPE string_table.
    DATA lt_group_by TYPE string_table.
    DATA(lo_aggregation) = io_request->get_aggregation( ).
    IF lo_aggregation IS BOUND.
      LOOP AT lo_aggregation->get_grouped_elements( ) INTO DATA(lv_group).
        DATA(lv_group_name) = check_element( io_line = io_line iv_name = lv_group ).
        APPEND lv_group_name TO lt_group_by.
        APPEND lv_group_name TO lt_select.
      ENDLOOP.
      LOOP AT lo_aggregation->get_aggregated_elements( ) INTO DATA(ls_agg).
        DATA(lv_result) = check_element( io_line = io_line iv_name = ls_agg-result_element ).
        DATA(lv_input)  = COND string( WHEN ls_agg-input_element = if_rap_query_aggregation=>co_count_all_identifier
                                       THEN `*`
                                       ELSE check_element( io_line = io_line iv_name = ls_agg-input_element ) ).
        APPEND SWITCH string( to_upper( ls_agg-aggregation_method )
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-count          THEN |COUNT( { lv_input } )|
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-count_distinct THEN |COUNT( DISTINCT { lv_input } )|
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-sum            THEN |SUM( { lv_input } )|
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-minimum        THEN |MIN( { lv_input } )|
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-maximum        THEN |MAX( { lv_input } )|
                 WHEN if_rap_query_aggregation=>co_standard_aggregation_method-average        THEN |AVG( { lv_input } )|
                 ELSE THROW zcx_cih_ce_query( iv_text = |Aggregation { ls_agg-aggregation_method } not supported| ) )
               && | AS { lv_result }| TO lt_select.
      ENDLOOP.
    ENDIF.
    rs_sql-is_grouped = xsdbool( lt_group_by IS NOT INITIAL OR lt_select IS NOT INITIAL ).
    rs_sql-group_by   = concat_lines_of( table = lt_group_by sep = `, ` ).

    " ---- $select -----------------------------------------------------------
    IF rs_sql-is_grouped = abap_false.
      LOOP AT io_request->get_requested_elements( ) INTO DATA(lv_requested).
        APPEND check_element( io_line = io_line iv_name = lv_requested ) TO lt_select.
      ENDLOOP.
    ENDIF.
    SORT lt_select.
    DELETE ADJACENT DUPLICATES FROM lt_select.
    rs_sql-select = COND #( WHEN lt_select IS INITIAL THEN `*`
                            ELSE concat_lines_of( table = lt_select sep = `, ` ) ).

    " ---- $orderby ----------------------------------------------------------
    DATA lt_order TYPE string_table.
    LOOP AT io_request->get_sort_elements( ) INTO DATA(ls_sort).
      APPEND check_element( io_line = io_line iv_name = ls_sort-element_name )
             && COND #( WHEN ls_sort-descending = abap_true THEN ` DESCENDING` ELSE ` ASCENDING` ) TO lt_order.
    ENDLOOP.

    " ---- $top / $skip ------------------------------------------------------
    DATA(lo_paging) = io_request->get_paging( ).
    rs_sql-offset = lo_paging->get_offset( ).
    DATA(lv_page_size) = lo_paging->get_page_size( ).
    IF lv_page_size = if_rap_query_paging=>page_size_unlimited.
      rs_sql-max_rows = 0.                      " UP TO 0 ROWS = 제한 없음
    ELSEIF lv_page_size = 0.
      rs_sql-no_rows = abap_true.               " $top=0
    ELSE.
      rs_sql-max_rows = lv_page_size.
    ENDIF.

    " OFFSET 은 ORDER BY 가 필수 → 정렬 요청이 없으면 결정적 순서를 위해 기본 정렬 보충
    IF lt_order IS INITIAL.
      IF rs_sql-is_grouped = abap_true.
        lt_order = COND #( WHEN lt_group_by IS NOT INITIAL THEN lt_group_by ).
      ELSE.
        " 정렬 가능한 첫 컴포넌트들(문자/숫자/날짜, 키가 앞에 오는 엔티티 구조 순서)
        LOOP AT io_line->components INTO DATA(ls_comp).
          IF ls_comp-type_kind <> cl_abap_typedescr=>typekind_string
             AND ls_comp-type_kind <> cl_abap_typedescr=>typekind_xstring.
            APPEND ls_comp-name TO lt_order.
          ENDIF.
        ENDLOOP.
      ENDIF.
    ENDIF.
    rs_sql-order_by = concat_lines_of( table = lt_order sep = `, ` ).
  ENDMETHOD.


  METHOD build_search.
    " 검색어: 따옴표 제거, 대소문자 무시, LIKE 특수문자 이스케이프(#), * → % 와일드카드
    DATA(lv_raw) = to_upper( condense( replace( val = iv_search sub = `"` with = `` occ = 0 ) ) ).
    DATA(lv_term) = replace( val = lv_raw  sub = `#` with = `##` occ = 0 ).
    lv_term       = replace( val = lv_term sub = `%` with = `#%` occ = 0 ).
    lv_term       = replace( val = lv_term sub = `_` with = `#_` occ = 0 ).
    lv_term       = replace( val = lv_term sub = `*` with = `%` occ = 0 ).
    " 실제로 일치해야 하는 문자 수(와일드카드 제외)
    DATA(lv_min_len) = strlen( replace( val = lv_raw sub = `*` with = `` occ = 0 ) ).
    " LIKE 리터럴 패턴은 '필드 길이 + 2' 를 넘으면 런타임 오류 → 이스케이프로 길어진 만큼 CAST 로 넓힌다
    DATA(lv_pattern_len) = strlen( lv_term ) + 2.
    lv_term = cl_abap_dyn_prg=>escape_quotes( lv_term ).

    " 대상 요소: 지정값(검증) 또는 문자형(C) 컴포넌트 전체
    DATA lt_names TYPE string_table.
    IF it_search_elements IS NOT INITIAL.
      LOOP AT it_search_elements INTO DATA(lv_elem).
        APPEND check_element( io_line = io_line iv_name = lv_elem ) TO lt_names.
      ENDLOOP.
    ELSE.
      LOOP AT io_line->components INTO DATA(ls_c) WHERE type_kind = cl_abap_typedescr=>typekind_char.
        APPEND ls_c-name TO lt_names.
      ENDLOOP.
    ENDIF.

    DATA lt_conds TYPE string_table.
    LOOP AT lt_names INTO DATA(lv_name).
      DATA(ls_comp) = io_line->components[ name = lv_name ].
      DATA(lv_field_len) = COND i( WHEN ls_comp-type_kind = cl_abap_typedescr=>typekind_char
                                   THEN ls_comp-length / cl_abap_char_utilities=>charsize
                                   ELSE 0 ).
      IF lv_field_len > 0 AND lv_field_len < lv_min_len.
        CONTINUE.                     " 검색어보다 짧은 필드는 일치할 수 없음
      ENDIF.
      DATA(lv_operand) = COND string( WHEN lv_field_len > 0 AND lv_pattern_len > lv_field_len + 2
                                      THEN |UPPER( CAST( { lv_name } AS CHAR( { lv_pattern_len } ) ) )|
                                      ELSE |UPPER( { lv_name } )| ).
      APPEND |{ lv_operand } LIKE '%{ lv_term }%' ESCAPE '#'| TO lt_conds.
    ENDLOOP.

    " 대상 필드가 하나도 없으면 결과 0건
    rv_cond = COND #( WHEN lt_conds IS INITIAL THEN `1 = 0`
                      ELSE `( ` && concat_lines_of( table = lt_conds sep = ` OR ` ) && ` )` ).
  ENDMETHOD.


  METHOD filter_node_to_sql.
    FIELD-SYMBOLS <lv_raw> TYPE any.
    FIELD-SYMBOLS <lv_val> TYPE any.
    DATA lv_part  TYPE string.
    DATA lt_parts TYPE string_table.
    DATA lr_val   TYPE REF TO data.

    CLEAR ev_sql.
    DATA(lv_type) = io_node->get_type( ).
    CASE lv_type.

      WHEN if_rap_query_filter_tree_types=>node_types-logical_and
        OR if_rap_query_filter_tree_types=>node_types-logical_or.
        LOOP AT io_node->get_children( ) INTO DATA(lo_child).
          filter_node_to_sql( EXPORTING io_node   = lo_child
                                        io_line   = io_line
                                        io_mapper = io_mapper
                              IMPORTING ev_sql    = lv_part
                              CHANGING  ct_params = ct_params ).
          APPEND lv_part TO lt_parts.
        ENDLOOP.
        ev_sql = `( ` && concat_lines_of( table = lt_parts
                                          sep   = COND #( WHEN lv_type = if_rap_query_filter_tree_types=>node_types-logical_and
                                                          THEN ` AND ` ELSE ` OR ` ) ) && ` )`.

      WHEN if_rap_query_filter_tree_types=>node_types-logical_not.
        DATA(lt_single) = io_node->get_children( ).
        filter_node_to_sql( EXPORTING io_node   = lt_single[ 1 ]
                                      io_line   = io_line
                                      io_mapper = io_mapper
                            IMPORTING ev_sql    = lv_part
                            CHANGING  ct_params = ct_params ).
        ev_sql = |NOT ( { lv_part } )|.

      WHEN if_rap_query_filter_tree_types=>node_types-is_null.
        lt_single = io_node->get_children( ).
        ev_sql = |{ identifier_name( io_node = lt_single[ 1 ] io_line = io_line ) } IS NULL|.

      WHEN if_rap_query_filter_tree_types=>node_types-equals
        OR if_rap_query_filter_tree_types=>node_types-less_than
        OR if_rap_query_filter_tree_types=>node_types-greater_than
        OR if_rap_query_filter_tree_types=>node_types-matches_pattern.
        DATA(lt_operands) = io_node->get_children( ).
        DATA(lo_left)  = lt_operands[ 1 ].
        DATA(lo_right) = lt_operands[ 2 ].
        DATA(lv_op) = SWITCH string( lv_type
                        WHEN if_rap_query_filter_tree_types=>node_types-equals       THEN zif_cih_ce_value_mapper=>co_operator-equals
                        WHEN if_rap_query_filter_tree_types=>node_types-less_than    THEN zif_cih_ce_value_mapper=>co_operator-less_than
                        WHEN if_rap_query_filter_tree_types=>node_types-greater_than THEN zif_cih_ce_value_mapper=>co_operator-greater_than
                        ELSE zif_cih_ce_value_mapper=>co_operator-matches_pattern ).

        " 값 op 요소 → 요소 op' 값 (자식 순서는 보장되지 않음)
        IF lo_left->get_type( ) = if_rap_query_filter_tree_types=>node_types-value
           AND lo_right->get_type( ) = if_rap_query_filter_tree_types=>node_types-identifier
           AND lv_type <> if_rap_query_filter_tree_types=>node_types-matches_pattern.
          DATA(lo_swap) = lo_left.
          lo_left  = lo_right.
          lo_right = lo_swap.
          lv_op = SWITCH #( lv_op WHEN zif_cih_ce_value_mapper=>co_operator-less_than    THEN zif_cih_ce_value_mapper=>co_operator-greater_than
                                  WHEN zif_cih_ce_value_mapper=>co_operator-greater_than THEN zif_cih_ce_value_mapper=>co_operator-less_than
                                  ELSE lv_op ).
        ENDIF.

        DATA(lv_elem) = identifier_name( io_node = lo_left io_line = io_line ).
        DATA(lv_sql_op) = SWITCH string( lv_op WHEN zif_cih_ce_value_mapper=>co_operator-equals    THEN `=`
                                               WHEN zif_cih_ce_value_mapper=>co_operator-less_than THEN `<`
                                               ELSE `>` ).

        " 요소 op 요소
        IF lo_right->get_type( ) = if_rap_query_filter_tree_types=>node_types-identifier.
          ev_sql = |{ lv_elem } { lv_sql_op } { identifier_name( io_node = lo_right io_line = io_line ) }|.
          RETURN.
        ENDIF.
        IF lo_right->get_type( ) <> if_rap_query_filter_tree_types=>node_types-value.
          RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = |Unsupported filter operand for { lv_elem }| ).
        ENDIF.

        DATA(lr_raw) = lo_right->get_value( ).
        ASSIGN lr_raw->* TO <lv_raw>.

        IF lv_type = if_rap_query_filter_tree_types=>node_types-matches_pattern.
          " 패턴: 매퍼는 CP 패턴 문자열을 받는다
          DATA(lv_cp) = CONV string( <lv_raw> ).
          IF io_mapper IS BOUND.
            io_mapper->map_filter_value( EXPORTING iv_element  = lv_elem
                                                   iv_operator = lv_op
                                         CHANGING  cv_value    = lv_cp ).
          ENDIF.
          cp_to_like( EXPORTING iv_pattern          = lv_cp
                      IMPORTING ev_like             = DATA(lv_like)
                                ev_case_insensitive = DATA(lv_ci) ).
          " CP 는 대소문자 무시 (managed 쿼리와 같은 동작)
          DATA(lv_operand) = COND string( WHEN lv_ci = abap_true THEN |UPPER( { lv_elem } )| ELSE lv_elem ).
          IF lv_ci = abap_true.
            lv_like = to_upper( lv_like ).
          ENDIF.
          " LIKE 패턴은 '필드 길이 + 2' 이하여야 함 → 넘으면 CAST 로 넓힌다
          DATA(ls_comp) = io_line->components[ name = lv_elem ].
          IF ls_comp-type_kind = cl_abap_typedescr=>typekind_char
             AND strlen( lv_like ) > ls_comp-length / cl_abap_char_utilities=>charsize + 2.
            lv_operand = COND #( WHEN lv_ci = abap_true
                                 THEN |UPPER( CAST( { lv_elem } AS CHAR( { strlen( lv_like ) } ) ) )|
                                 ELSE |CAST( { lv_elem } AS CHAR( { strlen( lv_like ) } ) )| ).
          ENDIF.
          lr_val = NEW string( lv_like ).
          APPEND VALUE #( name = |V{ lines( ct_params ) + 1 }| value = lr_val ) TO ct_params.
          ev_sql = |{ lv_operand } LIKE @<LS_PARAMS>-V{ lines( ct_params ) } ESCAPE '#'|.
        ELSE.
          " 값: 요소 타입(RTTS)으로 변환한 뒤 매퍼 적용
          io_line->get_component_type( EXPORTING  p_name                 = lv_elem
                                       RECEIVING  p_descr_ref            = DATA(lo_elem_type)
                                       EXCEPTIONS component_not_found    = 1
                                                  unsupported_input_type = 2
                                                  OTHERS                 = 3 ).
          IF sy-subrc <> 0.
            RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = |No type for element { lv_elem }| ).
          ENDIF.
          CREATE DATA lr_val TYPE HANDLE lo_elem_type.
          ASSIGN lr_val->* TO <lv_val>.
          <lv_val> = <lv_raw>.
          IF io_mapper IS BOUND.
            io_mapper->map_filter_value( EXPORTING iv_element  = lv_elem
                                                   iv_operator = lv_op
                                         CHANGING  cv_value    = <lv_val> ).
          ENDIF.
          APPEND VALUE #( name = |V{ lines( ct_params ) + 1 }| value = lr_val ) TO ct_params.
          ev_sql = |{ lv_elem } { lv_sql_op } @<LS_PARAMS>-V{ lines( ct_params ) }|.
        ENDIF.

      WHEN OTHERS.
        " 노드 종류는 앞으로 늘어날 수 있음 (인터페이스 설명) → 모르는 종류는 거부
        RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = `Unsupported filter node type` ).
    ENDCASE.
  ENDMETHOD.


  METHOD identifier_name.
    IF io_node->get_type( ) <> if_rap_query_filter_tree_types=>node_types-identifier.
      RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = `Filter operand is not an element` ).
    ENDIF.
    DATA(lr_name) = io_node->get_value( ).
    ASSIGN lr_name->* TO FIELD-SYMBOL(<lv_name>).
    rv_name = check_element( io_line = io_line iv_name = CONV string( <lv_name> ) ).
  ENDMETHOD.


  METHOD cp_to_like.
    CLEAR: ev_like, ev_case_insensitive.
    DATA(lv_len) = strlen( iv_pattern ).
    DATA lv_off TYPE i.
    WHILE lv_off < lv_len.
      DATA(lv_c) = substring( val = iv_pattern off = lv_off len = 1 ).
      IF lv_c = `#` AND lv_off + 1 < lv_len.
        " 이스케이프된 문자는 그대로 (LIKE 특수문자면 # 로 이스케이프)
        lv_off += 1.
        lv_c = substring( val = iv_pattern off = lv_off len = 1 ).
        ev_like &&= COND string( WHEN lv_c = `%` OR lv_c = `_` OR lv_c = `#` THEN `#` && lv_c ELSE lv_c ).
      ELSE.
        CASE lv_c.
          WHEN `*`.
            ev_like &&= `%`.
          WHEN `+`.
            ev_like &&= `_`.
          WHEN `%` OR `_`.
            ev_like &&= `#` && lv_c.
          WHEN `#`.                          " 끝의 # = 후행 공백
            ev_like &&= ` `.
          WHEN OTHERS.
            ev_like &&= lv_c.
            IF to_upper( lv_c ) <> to_lower( lv_c ).
              ev_case_insensitive = abap_true.
            ENDIF.
        ENDCASE.
      ENDIF.
      lv_off += 1.
    ENDWHILE.
  ENDMETHOD.


  METHOD check_element.
    " RTTS 컴포넌트 목록에 있는 이름만 SQL 에 사용 (요청 이름은 대소문자 보장 안 됨)
    rv_name = to_upper( iv_name ).
    IF NOT line_exists( io_line->components[ name = rv_name ] ).
      RAISE EXCEPTION NEW zcx_cih_ce_query( iv_text = |Element { iv_name } is not a component of the result type| ).
    ENDIF.
  ENDMETHOD.

ENDCLASS.
