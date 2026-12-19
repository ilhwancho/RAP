"! <p class="shorttext synchronized">GSCM BOM → SAP BOM 생성 (Application Job / 수동 실행)</p>
"! 설계서 (tools/spec-check/example_gscm_bom.py) 8_업무규칙 BR02~BR04, 9_DB변경 WR01~WR03 구현.
"! <ul>
"! <li>도출값은 체크 앱과 같은 CDS(ZI_CIH_GSBOMCHK / ZI_CIH_GSBOMCHKITEM — 설계서에서 생성)에서 읽는다 → 생성 규칙과 체크 규칙이 한 곳</li>
"! <li>처리 단위 = 수신 건(IF_ID). 건마다 COMMIT → 한 건 실패가 다른 건에 영향 없음 (R07)</li>
"! <li>BOM 생성 + 수신 상태 C 는 같은 LUW (COMMIT ENTITIES). 실패하면 ROLLBACK 후 상태 E 만 커밋</li>
"! </ul>
CLASS zcl_cih_gsbom_create DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_apj_rt_run.
    INTERFACES if_oo_adt_classrun.

    TYPES tt_ifid_range TYPE RANGE OF zat_cih_gsbomh-if_id.

    " ── 잡 파라미터 ──
    "! <p class="shorttext synchronized">인터페이스 ID</p>
    DATA if_id    TYPE tt_ifid_range.
    "! <p class="shorttext synchronized">테스트 실행 (생성 안 함)</p>
    DATA test_run TYPE abap_boolean.

    CONSTANTS:
      BEGIN OF c_status,
        created TYPE c LENGTH 1 VALUE 'C',
        error   TYPE c LENGTH 1 VALUE 'E',
        exists  TYPE c LENGTH 1 VALUE 'X',
      END OF c_status,
      c_msgid         TYPE symsgid VALUE 'ZCIH_GSBOM',
      c_log_object    TYPE cl_bali_header_setter=>ty_object    VALUE 'ZCIH_GSBOM_LOG',
      c_log_subobject TYPE cl_bali_header_setter=>ty_subobject VALUE 'ZCREATE'.

    "! 처리 결과 (수동 실행·테스트 확인용)
    TYPES: BEGIN OF ty_result,
             if_id   TYPE zat_cih_gsbomh-if_id,
             status  TYPE zat_cih_gsbomh-proc_status,
             sap_bom TYPE zat_cih_gsbomh-sap_bom,
             message TYPE zat_cih_gsbomh-proc_msg,
           END OF ty_result,
           tt_result TYPE STANDARD TABLE OF ty_result WITH EMPTY KEY.
    DATA results TYPE tt_result READ-ONLY.

  PRIVATE SECTION.
    DATA mo_log TYPE REF TO if_bali_log.
    "! 이번 실행에서 BOM 을 하나라도 만들었나 (BR03 재확인 필요 여부, UAT F1)
    DATA mv_created TYPE abap_boolean.

    METHODS process_one
      IMPORTING is_hdr TYPE zi_cih_gsbomchk.
    METHODS create_bom
      IMPORTING is_hdr     TYPE zi_cih_gsbomchk
      EXPORTING ev_bom     TYPE zat_cih_gsbomh-sap_bom
                ev_error   TYPE zat_cih_gsbomh-proc_msg
      RETURNING VALUE(rv_ok) TYPE abap_boolean.
    METHODS set_status
      IMPORTING iv_if_id  TYPE zat_cih_gsbomh-if_id
                iv_status TYPE zat_cih_gsbomh-proc_status
                iv_bom    TYPE zat_cih_gsbomh-sap_bom OPTIONAL
                iv_text   TYPE csequence
                iv_commit TYPE abap_boolean DEFAULT abap_true.
    METHODS log_sy.
ENDCLASS.



CLASS zcl_cih_gsbom_create IMPLEMENTATION.

  METHOD if_apj_rt_run~execute.
    TRY.
        mo_log = cl_bali_log=>create_with_header(
                   cl_bali_header_setter=>create( object      = c_log_object
                                                  subobject   = c_log_subobject
                                                  external_id = 'GSCM BOM CREATE' ) ).
      CATCH cx_bali_runtime INTO DATA(lx_bali).
        RAISE EXCEPTION NEW cx_apj_rt_content( previous = lx_bali ).
    ENDTRY.

    " BR04: 최신본(뷰 조건) 중 생성·기존 처리되지 않은 건 (오류 E 는 재처리)
    SELECT * FROM zi_cih_gsbomchk
      WHERE interfaceid IN @if_id
        AND processstatus <> @c_status-created
        AND processstatus <> @c_status-exists
      ORDER BY interfaceid
      INTO TABLE @DATA(lt_hdr).

    LOOP AT lt_hdr INTO DATA(ls_hdr).
      process_one( ls_hdr ).
    ENDLOOP.

    TRY.
        cl_bali_log_db=>get_instance( )->save_log( log                        = mo_log
                                                    assign_to_current_appl_job = abap_true ).
        COMMIT WORK.
      CATCH cx_bali_runtime INTO lx_bali.
        RAISE EXCEPTION NEW cx_apj_rt_content( previous = lx_bali ).
    ENDTRY.
  ENDMETHOD.


  METHOD process_one.
    " BR03 (v1.4 UAT F1): 처리 대상은 실행 시작에 한 번 읽었다. 그 뒤 이 실행에서 BOM 을 만들었다면
    " 같은 자재·플랜트·용도·대체의 다른 수신 건(GSCM 재전송)이 그 BOM 을 못 보고 저장 오류가 난다 → 다시 읽음
    DATA(ls_hdr) = is_hdr.
    IF mv_created = abap_true.
      SELECT SINGLE * FROM zi_cih_gsbomchk WHERE interfaceid = @is_hdr-interfaceid INTO @ls_hdr.
    ENDIF.

    " BR03: 같은 자재·플랜트·용도·대체 SAP BOM 이 이미 있음 → 생성 안 함 (Q8)
    IF ls_hdr-billofmaterial IS NOT INITIAL.
      MESSAGE ID c_msgid TYPE 'W' NUMBER '002' WITH ls_hdr-billofmaterial INTO DATA(lv_msg).
      set_status( iv_if_id = ls_hdr-interfaceid iv_status = c_status-exists iv_bom = ls_hdr-billofmaterial iv_text = lv_msg ).
      RETURN.
    ENDIF.

    " BR02: 헤더 오류 → 생성 안 함
    IF ls_hdr-checkstatus <> 'SAP_BOM_MISSING'.
      MESSAGE ID c_msgid TYPE 'E' NUMBER '001' WITH ls_hdr-checkstatus INTO lv_msg.
      set_status( iv_if_id = ls_hdr-interfaceid iv_status = c_status-error iv_text = lv_msg ).
      RETURN.
    ENDIF.

    " BR06 (v1.4): 생성 불가 부품 (매핑·수량·단위, T02.COMP_CHECK) → 생성 안 함 (부분 BOM 금지, Q11)
    IF ls_hdr-componentmappingerrorcount > 0.
      MESSAGE ID c_msgid TYPE 'E' NUMBER '007' WITH ls_hdr-componentmappingerrorcount INTO lv_msg.
      set_status( iv_if_id = ls_hdr-interfaceid iv_status = c_status-error iv_text = lv_msg ).
      RETURN.
    ENDIF.

    IF test_run = abap_true.
      MESSAGE ID c_msgid TYPE 'I' NUMBER '003' WITH 'TEST' ls_hdr-interfaceid INTO lv_msg.
      log_sy( ).
      APPEND VALUE #( if_id = ls_hdr-interfaceid status = space message = 'TEST RUN' ) TO results.
      RETURN.
    ENDIF.

    " WR01·WR02 + WR03 (같은 LUW)
    DATA: lv_bom   TYPE zat_cih_gsbomh-sap_bom,
          lv_error TYPE zat_cih_gsbomh-proc_msg.
    IF create_bom( EXPORTING is_hdr = ls_hdr IMPORTING ev_bom = lv_bom ev_error = lv_error ).
      MESSAGE ID c_msgid TYPE 'S' NUMBER '003' WITH lv_bom ls_hdr-interfaceid INTO lv_msg.
      set_status( iv_if_id = ls_hdr-interfaceid iv_status = c_status-created iv_bom = lv_bom iv_text = lv_msg iv_commit = abap_false ).
      COMMIT ENTITIES RESPONSE OF i_billofmaterialtp_2 FAILED DATA(lf) REPORTED DATA(lr).
      IF lf IS INITIAL.
        mv_created = abap_true.
        RETURN.
      ENDIF.
      " 저장 단계 실패 → 버퍼 정리 (남기면 다음 COMMIT WORK 에서 CX_ABAP_BEHV_COMMIT_FAILED 덤프)
      ROLLBACK ENTITIES.
      DELETE results WHERE if_id = ls_hdr-interfaceid.
      LOOP AT lr-billofmaterial INTO DATA(r1) WHERE %msg IS BOUND.
        lv_error = r1-%msg->if_message~get_text( ).
        EXIT.
      ENDLOOP.
      IF lv_error IS INITIAL.
        LOOP AT lr-billofmaterialitem INTO DATA(r2) WHERE %msg IS BOUND.
          lv_error = r2-%msg->if_message~get_text( ).
          EXIT.
        ENDLOOP.
      ENDIF.
    ENDIF.

    MESSAGE ID c_msgid TYPE 'E' NUMBER '004' WITH lv_error(50) INTO lv_msg.
    set_status( iv_if_id = ls_hdr-interfaceid iv_status = c_status-error iv_text = lv_msg ).
  ENDMETHOD.


  METHOD create_bom.
    SELECT * FROM zi_cih_gsbomchkitem
      WHERE interfaceid = @is_hdr-interfaceid
      ORDER BY itemsequence
      INTO TABLE @DATA(lt_itm).

    MODIFY ENTITIES OF i_billofmaterialtp_2
      ENTITY billofmaterial
        CREATE FIELDS ( material plant billofmaterialcategory billofmaterialvariantusage billofmaterialvariant
                        headervaliditystartdate bomheaderbaseunit bomheaderquantityinbaseunit )
        WITH VALUE #( ( %cid = 'H'
                        %data-material                    = is_hdr-product
                        %data-plant                       = is_hdr-plant
                        %data-billofmaterialcategory      = 'M'
                        %data-billofmaterialvariantusage  = is_hdr-billofmaterialvariantusage
                        %data-billofmaterialvariant       = is_hdr-billofmaterialvariant
                        %data-headervaliditystartdate     = is_hdr-createvalidfrom
                        %data-bomheaderbaseunit           = is_hdr-baseunit
                        %data-bomheaderquantityinbaseunit = is_hdr-basequantity ) )
        CREATE BY \_billofmaterialitem
        FIELDS ( billofmaterialitemnumber billofmaterialitemcategory billofmaterialcomponent
                 billofmaterialitemquantity billofmaterialitemunit isproductionrelevant bomitemiscostingrelevant validitystartdate )
        WITH VALUE #( ( %cid_ref = 'H'
                        material = is_hdr-product plant = is_hdr-plant
                        billofmaterialcategory = 'M' billofmaterialvariant = is_hdr-billofmaterialvariant
                        %target = VALUE #( FOR i IN lt_itm INDEX INTO n
                                           ( %cid                       = |I{ n }|
                                             material                   = is_hdr-product
                                             plant                      = is_hdr-plant
                                             billofmaterialcategory     = 'M'
                                             billofmaterialvariant      = is_hdr-billofmaterialvariant
                                             billofmaterialitemnumber   = i-bomitemnumber
                                             billofmaterialitemcategory = 'L'
                                             billofmaterialcomponent    = i-component
                                             billofmaterialitemquantity = i-gscmquantity
                                             billofmaterialitemunit     = i-gscmunit
                                             isproductionrelevant       = abap_true
                                             bomitemiscostingrelevant   = 'X'
                                             " 아이템 유효시작일 미지정 시 오늘로 들어가 미래 헤더와 충돌 → 헤더와 동일하게
                                             validitystartdate          = is_hdr-createvalidfrom ) ) ) )
      MAPPED DATA(mapped) FAILED DATA(failed) REPORTED DATA(reported).

    IF failed IS NOT INITIAL.
      ROLLBACK ENTITIES.
      LOOP AT reported-billofmaterial INTO DATA(r) WHERE %msg IS BOUND.
        ev_error = r-%msg->if_message~get_text( ).
        EXIT.
      ENDLOOP.
      IF ev_error IS INITIAL.
        LOOP AT reported-billofmaterialitem INTO DATA(ri) WHERE %msg IS BOUND.
          ev_error = ri-%msg->if_message~get_text( ).
          EXIT.
        ENDLOOP.
      ENDIF.
      RETURN.
    ENDIF.

    ev_bom = VALUE #( mapped-billofmaterial[ 1 ]-billofmaterial OPTIONAL ).
    rv_ok = abap_true.
  ENDMETHOD.


  METHOD set_status.
    " sy-msg* 는 직전 MESSAGE ... INTO 가 채움 → Application Log, 텍스트는 수신 테이블
    DATA(lv_text) = CONV zat_cih_gsbomh-proc_msg( iv_text ).
    log_sy( ).
    UPDATE zat_cih_gsbomh SET proc_status = @iv_status,
                              sap_bom     = @iv_bom,
                              proc_msg    = @lv_text,
                              proc_date   = @( cl_abap_context_info=>get_system_date( ) ),
                              proc_time   = @( cl_abap_context_info=>get_system_time( ) ),
                              proc_by     = @( cl_abap_context_info=>get_user_technical_name( ) )
      WHERE if_id = @iv_if_id.
    APPEND VALUE #( if_id = iv_if_id status = iv_status sap_bom = iv_bom message = lv_text ) TO results.
    IF iv_commit = abap_true.
      COMMIT WORK.
    ENDIF.
  ENDMETHOD.


  METHOD log_sy.
    CHECK mo_log IS BOUND.
    TRY.
        mo_log->add_item( cl_bali_message_setter=>create_from_sy( ) ).
      CATCH cx_bali_runtime ##NO_HANDLER.
    ENDTRY.
  ENDMETHOD.


  METHOD if_oo_adt_classrun~main.
    " ADT 수동 실행: 미처리·오류 건 전부 (잡 프레임워크처럼 속성 세팅 → execute)
    DATA(lo_job) = NEW zcl_cih_gsbom_create( ).
    TRY.
        lo_job->if_apj_rt_run~execute( ).
      CATCH cx_apj_rt_content INTO DATA(lx).
        out->write( lx->get_text( ) ).
    ENDTRY.
    LOOP AT lo_job->results INTO DATA(r).
      out->write( |{ r-if_id } { r-status } { r-sap_bom } { r-message }| ).
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
