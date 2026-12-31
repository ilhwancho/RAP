# 도메인 고정값 공용 값 도움말 (커스텀 엔티티)

패키지 `ZCIH_DOM_FIXVAL` (Z5U 활성화·게시, 2026-12-31 실측). 데이터 엘리먼트 이름만 `additionalBinding` 의 `localConstant` 로 넘기면
`CL_ABAP_ELEMDESCR=>GET_DDIC_FIXED_VALUES` 로 읽은 고정값이 FE 드롭다운으로 나온다.

| 객체 | 역할 |
|---|---|
| `ZI_DOMAIN_FIX_VAL` / `ZCL_DOMAIN_FIX_VAL` | 공용 VH 커스텀 엔티티 / 쿼리 구현 |
| `ZC_ORDER`, `ZAT_CIH_ORDER`, `ZCL_CIH_ORDER_DATA` | 소비 뷰 / 시험 테이블 / 시험 데이터 3건 (classrun) |
| `ZDO_STATUS`·`ZDE_STATUS`, `ZDO_ORDER_TYPE`·`ZDE_ORDER_TYPE` | 시험 도메인·데이터 엘리먼트 (소스 파일 없음: N/P/C, STD/RET/RUSH) |
| `ZUI_ORDER` / `ZUI_ORDER_O4` | 서비스 정의 / 바인딩 (V4 UI) |

의존: `ZCL_CIH_CE_QUERY_HELPER` (패키지 `ZCIH_CE_GENERIC`, 시스템에만 있음) — $filter/$search/$orderby/페이징/$count 를 내부 테이블에 적용.

## 처음 초안에서 고친 것
- `Position` 은 커스텀 엔티티 필드명으로, `Order` 는 서비스 별칭으로 **예약어** → `ValuePosition`, `Orders`.
- **FE V4 는 VH 요청에 항상 `$orderby=Low` 를 붙인다.** `get_sort_elements( )` 를 호출하지 않으면 RAP 이 501
  (`SADL_DIAGNOSTIC/006 requested feature is not implemented`) → 드롭다운은 "No data". `$search`, `$apply` 도 같다.
- 직접 입력 검증은 `(Low eq 'P' or Description eq 'P') and DataElement eq '...'` 를 보낸다. `get_as_ranges( )` 는 이 형태에서
  예외 → `CATCH cx_root` 가 삼켜 0건. → `get_as_tree( )` 에서 DataElement 값만 모으고 WHERE 는 헬퍼에 맡긴다.
- `describe_by_name` 의 `TYPE_NOT_FOUND` 는 클래식 예외라 `CATCH cx_root` 로 안 잡힌다 → 없는 이름이면 덤프(500). `EXCEPTIONS` 필수.
- `Low`/`Description` 필터와 단건 키 조회가 무시되던 것도 헬퍼 적용으로 해결.
- `DataElement` 는 `@UI.hidden: true` (안 하면 드롭다운에 `ZDE_STATUS` 열이 보인다). 숨겨도 필터는 그대로 나간다.

## 참고
- `sizeCategory: #XS` → `ValueListWithFixedValues` → 다이얼로그가 아니라 드롭다운(검색창 없음).
- VH 요청은 `ZUI_ORDER` 가 아니라 `srvd_f4/sap/zi_domain_fix_val/…` 로 나간다.
- 정렬은 `Low` 순 (도메인 position 순 아님).
- `DataElement` 조건이 없으면 0건.
- 텍스트는 로그온 언어 기준. 시험 도메인은 EN 텍스트만 있어 KO 로 호출해도 EN 이 나온다 (번역 텍스트는 미시험).
