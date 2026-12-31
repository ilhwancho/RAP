---
name: abap-analyze
description: 클래식 ABAP 프로그램(리포트·INCLUDE·함수·클래스)을 분석해 Excel 프로그램 분석서와 RAP 전환 검토를 만든다. "이 ABAP 분석해줘", "분석서 뽑아줘", "RAP 으로 바꿀 수 있어?" 같은 요청에 사용.
---
# ABAP 프로그램 분석서 만들기

1. **소스 준비**: `ABAP/<이름>/src/` 에 INCLUDE 별 파일로 둔다 (`<객체명>.prog.abap`). 붙여 넣은 코드도 저장한다.
   Z5U 객체는 `tools/adt/adt_source.py get`. INCLUDE 가 빠졌으면 추측하지 말고 요청한다.
2. **사실 추출**: `python tools/abap-analysis/scan.py <src>` — 테이블·함수·트랜잭션 목록. 동적 SQL·동적 호출은 못 잡으니 직접 찾는다.
3. **소스를 전부 읽고** `ABAP/<이름>/analysis.json` 작성. 구조는 `ABAP/ZCIH_LEGACY_SAMPLE/analysis.json` 을 따른다.
   - 위치는 줄 번호가 아니라 `"파일|그 줄에 있는 문구"` (소스에 1번만 나오는 문구).
   - `target` 은 `cds:`/`bdef:` + 대체 객체. 필드가 실제로 있는지 `tools/adt/cds_view.py <CDS> --source-only` 로 확인한다.
   - `findings` 는 실제 동작 문제만. `sy-subrc` 가 PERFORM·COMMIT 뒤에 덮이는지, 커밋 단위, 권한, 하드코딩, LOOP 안 SELECT 를 꼭 본다.
     문법 동작은 `adt_source.py docu` 로 확인한다. 하드코딩된 코드값은 Z5U 데이터에 있는지 조회한다.
   - `rap` 의 `decision` 에는 사람이 정해야 할 것만 적는다.
4. **생성**: `python tools/abap-analysis/build_report.py <json> <src> ABAP/<이름>/<프로그램>_분석서.xlsx`
   - 검증 실패 시 JSON 을 고친다. 검증을 우회하지 않는다.
5. 파일을 보내고, 심각도 높은 발견 사항과 결정할 것만 요약한다. **RAP 객체 생성은 설계안을 확인받은 뒤에** 시작한다.
