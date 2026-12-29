# 10. 관리 타임스탬프 (`LastChangedAt` vs `LocalLastChangedAt`) 갱신 시점

managed + draft BO `ZR_CIH_SalesOrder` 에 EML 로 실측 (2026-12-29, Z5U). 프레임워크 소스는 분석하지 않음.
단계마다 `COMMIT ENTITIES` 후 active/draft 테이블을 직접 SELECT 해 비교. 측정용 클래스와 데이터는 삭제함.

- `LocalLastChangedAt`: `@Semantics.systemDateTime.localInstanceLastChangedAt` (루트·아이템 각각, `etag master`)
- `LastChangedAt`: `@Semantics.systemDateTime.lastChangedAt` (루트만, `total etag`)

## 결과 ✅ (실측)

| 작업 | 헤더 Local | 헤더 LastChangedAt | 아이템 A Local | 아이템 B Local |
|---|---|---|---|---|
| active 생성 (헤더+A+B) | 변경 | 변경 | 변경 | 변경 |
| active: 헤더 필드 수정 | 변경 | 변경 | - | - |
| active: A 의 `ProductID` 수정 (determination 없음) | **-** | **변경** | 변경 | - |
| active: A 의 `Quantity` 수정 (determination 이 헤더 총액 UPDATE) | 변경 | 변경 | 변경 | - |
| `Edit` (draft 생성, draft 값) | active 값 복사 | active 값 복사 | active 값 복사 | active 값 복사 |
| draft: 헤더 필드 수정 (draft 값) | 변경 | **-** | - | - |
| draft: A 의 `ProductID` 수정 (draft 값) | - | **-** | 변경 | - |
| `Activate` (헤더+A 변경분, active 값) | 변경 | 변경 | 변경 | - |
| `Activate` (A 만 변경, active 값) | **-** | **변경** | 변경 | - |

- 한 LUW 에서 함께 바뀐 값들은 같은 시각이다.
- draft 수정 중에는 active 테이블의 시각이 전혀 바뀌지 않는다.
- `Activate` 후 active 값은 draft 수정 시각이 아니라 활성화 시점의 새 시각이다.
- 자식만 바뀌어도 루트 `LastChangedAt` 은 프레임워크가 갱신한다 (determination 불필요).

## 참고
- EML 로 `Edit`, `Activate` 를 실행할 때 `%cid` 를 안 주면 `BEHAVIOR_CONTRACT_VIOLATION` (`CC/C:MISSING_CID`) 덤프.
