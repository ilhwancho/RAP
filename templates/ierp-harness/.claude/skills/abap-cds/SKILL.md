---
name: abap-cds
description: CDS view entity, 메타데이터 확장, 조회 전용 Fiori List Report 를 만들거나 수정한다. 설계서에서 CDS·UI·테스트를 자동 생성할 때도 사용한다.
---
먼저 `docs/cds/notes.md` 를 읽는다.

## A. 엑셀 설계서가 있으면 (우선)
1. `python tools/spec-gen/build.py <설계서> --prefix <ZI_접두어> --test-class <ZCL_이름>`
2. 결과 파일을 직접 고치지 않는다. 틀렸으면 설계서를 고쳐 다시 생성한다.
3. 생성기가 "미지원"으로 멈추면 우회하지 말고 그 컬럼을 사람에게 알린다.
4. 출력된 파일 목록을 `create` 와 `deploy` 에 한꺼번에 넣는다 (`abap-change` 스킬).
5. 서비스 정의는 직접 쓰고, 서비스 바인딩은 사람에게 Eclipse 생성을 요청한다.

## B. 직접 쓸 때
1. 소스 뷰의 필드와 키를 `show <뷰> --type ddls` 로 확인한다.
2. 결과 한 행이 무엇인지(grain) 먼저 한 문장으로 쓴다. 조인마다 상대가 한 건뿐인지 키로 확인한다.
3. 층을 나눈다: `ZI_` (소스·계산) → `ZC_` (화면용). 화면 주석은 DDLX 에 둔다.

```abap
@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: '판매오더 현황'
@Metadata.ignorePropagatedAnnotations: true
define view entity ZI_CIH_OrderStatus
  as select from I_SalesOrder as S
  left outer join I_CustomerGroupText as T
    on  T.CustomerGroup = S.CustomerGroup
    and T.Language      = $session.system_language   // 텍스트 조인에는 언어 조건 필수
{
  key S.SalesOrder,
      S.SoldToParty,
      coalesce( T.CustomerGroupName, '' ) as CustomerGroupName,   // 미일치 값을 정한다
      @Semantics.amount.currencyCode: 'TransactionCurrency'
      S.TotalNetAmount,
      S.TransactionCurrency
}
```
`#CHECK` 를 쓰면 DCL(`.dcls.asdcls`)도 만든다. `create` 가 DCL 을 지원하지 않으므로 빈 객체는 사람에게 요청한다.

## 확인
- 1:N 조인으로 행이 늘지 않는가. 금액·수량에 통화·단위가 있는가. 0 나누기와 NULL 처리가 있는가.
- CASE 에 ELSE 가 있는가. 로직이 있는 뷰에는 `cl_cds_test_environment` 테스트가 있는가.
