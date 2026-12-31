"""분석 JSON + ABAP 소스 → 검증 → 프로그램 분석서(.xlsx).

사용법: python tools/abap-analysis/build_report.py <분석.json> <소스 폴더> <출력.xlsx> [--offline]

검증 (하나라도 틀리면 파일을 만들지 않고 종료):
- 위치는 JSON 에 줄 번호 대신 "파일|그 줄에 있는 문구" 로 적는다. 소스에 정확히 1번 나와야 하고, 줄 번호는 여기서 계산한다.
- scan.py 가 찾은 테이블(CRUD 포함)·함수·트랜잭션 등이 분석에 모두 있어야 한다.
--offline: Z5U 릴리스 상태 조회를 건너뛴다.
"""
import json
import os
import re
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scan import load, scan  # noqa: E402

HEAD = PatternFill("solid", fgColor="1F3864")
LABEL = PatternFill("solid", fgColor="D9E2F3")
TONE = {k: PatternFill("solid", fgColor=c) for k, c in {
    "높음": "F8CBAD", "중간": "FFE699", "낮음": "E2EFDA", "사용 불가": "F8CBAD", "사용 가능": "E2EFDA"}.items()}
LINE = Border(*[Side(style="thin", color="BFBFBF")] * 4)
FONT = "맑은 고딕"
USABLE = {"RELEASED": "사용 가능", "DEPRECATED": "사용 가능(폐기 예정)", "NOT_FOUND": "시스템에 없음"}


class Checker:
    def __init__(self, files):
        self.files, self.errors = files, []

    def ref(self, r):
        """'파일|문구' → '파일:줄'. 여러 개면 리스트."""
        if isinstance(r, list):
            return "\n".join(self.ref(x) for x in r)
        f, text = r.split("|", 1)
        hits = [i for i, l in enumerate(self.files.get(f, []), 1) if re.search(r"(?<!\w)" + re.escape(text), l)]
        if len(hits) != 1:
            self.errors.append(f"위치 '{r}': {len(hits)}번 나옴 (1번이어야 함)")
            return r
        return f"{f}:{hits[0]}"

    def coverage(self, facts, a):
        have = {("table", t["name"]): t["crud"] for t in a["tables"]}
        have.update({(c["kind"], c["name"]): "" for c in a["calls"]})
        for x in facts:
            key = (x["kind"], x["name"])
            if key not in have:
                self.errors.append(f"분석 누락: {key} {x['refs']}")
            elif x["kind"] == "table" and set(x["crud"]) != set(have[key]):
                self.errors.append(f"CRUD 불일치: {x['name']} 소스={x['crud']} 분석={have[key]}")
        real = {(x["kind"], x["name"]) for x in facts}
        self.errors += [f"소스에 없는 항목: {k}" for k in have if k not in real]


def sheet(wb, title, headers, rows, widths, note=None):
    ws = wb.create_sheet(title)
    top = 1
    if note:
        ws.cell(1, 1, note).font = Font(name=FONT, size=9, italic=True, color="595959")
        top = 3
    for c, (h, w) in enumerate(zip(headers, widths), 1):
        x = ws.cell(top, c, h)
        x.font, x.fill, x.border = Font(name=FONT, bold=True, color="FFFFFF"), HEAD, LINE
        x.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = w
    for r, row in enumerate(rows, top + 1):
        for c, v in enumerate(row, 1):
            x = ws.cell(r, c, v)
            x.font, x.border = Font(name=FONT, size=10), LINE
            x.alignment = Alignment(wrap_text=True, vertical="top")
            if v in TONE:
                x.fill = TONE[v]
        lines = max(sum(-(-max(1, sum(2 if ord(ch) > 0x2E7F else 1 for ch in p)) // max(1, w - 2))
                        for p in str(v or "").split("\n")) for v, w in zip(row, widths))
        ws.row_dimensions[r].height = min(400, 16 * lines + 4)
    ws.freeze_panes = ws.cell(top + 1, 1)
    ws.auto_filter.ref = f"A{top}:{get_column_letter(len(headers))}{top + len(rows)}"
    page(ws)
    return ws


def page(ws):
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", 9
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def cover(wb, a, files):
    ws = wb.active
    ws.title = "1_개요"
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 18, 105
    ws["A1"] = f"{a['program']} 프로그램 분석서"
    ws["A1"].font = Font(name=FONT, size=16, bold=True, color="1F3864")
    bullets = lambda xs: "\n".join("• " + x for x in xs)  # noqa: E731
    rows = [("프로그램명", a["title"]), ("유형", a["type"]), ("목적", a["purpose"]), ("입력", bullets(a["input"])),
            ("처리", bullets(a["process"])), ("출력", bullets(a["output"])),
            ("소스", bullets(f"{f} ({len(l)}줄)" for f, l in files.items())),
            ("발견 사항", " / ".join(f"{s} {sum(x['severity'] == s for x in a['findings'])}건" for s in ("높음", "중간", "낮음"))),
            ("RAP 전환 요약", a["rap_summary"])]
    for r, (k, v) in enumerate(rows, 3):
        for c, x in ((1, k), (2, v)):
            cell = ws.cell(r, c, x)
            cell.font, cell.border = Font(name=FONT, size=10, bold=c == 1), LINE
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 1).fill = LABEL
        ws.row_dimensions[r].height = 4 + 16 * sum(
            -(-max(1, sum(2 if ord(ch) > 0x2E7F else 1 for ch in p)) // 100) for p in v.split("\n"))
    page(ws)


def main():
    offline = "--offline" in sys.argv
    spec, src, out = [x for x in sys.argv[1:] if not x.startswith("--")]
    a = json.load(open(spec, encoding="utf-8"))
    files = load(src)
    ck = Checker(files)
    ck.coverage(scan(files), a)
    R = ck.ref
    flow = [(i, x["event"], x["routine"], x["desc"], x.get("tables", ""), R(x["ref"])) for i, x in enumerate(a["flow"], 1)]
    db = [(i, x["stmt"], x["table"], x["condition"], x["fields"], R(x["ref"]), x.get("note", "")) for i, x in enumerate(a["db"], 1)]
    ui = [(x["kind"], x["name"], x["desc"], R(x["ref"])) for x in a["ui"]]
    finds = [(i, x["severity"], x["title"], x["detail"], R(x["ref"])) for i, x in enumerate(a["findings"], 1)]
    srcrefs = {(x["kind"], x["name"]): "\n".join(x["refs"]) for x in scan(files)}
    if ck.errors:
        sys.exit("검증 실패:\n- " + "\n- ".join(ck.errors))

    state = {}
    if not offline:
        from api_release import lookup_all
        want = [("table", t["name"]) for t in a["tables"]]
        want += [(c["kind"], c["name"]) for c in a["calls"] if c["kind"] in ("function", "class")]
        want += [tuple(t.split(":")) for x in a["tables"] + a["calls"] for t in x.get("target", [])]
        state = lookup_all(want)

    def st(kind, name):
        s = state.get(f"{kind}:{name}")
        return "미조회" if s is None and kind in ("table", "function", "class") else \
            "" if s is None else USABLE.get(s["state"], "사용 불가")

    def target(x):
        t = [f"{n.split(':')[1]} ({st(*n.split(':'))})" for n in x.get("target", [])]
        return "\n".join(t + ([x["target_note"]] if x.get("target_note") else []))

    wb = Workbook()
    cover(wb, a, files)
    sheet(wb, "2_처리흐름", ["순서", "이벤트", "루틴", "처리 내용", "테이블", "소스 위치"], flow, [7, 24, 20, 70, 24, 32])
    note = "Z5U 상태 = ABAP Cloud(C1) 사용 가능 여부를 시스템에서 조회한 값"
    sheet(wb, "3_테이블", ["테이블", "설명", "CRUD", "사용 필드", "Z5U 상태", "대체 객체 (상태)", "소스 위치"],
          [(t["name"], t["desc"], t["crud"], t["fields"], st("table", t["name"]), target(t), srcrefs["table", t["name"]])
           for t in a["tables"]], [16, 22, 8, 46, 16, 42, 32], note)
    sheet(wb, "4_DB접근", ["No", "구문", "테이블", "조건", "읽는/쓰는 필드", "소스 위치", "비고"], db, [6, 14, 18, 52, 44, 32, 34])
    sheet(wb, "5_호출", ["종류", "이름", "용도", "Z5U 상태", "대체 방법 (상태)", "소스 위치"],
          [(c["kind"], c["name"], c["desc"], st(c["kind"], c["name"]), target(c), srcrefs[c["kind"], c["name"]])
           for c in a["calls"]], [13, 30, 44, 18, 48, 32], note)
    sheet(wb, "6_화면", ["종류", "이름", "설명", "소스 위치"], ui, [18, 26, 80, 32])
    sheet(wb, "7_발견사항", ["No", "심각도", "제목", "내용", "소스 위치"], finds, [6, 10, 40, 90, 32])
    sheet(wb, "8_RAP전환", ["원본 기능", "RAP 에서 옮길 곳", "난이도", "이유 / 주의점", "사람이 결정할 것"],
          [(x["source"], x["target"], x["level"], x["reason"], x.get("decision", "")) for x in a["rap"]], [34, 50, 10, 60, 46])
    wb.save(out)
    print(f"{out}: 위치 {len(flow) + len(db) + len(ui) + len(finds)}행, 테이블 {len(a['tables'])}개, 호출 {len(a['calls'])}개 검증 통과")


if __name__ == "__main__":
    main()
