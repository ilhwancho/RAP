# i-ERP 용 AI 개발 하네스 (VS Code Claude Code 익스텐션 + 사내 DeepSeek)

대상: S/4HANA Cloud Private Edition 2025 개발계, `DeepSeek-V4.1-Flash-1214` 사내 서버, Windows 개발 PC.
이 폴더의 내용을 고객사 레포 루트에 복사해서 쓴다. Python 3.10 이상이 필요하다.
엑셀 설계서 기능(`spec-check`, `spec-gen`)에만 `openpyxl` 이 필요하고 나머지는 추가 설치가 없다.

```text
├─ CLAUDE.md                  규칙, 명령, 스킬 안내
├─ .claude/
│  ├─ settings.json           권한 + 훅
│  ├─ skills/                 abap-design · abap-cds · abap-rap · abap-report · abap-change
│  └─ hooks/harness.py        수정 후 문법 체크, 완료 전 검증, 우회 차단
├─ .harness/                  접속·허용 패키지 설정, 검증 기록 (AI 수정 금지)
├─ docs/                      고객사 표준, CDS·RAP 노트, 설계 예시, 엑셀 설계서 양식
├─ src/                       ABAP 소스 (예시: 신용한도 체크)
├─ tools/adt/adt.py           get · check · create · deploy · test · atc · docu
├─ tools/spec-check, spec-gen 엑셀 설계서 검사 → CDS·UI·테스트 생성
├─ setup/                     PC·관리자 설정 예시, 모델 서버 점검
└─ tests/                     하네스 자체 테스트
```

## 시작 전 확인
- **SAP API 정책**: 2026년 정책은 AI 가 SAP API 를 스스로 호출하는 방식을 제한한다고 해석된다. ADT 사용 가능 여부를 SAP 또는 계약 담당에게 서면으로 확인한다.
- **Claude Code + 타사 모델**: Anthropic 은 Claude 이외 모델 연결을 지원하지 않는다. 검증한 익스텐션 버전을 고정하고 자동 업데이트를 끈다.

## 설치
1. `setup/user-settings.example.json` → `%USERPROFILE%\.claude\settings.json`. 주소·토큰·모델명을 채운다.
   - `CLAUDE_CODE_AUTO_COMPACT_WINDOW` 는 모델 서버의 최대 컨텍스트보다 작게 잡는다.
2. `python setup/model_test.py` → 네 항목이 모두 통과해야 다음으로 간다.
   - "도구 호출" 실패: 서버의 tool-call-parser 설정 문제
   - "Claude Code 요청 형태" 실패: 서버가 `thinking`, `output_config`, 대화 중간의 `system` 메시지를 처리하지 못함. 게이트웨이에서 변환해야 한다.
3. `setup/vscode-settings.example.json` 의 내용을 VS Code 사용자 설정에 추가한다.
4. `.harness/config.example.json` → `.harness/config.json`. 개발계 주소, client, 허용 패키지를 채운다.
5. Windows 사용자 환경변수 `ADT_USER`, `ADT_PASSWORD` 를 등록하고 VS Code 를 다시 시작한다. 사내 인증서는 `ADT_CA_BUNDLE` 에 PEM 경로를 넣는다.
6. `python tools/adt/adt.py doctor`
7. `docs/customer-standards.md` 의 예시 값을 고객사 표준으로 바꾼다. 접두어 `CIH` 는 문서·스킬 예시에도 있다.
8. 관리자: `setup/managed-settings.example.json` → `C:\Program Files\ClaudeCode\managed-settings.json`

`python` 이 PATH 에 있어야 한다. 없으면 **훅이 실행되지 않고 검증 없이 진행될 수 있다.** VS Code 에서 문법 오류가 있는 파일을 한 번 쓰게 해 보고 오류가 돌아오는지 확인한다.

## 첫 실습: 예시 배포
`src/` 의 신용한도 예시는 외부 의존이 없어 배포 시험에 쓸 수 있다. 샌드박스 패키지로 확인한 뒤 시스템과 `src/` 에서 지운다.
Claude 에게: `src 의 신용한도 예시를 이송 DEVK9xxxxx, 패키지 ZCIH_SANDBOX 로 생성하고 배포해줘`

## 동작
| 시점 | 하는 일 |
|---|---|
| ABAP 파일 수정 직후 | 저장 없이 문법 체크, 오류를 AI 에게 전달 |
| `create` | 사람 승인 → 패키지 확인 → 빈 객체 생성 |
| `deploy` | 사람 승인 → 패키지·이송·충돌 확인 → 문법 체크 → 저장 → 활성화 → Unit → ATC |
| AI 가 끝내려 할 때 | 검증 실패가 남아 있으면 되돌려 보냄. 3회 넘으면 멈추고 사람에게 넘김 |
| SAP 에 접속이 안 될 때 | 통과로 처리하지 않고 "검증 안 됨" 표시 |

ATC 는 수정 전부터 있던 지적은 표시만 하고, 새로 생긴 P1~P2 만 막는다. 테스트 코드의 지적은 표시만 한다 (`atc_fail_priority`).

## 한계
- 이송 생성·릴리스, 함수 그룹, 서비스 바인딩, 메시지 클래스, 리포트·DCL 의 신규 생성은 지원하지 않는다. 사람이 Eclipse 에서 한다.
- 로그인은 기본 인증만 된다. SSO 전용이면 `tools/adt/adt.py` 의 인증을 고쳐야 한다.
- 문법 체크는 함께 바꾸는 객체끼리의 참조를 모른다. 여러 객체를 배포할 때는 저장 후 일괄 활성화가 최종 판정이며, 실패하면 비활성 버전이 남는다.
- 명령 차단 훅은 실수 방지용이다. 실제 경계는 SAP 계정 권한(개발계 전용, 이송 릴리스 제외)과 방화벽이다.
- AI 가 실행하는 명령은 환경변수의 SAP 계정을 읽을 수 있다. 개인 계정이 아닌 권한이 제한된 개발 계정을 쓴다.

## 검증 상태
| 대상 | 확인한 것 |
|---|---|
| 실제 시스템 (Z5U, Public Cloud, 읽기 전용) | `doctor` `search` `get` `show` `docu` `check` `test` `atc`. 예시 소스와 설계서 생성물 문법 통과, Unit 13개 통과 |
| 모의 SAP 서버 | `create`, `deploy` 흐름과 거부 조건, 훅: `python -m unittest discover tests` |
| Claude Code CLI 2.1.358 (Linux) + 가짜 모델 | 훅, 권한 규칙, 모델명 전달 |
| **미검증** | 프라이빗 2025, 실제 `create`·`deploy`, 기본 인증, Windows, VS Code 익스텐션, 실제 DeepSeek 모델 |

`tools/spec-check`, `tools/spec-gen` 의 검사기·생성기와 엑셀 설계서는 브랜치 `claude/gracious-sagan-rta9lw`(0982131)에서 가져왔다. 원본을 고치면 함께 갱신한다.
