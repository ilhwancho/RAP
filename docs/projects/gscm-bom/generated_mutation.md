# 돌연변이 테스트 — 10/10 검출

| ID | 뷰 | 넣은 실수 | 결과 | 잡은 테스트 |
|---|---|---|---|---|
| M1 | zi_cih_gbt01l9 | 규칙 순서 바꿈 (BOM 삭제보다 BOM 없음 먼저) | 검출 | Critical Assertion Error: 'T01.CHECK_STATUS 우선 CM08>CM05' |
| M2 | zi_cih_gbt01l9 | 허용오차 경계 > → >= | 검출 | Critical Assertion Error: 'T01.CHECK_STATUS CM10 경계=' |
| M3 | zi_cih_gsbomchk | 신호등 값 2→1 | 검출 | Critical Assertion Error: 'T01.CHECK_CRIT 분기 2' |
| M4 | zi_cih_gbt01l2 | 다건 판정 > 1 → >= 1 | 검출 | Critical Assertion Error: 'T01.PROD_STATUS 분기 5' |
| M5 | zi_cih_gbt02l7 | 중복 판정 > → >= | 검출 | Critical Assertion Error: 'T02.ITEM_STATUS CM16' |
| M6 | zi_cih_gbt02l3 | 자재 매핑 우선순위 (구자재번호 ↔ 공통코드) 뒤바꿈 | 검출 | Critical Assertion Error: 'T02.COMP_PRODUCT 분기 2' |
| M7 | zi_cih_gbt02l7 | 아이템 규칙 순서 바꿈 | 검출 | Critical Assertion Error: 'T02.ITEM_STATUS 우선 CM13>CM14' |
| M8 | zi_cih_gbt01l9 | 최신본 중복 기준 off-by-one (> 1 → > 2) | 검출 | Critical Assertion Error: 'T01.CHECK_STATUS CM19' |
| M9 | zi_cih_gbt02l5 | 수량 0 허용 (<= → <) | 검출 | Critical Assertion Error: 'T02.COMP_CHECK 분기 2' |
| M10 | zi_cih_gbt02l5 | 단위 검사가 자기 자신과 비교 (검사 무력화) | 검출 | Critical Assertion Error: 'T02.COMP_CHECK 분기 3' |

원본 복구 후 테스트: PASS
