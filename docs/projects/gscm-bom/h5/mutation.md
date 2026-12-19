# 돌연변이 테스트 — 6/6 검출

| ID | 뷰 | 넣은 실수 | 결과 | 잡은 테스트 |
|---|---|---|---|---|
| B1 | zi_cih_bmxt02l1 | CM01·CM02 순서 바뀜 | 검출 | Critical Assertion Error: 'T02.ITEM_CHECK CM01' |
| B2 | zi_cih_bmxt02l1 | 수량 0 허용 (<= → <) | 검출 | Critical Assertion Error: 'T02.ITEM_CHECK CM03' |
| B3 | zi_cih_bmxt02l1 | 단위 검사 빠짐 | 검출 | Critical Assertion Error: 'T02.ITEM_CHECK CM04' |
| B4 | zi_cih_bmxt01l3 | 헤더 분기 순서 바뀜 | 검출 | Critical Assertion Error: 'T01.HDR_STATUS 분기 1' |
| B5 | zi_cih_bmitem | 경고 색상 노랑 → 빨강 | 검출 | Critical Assertion Error: 'T02.ITEM_CRIT 분기 2' |
| B6 | zi_cih_bmxt01l3 | 점검 필요 기준 off-by-one | 검출 | Critical Assertion Error: 'T01.HDR_STATUS 분기 2' |

원본 복구 후 테스트: PASS
