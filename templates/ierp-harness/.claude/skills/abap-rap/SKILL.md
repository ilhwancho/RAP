---
name: abap-rap
description: RAP 비즈니스 오브젝트(BDEF, 행위 풀, determination, validation, action, draft)를 만들거나 수정한다. 입력·변경·승인 화면과 그 비즈니스 로직에 사용한다.
---
먼저 `docs/rap/notes.md` 를 읽는다. 기존 BO 를 고칠 때는 BDEF, 루트 CDS, 행위 풀의 `locals_imp` 와 `testclasses` 를 모두 `get` 한다.

## 로직을 어디에 둘지
| 하려는 일 | 위치 |
|---|---|
| 입력에 따라 다른 필드 값을 계산 | determination on modify |
| 저장할 때 채번 | determination on save |
| 저장 전에 값이 맞는지 검사, 틀리면 저장 거부 | validation on save |
| 버튼으로 상태 변경 | action |
| 버튼·필드의 활성 여부 | instance features |
| 여러 곳에서 쓰는 업무 규칙 | 별도 클래스 + 인터페이스 (예: `src/zcl_cih_credit_check.clas.abap`) |

## 작업 순서
1. 테이블 → `ZR_` 루트 CDS → BDEF → 행위 풀(`ZBP_`) → `ZC_` 프로젝션 CDS·BDEF·DDLX → 서비스 정의
2. 새 객체는 `create` 로 껍데기를 한꺼번에 만들고, 서로 참조하는 것은 `deploy` 한 번에 함께 넣는다.
3. validation 을 추가하면 draft BO 에서는 `Prepare` 에도 넣는다.
4. 업무 규칙 클래스는 가짜 데이터를 넣어 테스트한다 (`src/zcl_cih_credit_check.clas.testclasses.abap`).
5. 서비스 바인딩과 게시는 사람에게 요청한다.

## 확인
- 핸들러에 `COMMIT`, `ROLLBACK`, 자기 BO 테이블의 직접 UPDATE 가 없는가.
- 자기 BO 를 읽고 쓸 때 `IN LOCAL MODE` 를 썼는가. 여러 건(`keys`)을 LOOP 밖에서 한 번에 읽는가.
- 오류 시 `failed` 와 `reported` 를 둘 다 채웠는가. 키는 `%tky` 를 썼는가.
