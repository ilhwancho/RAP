# ZCIH_UTIL — 공용 유틸리티 (Z5U, ZLOCAL 하위)

## ZCL_CIH_RANGE_TO_WHERE — 선택 조건 테이블 → 동적 WHERE 문자열
`CL_SHDB_SELTAB` / `CL_LIB_SELTAB` / `CL_PFW_SELTAB` / `CL_SHDB_PFW_SELTAB` 는 ABAP Cloud 에서 사용 불가
(check run: `The use of Class ... is not permitted.`). 상속(`INHERITING FROM cl_shdb_seltab`)도 같은 오류. → 직접 구현.

입력: **FIELD / SIGN / OPT / LOW / HIGH** 컴포넌트를 가진 테이블 (여러 필드를 한 테이블에).
기본 타입 `zcl_cih_range_to_where=>tt_selection` 이 있지만, 같은 이름의 컴포넌트만 있으면 다른 구조(추가 컴포넌트, LOW 가 packed 등)도 된다.

```abap
DATA(sel) = VALUE zcl_cih_range_to_where=>tt_selection(
  ( field = `Product`     sign = 'I' opt = 'CP' low = `*1*` )
  ( field = `ProductType` sign = 'I' opt = 'EQ' low = `FERT` )
  ( field = `GrossWeight` sign = 'E' opt = 'BT' low = `10` high = `100` ) ).
DATA(where) = zcl_cih_range_to_where=>convert( it_selection = sel iv_entity = 'I_PRODUCT' ).
SELECT * FROM i_product WHERE (where) INTO TABLE @DATA(result).
```
- FIELD 별로 `(I OR ...) AND NOT (E OR ...)`, 필드 간은 `AND` (필드는 처음 나온 순서). 빈 테이블 → 빈 문자열(조건 없음).
- RTTS: 입력 행 구조 확인(`CX_SY_CREATE_DATA_ERROR`), `iv_entity` 를 주면 `describe_by_name` 으로 필드 존재 확인 + **필드 타입으로 리터럴 결정**.
  없으면 LOW 컴포넌트 타입 기준.
- 필드명은 SQL 에 그대로 들어가므로 식별자 형식(`[A-Z_/][A-Z0-9_/]*`)만 허용 (SQL 인젝션 방지). `/` 포함 시 `"..."`.
- 문자: `cl_abap_dyn_prg=>quote` (`'O''BRIEN'`).
- 숫자: 필드 타입으로 변환(정규화, 실패 시 `CX_SY_CONVERSION_ERROR`) 후 **ABAP SQL 타입 리터럴** `INT4`/`INT8`/`DEC`/`FLTP`/`D16N`/`D34N`.
  - 소수 리터럴을 그대로 쓰면(`GROSSWEIGHT GT 0.500`) 런타임 파싱 오류 `"." is invalid here` (✅ 실측).
  - 엔티티 없이 LOW 가 문자면 `GROSSWEIGHT GT '0.5'` (문자 리터럴) — 이것도 실행은 됐고 결과 일치 (✅ 실측). 단 `'1,5'` 같은 값 검증이 없으므로 엔티티 지정 권장.
- `CP`/`NP` → `LIKE ... ESCAPE '#'` (`*`→`%`, `+`→`_`, 값 안의 `%`·`_` 이스케이프, CP 의 `#x` → 리터럴 x).

### 실측 ✅ (2026-12-16, 임시 테스트 클래스 `ZCL_CIH_RANGE_TO_WHERE_DEMO` — 실측 후 삭제, I_Product 333건)
동적 WHERE 건수 = `IN @range` 정적 SELECT 건수, 12개 케이스 전부 일치/기대 예외:
여러 필드+엔티티, 음수 NB/LE·공백 값, 엔티티 없는 숫자, `'`·`%`·`_`·`#*`·`+`·E NP, E 만, 빈 테이블, 사용자 구조(LOW packed),
필드명 인젝션·엔티티에 없는 필드·없는 엔티티·비레인지 → `CX_SY_CREATE_DATA_ERROR`, 숫자 필드에 `abc` → `CX_SY_CONVERSION_NO_NUMBER`.
- ⚠️ 정수·FLTP·DECFLOAT 필드는 I_Product 에 없어 실행 미검증.
