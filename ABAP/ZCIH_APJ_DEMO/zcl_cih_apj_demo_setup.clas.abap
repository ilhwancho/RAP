"! <p class="shorttext synchronized">Application Job 데모 - 카탈로그/템플릿 생성·삭제</p>
"! ADT 의 New &gt; Application Job Catalog Entry / Application Job Template 위저드 대신
"! 코드로 생성하는 방법 (released API CL_APJ_DT_CREATE_CONTENT).
"! F9 로 실행. 다시 만들려면 c_mode = 'D' 로 삭제 후 'C' 로 생성.
"! <strong>주의</strong>: 실행 클래스의 GET_PARAMETERS(파라미터 정의)를 바꾸면
"! 템플릿·카탈로그를 삭제 후 다시 만들어야 반영된다.
CLASS zcl_cih_apj_demo_setup DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.

    CONSTANTS:
      c_catalog_name  TYPE cl_apj_dt_create_content=>ty_catalog_name  VALUE 'ZCIH_APJ_DEMO_CAT',
      c_template_name TYPE cl_apj_dt_create_content=>ty_template_name VALUE 'ZCIH_APJ_DEMO_TMPL',
      c_class_name    TYPE cl_apj_dt_create_content=>ty_class_name    VALUE 'ZCL_CIH_APJ_DEMO_EXEC',
      c_package       TYPE cl_apj_dt_create_content=>ty_package       VALUE 'ZCIH_APJ_DEMO',
      "! ZLOCAL 하위 패키지 → 이송 요청 불필요 (빈 값)
      c_transport     TYPE cl_apj_dt_create_content=>ty_transport_request VALUE ''.

    "! C = 생성, D = 삭제
    CONSTANTS c_mode TYPE c LENGTH 1 VALUE 'C'.

  PROTECTED SECTION.
  PRIVATE SECTION.
ENDCLASS.



CLASS zcl_cih_apj_demo_setup IMPLEMENTATION.

  METHOD if_oo_adt_classrun~main.
    DATA(lo_apj) = cl_apj_dt_create_content=>get_instance( ).

    CASE c_mode.
      WHEN 'C'.
        " 1) Application Job Catalog Entry : 실행 클래스 + 파라미터 정의를 등록
        TRY.
            lo_apj->create_job_cat_entry(
              iv_catalog_name      = c_catalog_name
              iv_class_name        = c_class_name
              iv_text              = 'CIH Application Job 데모 카탈로그'
              iv_catalog_entry_type = cl_apj_dt_create_content=>class_based
              iv_transport_request = c_transport
              iv_package           = c_package ).
            out->write( |카탈로그 { c_catalog_name } 생성| ).
          CATCH cx_apj_dt_content INTO DATA(lx).
            out->write( |카탈로그 생성 실패: { lx->get_text( ) }| ).
            RETURN.
        ENDTRY.

        " 2) Application Job Template : 카탈로그 + 파라미터 기본값
        "    'Application Jobs' 앱에서 잡을 만들 때 선택하는 것이 이 템플릿
        "    it_parameters 생략 시 GET_PARAMETERS 의 et_parameter_val 이 기본값
        TRY.
            lo_apj->create_job_template_entry(
              iv_template_name     = c_template_name
              iv_catalog_name      = c_catalog_name
              iv_text              = 'CIH Application Job 데모 템플릿'
              it_parameters        = VALUE #(
                ( selname = 'S_CTRY'   kind = 'S' sign = 'I' option = 'BT' low = 'A' high = 'K' )
                ( selname = 'P_MAXROW' kind = 'P' sign = 'I' option = 'EQ' low = '50' )
                ( selname = 'P_TEST'   kind = 'P' sign = 'I' option = 'EQ' low = 'X' ) )
              iv_transport_request = c_transport
              iv_package           = c_package ).
            out->write( |템플릿 { c_template_name } 생성| ).
          CATCH cx_apj_dt_content INTO lx.
            out->write( |템플릿 생성 실패: { lx->get_text( ) }| ).
        ENDTRY.

      WHEN 'D'.
        " 템플릿 → 카탈로그 순서로 삭제
        TRY.
            lo_apj->delete_job_template_entry( iv_template_name     = c_template_name
                                               iv_transport_request = c_transport ).
            out->write( |템플릿 { c_template_name } 삭제| ).
          CATCH cx_apj_dt_content INTO lx.
            out->write( |템플릿 삭제 실패: { lx->get_text( ) }| ).
        ENDTRY.
        TRY.
            lo_apj->delete_job_cat_entry( iv_catalog_name      = c_catalog_name
                                          iv_transport_request = c_transport ).
            out->write( |카탈로그 { c_catalog_name } 삭제| ).
          CATCH cx_apj_dt_content INTO lx.
            out->write( |카탈로그 삭제 실패: { lx->get_text( ) }| ).
        ENDTRY.
    ENDCASE.
  ENDMETHOD.

ENDCLASS.
