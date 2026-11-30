# ABAP 클래스 설계서 템플릿

`ABAP_클래스_설계서_템플릿.xlsx` — ABAP 클래스 설계서 엑셀 양식 (2026-11-30 추가).
노란 칸에 입력하고, 파란 글씨 행(작성 예시: `ZCL_PP_ORDER`)은 지우고 사용한다. 각 표의 두 번째 헤더 행은 대응되는 SAP 표준 필드명(SEOCLASSDF / SEOCOMPODF / SEOSUBCODF / RTTI).

| 시트 | 내용 |
|---|---|
| 0_작성가이드 | 작성 규칙 (참조 타입 표기, Kind, 레벨, 시트 연결 방식) |
| 1_클래스헤더 | 클래스명·설명·패키지·상위 클래스·인터페이스·FINAL/ABSTRACT·CREATE·FRIENDS |
| 2_타입 | 클래스 내 TYPES (Kind: 변수 E / 스트럭쳐 S / 테이블 T / 레퍼런스 R) |
| 2-1_타입구성요소 | BEGIN OF ~ END OF 스트럭쳐 필드 (타입명으로 2_타입과 연결) |
| 3_속성 | DATA / CLASS-DATA / CONSTANTS |
| 4_메서드 | METHODS / CLASS-METHODS, 처리 로직 |
| 5_파라미터 | 메서드별 파라미터 (메서드명으로 4_메서드와 연결) |
| 6_예외 | 메서드별 RAISING 예외 클래스 |
| 7_변경이력 | 설계서 버전 관리 |
