# 생성 ABAP Unit 테스트 설계 (ZCL_CIH_SO_SPEC_UT)

설계서 5-1·5-2 를 직접 평가해서 고른 입력과 기대값. 행마다 테스트 1건.

| 컬럼 | 분기·규칙 | 입력 | 기대값 |
|---|---|---|---|
| T01.UNIT_PRICE | 기본: 기본 | NETWR=7, KWMENG=3 | 2.33 |
| T01.UNIT_PRICE | 0 나누기: 0 나누기 KWMENG=0 | NETWR=7, KWMENG=0 | 0 |
| T01.UNIT_PRICE | 통화: 통화 KRW (소수 0자리) | NETWR=7, KWMENG=3, WAERK='KRW' | 2.33 |
| T01.UNIT_PRICE | 경계: 반올림 경계 (x.5 ulp → 올림) | NETWR=0.03, KWMENG=2 | 0.02 |
| T01.UNIT_PRICE | 경계: 반올림 경계 (x.5 ulp → 올림, 짝수) | NETWR=0.05, KWMENG=2 | 0.03 |
| T01.ITEM_STATUS | 기본: 분기 1 | ABGRU='' | 'OPEN' |
| T01.ITEM_STATUS | 기본: 분기 2 | ABGRU='V1' | 'REJECTED' |
| T01.STATUS_CRIT | 기본: 분기 1 | ITEM_STATUS='OPEN' | 3 |
| T01.STATUS_CRIT | 기본: 분기 2 | ITEM_STATUS='V15' | 1 |

## 컬럼별 행 수

| 컬럼 | 기본 | 우선순위 | 우선순위 불가(동시에 걸릴 수 없음) | 경계 |
|---|---|---|---|---|
| T01.UNIT_PRICE | 1 | 0 | 0 | 4 |
| T01.ITEM_STATUS | 2 | 0 | 0 | 0 |
| T01.STATUS_CRIT | 2 | 0 | 0 | 0 |
