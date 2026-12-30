"! <p class="shorttext synchronized">RAP 메시지: 긴 문자열 하나를 v1~v4 에 나눠 담기</p>
"! 메시지 변수(v1~v4)는 각 50자(SYMSGV)라 new_message_with_text 는 50자에서 잘린다.
"! 이 클래스는 문자열을 50자씩 나눠 v1~v4 에 넣어 최대 200자 메시지를 만든다.
"! (메시지 클래스 텍스트가 &1&2&3&4 여야 이어 붙는다. 기본값 ZCIH_MSG/000)
"! 사용: %msg = zcl_cih_behv_msg=>new_message( iv_text = lv_long_text ).
"! 근거·실측: docs/rap-internals/10-message-length.md
CLASS zcl_cih_behv_msg DEFINITION
  PUBLIC
  FINAL
  CREATE PRIVATE.

  PUBLIC SECTION.
    TYPES:
      BEGIN OF ty_vars,
        v1 TYPE symsgv,
        v2 TYPE symsgv,
        v3 TYPE symsgv,
        v4 TYPE symsgv,
      END OF ty_vars.

    CONSTANTS c_var_length TYPE i VALUE 50.
    CONSTANTS c_max_length TYPE i VALUE 200.
    CONSTANTS c_default_msgid TYPE symsgid VALUE 'ZCIH_MSG'.
    CONSTANTS c_default_msgno TYPE symsgno VALUE '000'.

    "! 문자열을 최대 50자씩 v1~v4 로 나눈다.
    "! - 단어 중간에서 자르지 않는다: 50자 안의 마지막 공백 앞에서 자르고, 공백은 다음 조각 앞에 둔다
    "!   (조각 끝 공백은 메시지 치환 때 사라지지만 앞 공백은 남는다). 50자 안에 공백이 없으면 50자에서 자른다.
    "!   변수 사이에 공백을 넣어 보여 주는 화면이 있어도 단어가 쪼개지지 않게 하기 위함.
    "! - 200자(4조각)에 다 못 담으면 마지막 글자를 '…' 로 바꾼다.
    CLASS-METHODS split
      IMPORTING iv_text        TYPE csequence
      RETURNING VALUE(rs_vars) TYPE ty_vars.

    "! v1~v4 에 나눠 담은 RAP 메시지 (reported-…-%msg 에 그대로 넣는다)
    CLASS-METHODS new_message
      IMPORTING iv_text       TYPE csequence
                iv_severity   TYPE if_abap_behv_message=>t_severity DEFAULT if_abap_behv_message=>severity-error
                iv_msgid      TYPE symsgid DEFAULT c_default_msgid
                iv_msgno      TYPE symsgno DEFAULT c_default_msgno
      RETURNING VALUE(ro_msg) TYPE REF TO if_abap_behv_message.

  PROTECTED SECTION.
  PRIVATE SECTION.
ENDCLASS.


CLASS zcl_cih_behv_msg IMPLEMENTATION.

  METHOD split.
    DATA lt_parts TYPE STANDARD TABLE OF string WITH EMPTY KEY.
    DATA(lv_text) = CONV string( iv_text ).
    DATA(lv_total) = strlen( lv_text ).
    DATA(lv_off) = 0.

    WHILE lv_off < lv_total AND lines( lt_parts ) < 4.
      DATA(lv_len) = nmin( val1 = c_var_length val2 = lv_total - lv_off ).
      " 다음 조각이 있으면 단어 경계에서 자른다: 다음 글자가 공백이 아니면 50자 안의 마지막 공백 앞에서 자름
      IF lv_off + lv_len < lv_total
         AND substring( val = lv_text off = lv_off + lv_len len = 1 ) <> ` `.
        DATA(lv_space) = find( val = substring( val = lv_text off = lv_off len = lv_len ) sub = ` ` occ = -1 ).
        IF lv_space > 0.
          lv_len = lv_space.
        ENDIF.
      ENDIF.
      " 그래도 조각 끝이 공백이면(공백 연속 등) 그 앞에서 잘라 공백을 다음 조각 앞으로 보낸다
      IF lv_off + lv_len < lv_total.
        WHILE lv_len > 1 AND substring( val = lv_text off = lv_off + lv_len - 1 len = 1 ) = ` `.
          lv_len -= 1.
        ENDWHILE.
      ENDIF.
      APPEND substring( val = lv_text off = lv_off len = lv_len ) TO lt_parts.
      lv_off += lv_len.
    ENDWHILE.

    IF lv_off < lv_total.
      " 다 못 담음: 마지막 조각의 끝을 '…' 로
      ASSIGN lt_parts[ lines( lt_parts ) ] TO FIELD-SYMBOL(<lv_last>).
      <lv_last> = |{ substring( val = <lv_last> len = strlen( <lv_last> ) - 1 ) }…|.
    ENDIF.

    rs_vars = VALUE #( v1 = VALUE #( lt_parts[ 1 ] OPTIONAL )
                       v2 = VALUE #( lt_parts[ 2 ] OPTIONAL )
                       v3 = VALUE #( lt_parts[ 3 ] OPTIONAL )
                       v4 = VALUE #( lt_parts[ 4 ] OPTIONAL ) ).
  ENDMETHOD.

  METHOD new_message.
    ro_msg = NEW lcl_msg( textid   = VALUE #( msgid = iv_msgid
                                              msgno = iv_msgno
                                              attr1 = 'IF_T100_DYN_MSG~MSGV1'
                                              attr2 = 'IF_T100_DYN_MSG~MSGV2'
                                              attr3 = 'IF_T100_DYN_MSG~MSGV3'
                                              attr4 = 'IF_T100_DYN_MSG~MSGV4' )
                          severity = iv_severity
                          vars     = split( iv_text ) ).
  ENDMETHOD.

ENDCLASS.
