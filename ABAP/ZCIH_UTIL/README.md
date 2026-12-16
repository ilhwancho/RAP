# ZCIH_UTIL — 공용 유틸리티 (Z5U, ZLOCAL 하위)

## ZCL_CIH_RANGE_TO_WHERE — 레인지 테이블 → 동적 WHERE 문자열
`CL_SHDB_SELTAB` / `CL_LIB_SELTAB` / `CL_PFW_SELTAB` / `CL_SHDB_PFW_SELTAB` 는 ABAP Cloud 에서 사용 불가
(check run: `The use of Class ... is not permitted.`). 상속(`INHERITING FROM cl_shdb_seltab`)도 같은 오류. → 직접 구현.

```abap
DATA(w1) = zcl_cih_range_to_where=>convert( iv_field = 'PRODUCT' it_range = r_product ).
DATA(w)  = zcl_cih_range_to_where=>combine( VALUE #( ( field = `PRODUCT` range = REF #( r_product ) )
                                                     ( field = `PLANT`   range = REF #( r_plant ) ) ) ).
SELECT * FROM i_product WHERE (w) INTO TABLE @DATA(result).
```
- RTTS 로 SIGN/OPTION/LOW/HIGH 확인 (아니면 `CX_SY_CREATE_DATA_ERROR`), LOW 타입으로 리터럴 형식 결정.
- `(I OR ...) AND NOT (E OR ...)`, 빈 레인지 → 빈 문자열 (조건 없음), `combine` 은 빈 레인지 건너뜀.
- 문자: `cl_abap_dyn_prg=>quote` (`'O''BRIEN'`). 숫자: **ABAP SQL 타입 리터럴** `INT4`/`INT8`/`DEC`/`FLTP`/`D16N`/`D34N`.
  - 소수 리터럴을 그대로 쓰면(`GROSSWEIGHT GT 0.500`) 런타임 파싱 오류 `"." is invalid here` (✅ 실측).
- `CP`/`NP` → `LIKE ... ESCAPE '#'` (`*`→`%`, `+`→`_`, 값 안의 `%`·`_` 이스케이프, CP 의 `#x` → 리터럴 x).

### 실측 ✅ (2026-12-16, 데모 클래스 `ZCL_CIH_RANGE_TO_WHERE_DEMO` — 실측 후 삭제, 소스는 git 이력에 있음, I_Product 333건)
동적 WHERE 건수 = `IN @range` 건수, 11개 케이스 전부 일치:
CP+E EQ, EQ OR EQ, 날짜 BT, packed GT + E BT, 음수 NB/LE, NP·와일드카드 없는 CP·`+`, `'`·`%`·`_`·`#*`, E 만, 빈 레인지, combine, 비레인지 예외.
- ⚠️ 정수·FLTP·DECFLOAT 필드는 I_Product 에 없어 실행 미검증 (문법 체크만).
