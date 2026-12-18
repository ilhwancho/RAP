# ADT REST 로 개발 객체 생성·수정·활성화

`ZCIH_SO_BO` 생성 때 검증한 절차 (2026-11-03~04, Z5U). 세션은 `adt_login.login()` 으로 얻고,
쓰기 요청에는 `x-csrf-token`(GET discovery 에 `x-csrf-token: fetch`) 과 `X-sap-adt-sessiontype: stateful` 헤더를 붙인다.

## 1. 생성 (POST 컬렉션)

공통 속성: `adtcore:name`, `adtcore:description`, `adtcore:masterLanguage="EN"`, **`adtcore:responsible="CB9980000051"`**(없으면 패키지 생성이 PAK 049 오류), `<adtcore:packageRef adtcore:name="패키지"/>`

| 객체 | 컬렉션 | Content-Type | 루트 요소 / type |
|---|---|---|---|
| 패키지 | `/sap/bc/adt/packages` | `application/vnd.sap.adt.packages.v2+xml` | `pak:package` `DEVC/K` |
| 테이블 | `/sap/bc/adt/ddic/tables` | `application/vnd.sap.adt.tables.v2+xml` | `blue:blueSource` `TABL/DT` |
| CDS | `/sap/bc/adt/ddic/ddl/sources` | `application/vnd.sap.adt.ddlSource+xml` | `ddl:ddlSource` `DDLS/DF` |
| BDEF | `/sap/bc/adt/bo/behaviordefinitions` | `application/vnd.sap.adt.blues.v1+xml` | `blue:blueSource` `BDEF/BDO` |
| 클래스 | `/sap/bc/adt/oo/classes` | `application/vnd.sap.adt.oo.classes.v4+xml` | `class:abapClass` `CLAS/OC` |
| 메타데이터 확장 | `/sap/bc/adt/ddic/ddlx/sources` | `application/vnd.sap.adt.ddic.ddlx.v1+xml` | `ddlx:ddlxSource` `DDLX/EX` (ns `http://www.sap.com/adt/ddic/ddlxsources`) |
| 서비스 정의 | `/sap/bc/adt/ddic/srvd/sources` | `application/vnd.sap.adt.ddic.srvd.v1+xml` | `srvd:srvdSource` `SRVD/SRV`, `srvd:srvdSourceType="S"` (ns `http://www.sap.com/adt/ddic/srvdsources`) |
| 서비스 바인딩 | `/sap/bc/adt/businessservices/bindings` | `application/vnd.sap.adt.businessservices.servicebinding.v2+xml` | `srvb:serviceBinding` `SRVB/SVB` (아래 예) |
| Application Log Object | `/sap/bc/adt/applicationlog/objects` | `application/vnd.sap.adt.blues.v1+xml` | `blue:blueSource` `APLO/TYP`, 소스는 JSON |
| Application Job Catalog Entry | `/sap/bc/adt/applicationjob/catalogs` | **`application/vnd.sap.adt.blues.v2+xml`** (v1 은 415) | `blue:blueSource` `SAJC`, 소스는 JSON |
| Application Job Template | `/sap/bc/adt/applicationjob/templates` | **`application/vnd.sap.adt.blues.v2+xml`** | `blue:blueSource` `SAJT`, 소스는 JSON |
| 메시지 클래스 | `/sap/bc/adt/messageclass` | `application/vnd.sap.adt.mc.messageclass+xml` | `mc:messageClass` `MSAG/N` (ns `http://www.sap.com/adt/MessageClass`). ⚠️ 아래 참고 |

패키지 본문 예:
```xml
<pak:package xmlns:pak="http://www.sap.com/adt/packages" xmlns:adtcore="http://www.sap.com/adt/core"
  adtcore:name="ZCIH_XXX" adtcore:type="DEVC/K" adtcore:description="..." adtcore:responsible="CB9980000051" adtcore:masterLanguage="EN">
  <adtcore:packageRef adtcore:name="ZCIH_XXX"/>
  <pak:attributes pak:packageType="development" pak:languageVersion="5"/>
  <pak:superPackage adtcore:name="ZLOCAL"/>
  <pak:applicationComponent/>
  <pak:transport><pak:softwareComponent pak:name="ZLOCAL"/><pak:transportLayer pak:name=""/></pak:transport>
  <pak:translation/><pak:useAccesses/><pak:packageInterfaces/><pak:subPackages/>
</pak:package>
```
네임스페이스: blue `http://www.sap.com/wbobj/blue`, ddl `http://www.sap.com/adt/ddic/ddlsources`, class `http://www.sap.com/adt/oo/classes`.

JSON 소스 객체(APLO/SAJC/SAJT, abap-file-formats 형식)는 `adtcore:abapLanguageVersion="cloudDevelopment"` 를 붙여 생성하고,
소스는 `PUT .../source/main` 에 `Content-Type: application/json` 으로 쓴다. 스키마는 `{컬렉션}/$schema`.
SAJC 의 `className` 은 생성 후 읽기 전용이지만 PUT JSON 으로 넣고 활성화하면 반영됨 (첫 활성화는 "Report or class is invalid" 로 실패, 재활성화 시 성공 — 2026-12-08 `ZCIH_APJ_DEMO`).
예시: `ABAP/ZCIH_APJ_DEMO/*.json`.
2026-12-18 `ZCIH_GSCM_BOM` 에서도 같은 SAJC 현상 재현 (JSON 재-PUT 후 활성화하면 성공).

**메시지 클래스 (2026-12-18)**: 생성 POST 본문의 `<mc:messages mc:msgno mc:msgtext/>` 는 **무시되고 헤더만 생긴다**
(이후 `MESSAGE … INTO` 가 `S:ZCIH_GSBOM:003 v1 v2` 같은 코드 문자열을 돌려줘서 알게 됨). 메시지는 객체 URI 에
lock → `PUT` (같은 Content-Type, 메시지 포함 전체 본문) → unlock 으로 넣는다 (바로 런타임 반영, activate 호출은 403 이지만 불필요).
또 stateful 세션에서 생성 POST 를 한 뒤 그 세션을 그냥 닫으면 객체가 "User … is currently editing" 으로 한동안 잠긴다
→ **생성과 메시지 PUT 을 같은 세션에서** 하거나, 세션 종료 전에 unlock.

**도구**: `tools/adt/adt_deploy.py` — `Adt().deploy(kind, name, desc, package, source)`(없으면 생성 후 쓰기), `write`, `activate([(kind, name)])`,
`classrun(cls)`, CLI `python tools/adt/adt_deploy.py deploy|activate|run ...`. kind: tabl ddls ddlx bdef clas srvd aplo sajc sajt.

## 2. 소스 쓰기
> ⚠️ **PUT 전에 시스템의 현재 소스(active/inactive)를 받아 레포 파일과 비교한다.** 다른 세션이 시스템에서 직접 고친 내용이 레포에 아직 없을 수 있고, PUT 은 include 전체를 덮어쓴다.
> (2026-11-09: 다른 세션이 추가한 `FRIENDS ltc_accept_order`·신용한도 체크를 덮어써 활성화 오류 → active 버전을 다시 PUT 해 복구)
> 조회: `GET {objuri}/includes/implementations?version=active` (또는 `inactive`, 클래스 main 은 `/source/main`).

1. `POST {objuri}?_action=LOCK&accessMode=MODIFY` (Accept `application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result`) → `<LOCK_HANDLE>`
2. `PUT {objuri}/source/main?lockHandle=...` (`text/plain; charset=utf-8`)
   - 클래스 로컬 타입(행위 풀 lhc_ 등): `{objuri}/includes/implementations`
3. `POST {objuri}?_action=UNLOCK&lockHandle=...`
- ZLOCAL 하위는 이송요청(corrNr) 불필요.

## 3. 활성화
`POST /sap/bc/adt/activation?method=activate&preauditRequested=true`, Content-Type `application/xml`
```xml
<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core">
  <adtcore:objectReference adtcore:uri="/sap/bc/adt/ddic/tables/zat_x" adtcore:name="ZAT_X"/>
</adtcore:objectReferences>
```
- 응답의 `<msg type="E|W">` 확인. 서로 참조하는 객체(root/child CDS, BDEF+행위풀)는 한 번에 활성화.
- 순서: 테이블 → CDS → BDEF + 행위 풀 → 인터페이스 BDEF.

## 3-1. 서비스 바인딩 생성·게시 (OData V4 UI)
```xml
<srvb:serviceBinding xmlns:srvb="http://www.sap.com/adt/ddic/ServiceBindings" xmlns:adtcore="http://www.sap.com/adt/core"
  adtcore:name="ZUI_X_O4" adtcore:type="SRVB/SVB" adtcore:description="..." adtcore:responsible="CB9980000051" adtcore:masterLanguage="EN">
  <adtcore:packageRef adtcore:name="ZCIH_XXX"/>
  <srvb:services srvb:name="ZUI_X_O4"><srvb:content srvb:version="0001"><srvb:serviceDefinition adtcore:name="ZUI_X"/></srvb:content></srvb:services>
  <srvb:binding srvb:type="ODATA" srvb:version="V4" srvb:category="0"><srvb:implementation adtcore:name="ZUI_X_O4"/></srvb:binding>
</srvb:serviceBinding>
```
- `category="0"` = UI, `"1"` = Web API. 생성 후 activate.
  - Web API 바인딩의 서비스 URL 은 `/srvd/` 대신 `/srvd_a2x/` (`/sap/opu/odata4/sap/<바인딩>/srvd_a2x/sap/<바인딩>/0001/`)
- 게시: `POST /sap/bc/adt/businessservices/odatav4/publishjobs?servicename=ZUI_X_O4&serviceversion=0001`
  본문 `<adtcore:objectReferences><adtcore:objectReference adtcore:type="SCSB/SVB" adtcore:name="ZUI_X_O4"/></adtcore:objectReferences>`
  - 응답이 프록시에서 502 로 끊겨도 실제로는 게시됨 → 바인딩 GET 의 `srvb:published="true"` 로 확인.
- 서비스 URL: `/sap/opu/odata4/sap/<바인딩명 소문자>/srvd/sap/<바인딩명 소문자>/0001/`
  (정확한 값은 `GET /sap/bc/adt/businessservices/odatav4/<바인딩명>?servicename=..&serviceversion=0001&srvdname=..` 의 `serviceUrl`)
- 게시 직후 몇 분간 `403 ... blocked by UCON` 이 날 수 있음 → 잠시 후 재시도하면 200 (UCON 허용 목록 반영 지연).
- 같은 SAML 세션(`adt_login.login()`)으로 OData 호출 가능. side effects 등은 `$metadata` 의 `SAP__common.SideEffects` 로 확인.

## 4. 실행 (if_oo_adt_classrun)
`POST /sap/bc/adt/oo/classrun/{CLASS}` (Accept `text/plain`) — 응답 charset 미지정이라 `r.content.decode('utf-8')` 로 읽을 것.

## 주의
- 패키지가 없는 상태에서 객체 생성 시 `S_ABPLNGVS` 권한 오류로 보임 → 실제 원인은 패키지 미존재.
- 런타임 덤프 목록: `GET /sap/bc/adt/runtime/dumps?$query=and( equals( user, CB9980000051 ) )` (Accept `application/atom+xml;type=feed`).
  각 entry 의 summary 에 HTML 요약(예외·위치), 상세는 entry 의 self 링크.
- 기타 조회: 현재 사용자 `GET /sap/bc/adt/core/http/systeminformation`, 이름 검색 `GET /sap/bc/adt/repository/informationsystem/search?operation=quickSearch&query=Z*`

## 4. 저장 없이 문법 체크 (check run)
기존 객체 URI 에 **편집 중인 소스를 base64 로 실어** 체크만 돌린다. 시스템의 소스·활성 상태는 바뀌지 않는다 (lock 불필요).
소스 안의 객체 이름은 URI 의 객체와 같아야 한다. 의존 객체(소비 뷰 등)가 쓰는 필드를 빼면 그 오류도 함께 나온다.
```
POST /sap/bc/adt/checkruns?reporters=abapCheckRun
Content-Type: application/vnd.sap.adt.checkobjects+xml
Accept: application/vnd.sap.adt.checkmessages+xml
```
```xml
<chkrun:checkObjectList xmlns:chkrun="http://www.sap.com/adt/checkrun" xmlns:adtcore="http://www.sap.com/adt/core">
 <chkrun:checkObject adtcore:uri="/sap/bc/adt/ddic/ddl/sources/zr_x" chkrun:version="inactive">
  <chkrun:artifacts><chkrun:artifact chkrun:contentType="text/plain; charset=utf-8" chkrun:uri="/sap/bc/adt/ddic/ddl/sources/zr_x/source/main">
   <chkrun:content>{base64 소스}</chkrun:content></chkrun:artifact></chkrun:artifacts>
 </chkrun:checkObject></chkrun:checkObjectList>
```
- 응답 `<chkrun:checkMessage chkrun:type="E|W" chkrun:shortText=... chkrun:code="SDDL_PARSER_MSG(061)">`, 위치는 `chkrun:uri` 의 `#start=행,열`.
- 장문: 메시지 안 `atom:link rel="http://www.sap.com/adt/relations/longtext"` 의 href 를 GET (HTML).
