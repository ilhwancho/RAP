CLASS ltc_behv_msg DEFINITION FINAL FOR TESTING DURATION SHORT RISK LEVEL HARMLESS.
  PRIVATE SECTION.
    METHODS split_short          FOR TESTING.
    METHODS split_120            FOR TESTING.
    METHODS split_too_long       FOR TESTING.
    METHODS space_at_boundary    FOR TESTING.
    METHODS word_not_cut         FOR TESTING.
    METHODS long_word_hard_cut   FOR TESTING.
    METHODS text_roundtrip       FOR TESTING.
    METHODS korean_roundtrip     FOR TESTING.
    METHODS severity_and_key     FOR TESTING.
ENDCLASS.

CLASS ltc_behv_msg IMPLEMENTATION.

  METHOD split_short.
    DATA(ls) = zcl_cih_behv_msg=>split( `hello` ).
    cl_abap_unit_assert=>assert_equals( act = ls-v1 exp = 'hello' ).
    cl_abap_unit_assert=>assert_initial( ls-v2 ).
  ENDMETHOD.

  METHOD split_120.
    DATA(ls) = zcl_cih_behv_msg=>split( repeat( val = `x` occ = 120 ) ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v1 ) exp = 50 ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v2 ) exp = 50 ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v3 ) exp = 20 ).
    cl_abap_unit_assert=>assert_initial( ls-v4 ).
  ENDMETHOD.

  METHOD split_too_long.
    DATA(ls) = zcl_cih_behv_msg=>split( repeat( val = `x` occ = 250 ) ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v4 ) exp = 50 ).
    cl_abap_unit_assert=>assert_equals( act = substring( val = ls-v4 off = 49 len = 1 ) exp = `…` ).
  ENDMETHOD.

  METHOD space_at_boundary.
    " 50번째 글자가 공백 → v1 은 49자, 공백은 v2 앞으로
    DATA(lv_text) = |{ repeat( val = `a` occ = 49 ) } { repeat( val = `b` occ = 10 ) }|.
    DATA(ls) = zcl_cih_behv_msg=>split( lv_text ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v1 ) exp = 49 ).
    cl_abap_unit_assert=>assert_equals( act = ls-v2 exp = | { repeat( val = `b` occ = 10 ) }| ).
  ENDMETHOD.

  METHOD word_not_cut.
    " 50자 경계가 단어 중간(recipi|ent) → 앞 공백에서 자른다
    DATA(lv_text) = `Partially sent (6 recipients). Pkg/e004: no recipient`.
    DATA(ls) = zcl_cih_behv_msg=>split( lv_text ).
    cl_abap_unit_assert=>assert_equals( act = ls-v1 exp = 'Partially sent (6 recipients). Pkg/e004: no' ).
    cl_abap_unit_assert=>assert_equals( act = ls-v2 exp = ` recipient` ).
    cl_abap_unit_assert=>assert_equals( act = zcl_cih_behv_msg=>new_message( lv_text )->if_message~get_text( ) exp = lv_text ).
  ENDMETHOD.

  METHOD long_word_hard_cut.
    " 50자 안에 공백이 없으면 50자에서 자른다
    DATA(ls) = zcl_cih_behv_msg=>split( |a { repeat( val = `x` occ = 60 ) }| ).
    cl_abap_unit_assert=>assert_equals( act = ls-v1 exp = 'a' ).
    cl_abap_unit_assert=>assert_equals( act = strlen( ls-v2 ) exp = 50 ).
  ENDMETHOD.

  METHOD text_roundtrip.
    " 최종 화면 텍스트(get_text)가 원문과 같아야 한다 (공백이 경계에 걸려도)
    DATA(lv_text) = |The order { repeat( val = `1` occ = 39 ) } cannot be released because |
                 && |the customer credit limit is exceeded and the delivery block is set. |
                 && |Please contact the credit department.|.
    cl_abap_unit_assert=>assert_true( xsdbool( strlen( lv_text ) > 150 AND strlen( lv_text ) <= 200 ) ).
    DATA(lo) = zcl_cih_behv_msg=>new_message( lv_text ).
    cl_abap_unit_assert=>assert_equals( act = lo->if_message~get_text( ) exp = lv_text ).
  ENDMETHOD.

  METHOD korean_roundtrip.
    DATA(lv_text) = |주문 0000000123 은 고객 신용한도를 초과하여 승인할 수 없습니다. |
                 && |신용 담당 부서에 한도 증액을 요청하거나 주문 금액을 줄인 뒤 다시 시도하십시오. |
                 && |현재 한도와 사용액은 신용관리 화면에서 확인할 수 있습니다.|.
    DATA(lo) = zcl_cih_behv_msg=>new_message( lv_text ).
    cl_abap_unit_assert=>assert_equals( act = lo->if_message~get_text( ) exp = lv_text ).
  ENDMETHOD.

  METHOD severity_and_key.
    DATA(lo) = zcl_cih_behv_msg=>new_message( iv_text = `x` iv_severity = if_abap_behv_message=>severity-warning ).
    cl_abap_unit_assert=>assert_equals( act = lo->m_severity exp = if_abap_behv_message=>severity-warning ).
    cl_abap_unit_assert=>assert_equals( act = lo->if_t100_message~t100key-msgid exp = 'ZCIH_MSG' ).
    cl_abap_unit_assert=>assert_equals( act = lo->if_t100_dyn_msg~msgty exp = 'W' ).
  ENDMETHOD.

ENDCLASS.
