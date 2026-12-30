# UI5 화면 설계기

컨설턴트가 UI5/Fiori 화면을 **끌어다 놓아 그리고**, 그 설계를 **AI 에게 넘겨 앱을 만들게** 하는 웹 도구.
화면에 보이는 것은 그림이 아니라 실제 UI5 컨트롤(OpenUI5 1.148.12)이다.

## 쓰는 순서
1. **템플릿 선택** — 목록+상세, 승인함, 단계별 등록, 대시보드, 기준정보, 리포트, 분할 화면, 빈 앱
2. **데이터** 탭 — 필드를 직접 입력하거나 엑셀 필드 목록 / OData `$metadata` 를 붙여넣기
3. **끌어다 놓기** — 필드를 표·폼·필터바에 놓으면 알맞은 요소로 바뀐다. 요소는 클릭해도 추가된다
4. **속성·동작** — 버튼과 행에 페이지 이동, 다이얼로그, RAP 액션을 연결. 화면으로 표현 못 할 규칙은 `AI에게 남길 메모`
5. **미리보기** — 조회, 편집, 저장, 이동을 직접 눌러 본다
6. **AI로 앱 만들기** — `AI 프롬프트 복사`(대화형 AI) 또는 `전체 패키지 받기`(코드 작업용 AI)

자주 쓰는 블록이나 페이지는 `템플릿으로 저장` 해 다른 설계에서 다시 쓸 수 있다.

## ZIP 내용
| 파일 | 용도 |
|---|---|
| `AI_SPEC.md` | AI 가 읽는 명세: 목적, 데이터 모델, 화면 흐름, 요소별 구성·동작·메모, FE 적합도, 미결 사항 |
| `design.json` | 설계 원본. 설계기에서 다시 열 수 있다 |
| `cds/*.ddlx.asddlxs` | `@UI` 메타데이터 확장 초안 |
| `prototype/webapp/` | 동작하는 UI5 프로토타입 (샘플 데이터) |

Claude Code 에는 ZIP 을 풀어 레포에 넣고 "`AI_SPEC.md` 대로 구현해줘" 라고 요청한다.

## 실행
빌드가 없다. 정적 서버로 폴더를 열면 된다 (UI5 는 `sdk.openui5.org` 에서 받는다).
```
python3 -m http.server 8000 -d ui5/ui-designer
```
CDN 없이 쓰려면 `node tools/bundle.js <폴더>` 로 UI5 를 포함한 배포본(약 14 MB)을 만든다.

## 테스트
```
export NODE_PATH=$(npm root -g)
node tests/e2e.js            # 56건, 6개 동시 실행. 인자로 이름 일부를 주면 그것만
node tests/touch.js          # 휴대폰 터치 7건
UXD_ROOT=<배포본> node tests/e2e.js   # 배포본 검증
```

## 구조
`js/core.js` 모델·저장·실행취소 / `types.js` 요소 정의와 XML 생성 / `canvas.js` 캔버스·끌어놓기 / `panels.js` 좌우 패널 / `dialogs.js` 다이얼로그·가져오기 / `runtime.js` 미리보기와 프로토타입 공용 런타임 / `spec.js` 명세·CDS·ZIP / `templates.js` 템플릿.
요소를 추가하려면 `types.js` 에 `props`·`slots`·`fe`·`xml` 을 정의하고 `UXD.palette` 에 넣는다.

## 한계
- `sap.fe` 와 스마트 컨트롤은 OpenUI5 에 없어 `sap.m`/`sap.f`/`sap.uxap` 로 같은 모양을 흉내 낸다. 실제 Fiori Elements 앱과 세부 간격은 다를 수 있다.
- 설계는 **브라우저에 저장**된다. 공유하거나 보관하려면 `design.json` 을 받는다. 동시 편집은 없다.
- CDS 초안은 메타데이터 확장까지다. 테이블·뷰·BDEF·서비스는 명세를 읽은 AI 가 만든다.
