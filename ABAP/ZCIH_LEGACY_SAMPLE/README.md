# 클래식 ABAP 분석·RAP 전환 샘플

`ZSD_ORDER_MONITOR` (판매오더 납기 모니터). 분석·전환 연습용으로 만든 가상 프로그램이며 SAP 시스템에서 활성화하거나 실행한 적은 없다.

- `src/` 원본 소스, `analysis.json` 분석 데이터, `ZSD_ORDER_MONITOR_분석서.xlsx` 결과물
- 다시 만들기: `python tools/abap-analysis/build_report.py ABAP/ZCIH_LEGACY_SAMPLE/analysis.json ABAP/ZCIH_LEGACY_SAMPLE/src <출력.xlsx>`

## RAP 전환 설계안 (확인 대기, 아직 Z5U 에 만들지 않음)

패키지 `ZCIH_ORDER_MONITOR` (ZLOCAL 하위)

| 객체 | 역할 |
|---|---|
| `ZR_CIH_OrderMonitor` | 루트 CDS. `I_SalesOrderItem` + 고객명·자재명 + 지연일수·신호등 계산 |
| `ZR_CIH_OrderMonitor` BDEF (unmanaged) | 생성·수정·삭제 없음. 액션 `changeDeliveryDate`, `rejectItem` |
| `ZD_CIH_NewDeliveryDate`, `ZD_CIH_RejectReason` | 액션 파라미터 (날짜 / 거절사유 + 값 도움말) |
| `ZBP_R_CIH_OrderMonitor` | 액션에서 `I_SalesOrderTP` 를 EML 로 변경, 저장 단계에서 로그 INSERT |
| `ZAT_CIH_ORDLOG` | 처리 로그 (UUID 키로 바꿔 중복 방지) |
| `ZC_CIH_OrderMonitor` + DDLX, DCL | 화면 정의, 판매조직별 조회 권한 |
| `ZUI_CIH_ORDERMONITOR` / `_O4` | OData V4 UI 서비스 |

### 결정할 것 (괄호는 권장안)
1. 납품요청일 변경 단위: 헤더 / 품목 (원본대로 **헤더**, 같은 오더는 한 번만)
2. 여러 건 중 일부 실패: 전부 취소 / 성공분만 저장 (**전부 취소**하고 실패 원인을 화면에 표시)
3. 실패 로그: 남김 / 안 남김 (**안 남김**, 화면 메시지로 대신함)
4. 거절사유: 고정 / 사용자가 선택 (**선택**, `Z1` 은 Z5U 에 없음)

### 테스트
- ABAP Unit: `I_SalesOrderTP` 를 테스트 대역으로 바꿔 성공·실패·중복 오더 확인
- OData: 조회 건수를 원본 조건과 대조, 테스트용으로 만든 판매오더에만 액션 실행
