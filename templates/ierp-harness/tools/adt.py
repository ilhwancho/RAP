"""고객사 S/4HANA(프라이빗) 개발계용 ADT 도구. 파이썬 표준 라이브러리만 사용.

  python tools/adt.py doctor                         접속·설정 확인
  python tools/adt.py search "ZCL_SD*"               이름 검색
  python tools/adt.py get zcl_x.clas.abap ...        시스템 소스를 src/ 로 받기 (수정 전 필수)
  python tools/adt.py show CL_ABAP_TYPEDESCR         소스 출력만 (표준 객체 참고용, --type 으로 종류 지정)
  python tools/adt.py docu COMMIT ENTITIES           ABAP 키워드 문서 (--standard / --object)
  python tools/adt.py check src/zcl_x.clas.abap ...  저장 없이 문법 체크
  python tools/adt.py test  src/zcl_x.clas.abap ...  ABAP Unit (시스템의 활성 버전)
  python tools/adt.py atc   src/zcl_x.clas.abap ...  ATC (시스템의 활성 버전)
  python tools/adt.py deploy --tr <TR번호> src/...   체크→저장→활성화→Unit→ATC

파일명은 abapGit 규칙. 설정은 .harness/config.json, 계정은 환경변수 ADT_USER / ADT_PASSWORD.
종료코드: 0 통과, 1 검증 실패, 2 실행 불가(접속·설정·권한).
"""
import argparse
import base64
import fnmatch
import hashlib
import html
import http.cookiejar
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
STATE = ROOT / ".harness" / "state"
CORE = 'xmlns:adtcore="http://www.sap.com/adt/core"'

# 확장자 -> (종류, 컬렉션, 소스 경로)
KINDS = {
    ".clas.locals_imp.abap": ("clas", "oo/classes", "includes/implementations"),
    ".clas.locals_def.abap": ("clas", "oo/classes", "includes/definitions"),
    ".clas.macros.abap": ("clas", "oo/classes", "includes/macros"),
    ".clas.testclasses.abap": ("clas", "oo/classes", "includes/testclasses"),
    ".clas.abap": ("clas", "oo/classes", "source/main"),
    ".intf.abap": ("intf", "oo/interfaces", "source/main"),
    ".prog.abap": ("prog", "programs/programs", "source/main"),
    ".ddls.asddls": ("ddls", "ddic/ddl/sources", "source/main"),
    ".dcls.asdcls": ("dcls", "acm/dcl/sources", "source/main"),
    ".ddlx.asddlxs": ("ddlx", "ddic/ddlx/sources", "source/main"),
    ".bdef.asbdef": ("bdef", "bo/behaviordefinitions", "source/main"),
    ".srvd.srvdsrv": ("srvd", "ddic/srvd/sources", "source/main"),
    ".tabl.asddls": ("tabl", "ddic/tables", "source/main"),
}


class ToolError(Exception):
    """검증을 실행할 수 없음 (접속, 설정, 권한)."""


class CheckFailed(Exception):
    """검증은 실행됐고 결과가 실패."""


def config():
    path = ROOT / ".harness" / "config.json"
    if not path.exists():
        raise ToolError("설정 없음: .harness/config.example.json 을 config.json 으로 복사해 채우세요.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_state(name):
    path = STATE / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_state(name, data):
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def norm(text):
    return text.lstrip("\ufeff").replace("\r\n", "\n").rstrip("\n") + "\n"


def digest(text):
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()


class Source:
    """src/ 의 파일 하나와 그에 대응하는 ADT 주소."""

    def __init__(self, path):
        name = Path(path).name
        ext = next((e for e in KINDS if name.lower().endswith(e)), None)
        if not ext:
            raise ToolError(f"지원하지 않는 파일명: {name} (지원: {', '.join(KINDS)})")
        self.kind, collection, part = KINDS[ext]
        self.ext = ext
        self.stem = name[: -len(ext)].lower()
        self.name = self.stem.replace("#", "/").upper()
        self.uri = f"/sap/bc/adt/{collection}/{urllib.parse.quote(self.name.lower(), safe='')}"
        self.src_uri = f"{self.uri}/{part}"
        self.path = Path(path)

    @property
    def key(self):
        return self.stem + self.ext

    def text(self):
        try:
            return norm(self.path.read_text(encoding="utf-8"))
        except OSError as e:
            raise ToolError(f"파일을 읽을 수 없음: {self.path} ({e.strerror})")


def with_siblings(paths):
    """같은 객체의 다른 include 파일도 함께 묶는다 (main 과 로컬 클래스를 같이 체크)."""
    found = {}
    for s in map(Source, paths):
        s.text()
        for p in sorted(s.path.parent.iterdir()):
            if any(p.name.lower().endswith(e) for e in KINDS):
                o = Source(p)
                if o.uri == s.uri:
                    found[o.key] = o
    return list(found.values())


def by_object(sources):
    groups = {}
    for s in sources:
        groups.setdefault(s.uri, []).append(s)
    return groups


class Adt:
    def __init__(self):
        self.cfg = config()
        self.host = self.cfg["host"].rstrip("/")
        self.client = str(self.cfg["client"])
        cookie = os.environ.get("ADT_COOKIE")
        user, pw = os.environ.get("ADT_USER"), os.environ.get("ADT_PASSWORD")
        if not cookie and not (user and pw):
            raise ToolError("환경변수 ADT_USER, ADT_PASSWORD 가 필요합니다.")
        self.auth = ({"Cookie": cookie} if cookie else
                     {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()})
        ctx = ssl.create_default_context(cafile=os.environ.get("ADT_CA_BUNDLE") or None)
        handlers = [urllib.request.HTTPSHandler(context=ctx)]
        if not cookie:
            handlers.append(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.opener = urllib.request.build_opener(*handlers)
        self.token = None

    def call(self, method, path, /, body=None, ctype=None, accept="*/*", stateful=False, ok404=False, **params):
        if method != "GET" and not self.token:
            self.call("GET", "/sap/bc/adt/discovery", accept="application/atomsvc+xml")
            if not self.token:
                raise ToolError("CSRF 토큰을 받지 못했습니다.")
        params["sap-client"] = self.client
        headers = {**self.auth, "Accept": accept, "X-CSRF-Token": self.token or "Fetch",
                   "X-sap-adt-sessiontype": "stateful" if stateful else "stateless"}
        if ctype:
            headers["Content-Type"] = ctype
        data = body.encode("utf-8") if body is not None else (b"" if method != "GET" else None)
        req = urllib.request.Request(f"{self.host}{path}?{urllib.parse.urlencode(params)}",
                                     data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=self.cfg.get("timeout", 120)) as r:
                token = r.headers.get("x-csrf-token")
                if token and token.lower() not in ("required", "fetch"):
                    self.token = token
                text = r.read().decode("utf-8", "replace")
                if "text/html" in (r.headers.get("content-type") or "") and "html" not in accept:
                    raise ToolError("ADT 대신 로그인 화면이 왔습니다. 기본 인증이 막혔는지 확인하세요.")
                return text
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            text = e.read().decode("utf-8", "replace")
            msg = re.search(r"<(?:\w+:)?(?:localizedMessage|message)[^>]*>([^<]+)<", text)
            raise ToolError(f"{method} {path} → HTTP {e.code}: {html.unescape(msg.group(1)) if msg else text[:300]}")
        except (urllib.error.URLError, OSError) as e:
            raise ToolError(f"SAP 접속 실패: {e}")

    def read(self, source):
        text = self.call("GET", source.src_uri, accept="text/plain", ok404=True)
        return None if text is None else norm(text)

    def package(self, uri):
        text = self.call("GET", uri, ok404=True)
        if text is None:
            return None
        ref = re.search(r"<adtcore:packageRef\b[^>]*>", text)
        name = ref and re.search(r'adtcore:name="([^"]+)"', ref.group(0))
        return html.unescape(name.group(1)).upper() if name else ""

    def check(self, sources):
        objs = []
        for uri, group in by_object(sources).items():
            arts = "".join(
                f'<chkrun:artifact chkrun:contentType="text/plain; charset=utf-8" chkrun:uri={quoteattr(s.src_uri)}>'
                f"<chkrun:content>{base64.b64encode(s.text().encode()).decode()}</chkrun:content></chkrun:artifact>"
                for s in group)
            objs.append(f'<chkrun:checkObject adtcore:uri={quoteattr(uri)} chkrun:version="inactive">'
                        f"<chkrun:artifacts>{arts}</chkrun:artifacts></chkrun:checkObject>")
        text = self.call("POST", "/sap/bc/adt/checkruns",
                         '<?xml version="1.0" encoding="UTF-8"?><chkrun:checkObjectList '
                         f'xmlns:chkrun="http://www.sap.com/adt/checkrun" {CORE}>{"".join(objs)}</chkrun:checkObjectList>',
                         "application/vnd.sap.adt.checkobjects+xml", "application/vnd.sap.adt.checkmessages+xml",
                         reporters="abapCheckRun")
        root = ET.fromstring(text)
        reports = [e for e in root.iter() if local(e.tag) == "checkReport"]
        done = {attrs(e).get("triggeringUri", "").lower() for e in reports if attrs(e).get("status") == "processed"}
        missing = [u for u in by_object(sources) if u.lower() not in done]
        if missing:
            why = "; ".join(attrs(e).get("statusText", "") for e in reports)
            raise ToolError(f"문법 체크가 실행되지 않음: {', '.join(missing)} {why}")
        out = []
        for e in root.iter():
            if local(e.tag) == "checkMessage":
                a = attrs(e)
                out.append((a.get("type", "E"), f"{where(a.get('uri', ''))} {a.get('shortText', '')}"))
        return out

    def objects(self, uris):
        return "".join(f"<adtcore:objectReference adtcore:uri={quoteattr(u)}/>" for u in uris)

    def unit(self, uris):
        text = self.call(
            "POST", "/sap/bc/adt/abapunit/testruns",
            '<?xml version="1.0" encoding="UTF-8"?><aunit:runConfiguration xmlns:aunit="http://www.sap.com/adt/aunit">'
            '<external><coverage active="false"/></external><options><uriType value="semantic"/>'
            '<testDeterminationStrategy sameProgram="true" assignedTests="false" appendAssignedTestsPreview="true"/>'
            '<testRiskLevels harmless="true" dangerous="false" critical="false"/>'
            '<testDurations short="true" medium="true" long="false"/><withNavigationUri enabled="true"/></options>'
            f'<adtcore:objectSets {CORE}><objectSet kind="inclusive"><adtcore:objectReferences>{self.objects(uris)}'
            "</adtcore:objectReferences></objectSet></adtcore:objectSets></aunit:runConfiguration>",
            "application/vnd.sap.adt.abapunit.testruns.config.v4+xml",
            "application/vnd.sap.adt.abapunit.testruns.result.v2+xml")
        root = ET.fromstring(text)
        count = sum(local(e.tag) == "testMethod" for e in root.iter())
        fails = []

        def walk(e, name):
            if local(e.tag) in ("testClass", "testMethod"):
                name = f"{name} {attrs(e).get('name', '')}".strip()
            if local(e.tag) == "alert" and attrs(e).get("severity") != "tolerable":
                texts = [t for d in e.iter() if (t := attrs(d).get("text") or (d.text or "").strip())]
                fails.append(f"{name}: {' / '.join(texts)}")
            for c in e:
                walk(c, name)
        walk(root, "")
        return count, fails

    def atc(self, uris):
        variant = self.cfg.get("atc_variant")
        if not variant:
            text = self.call("GET", "/sap/bc/adt/atc/customizing", accept="application/xml")
            m = re.search(r'name="systemCheckVariant" value="([^"]+)"', text)
            if not m:
                raise ToolError("ATC 기본 변형을 찾지 못함. config.json 의 atc_variant 를 지정하세요.")
            variant = m.group(1)
        wl = self.call("POST", "/sap/bc/adt/atc/worklists", accept="text/plain", checkVariant=variant).strip()
        self.call("POST", "/sap/bc/adt/atc/runs",
                  '<?xml version="1.0" encoding="UTF-8"?><atc:run maximumVerdicts="100" '
                  f'xmlns:atc="http://www.sap.com/adt/atc"><objectSets {CORE}><objectSet kind="inclusive">'
                  f"<adtcore:objectReferences>{self.objects(uris)}</adtcore:objectReferences></objectSet></objectSets></atc:run>",
                  "application/xml", "application/xml", worklistId=wl)
        root = ET.fromstring(self.call("GET", f"/sap/bc/adt/atc/worklists/{wl}", accept="application/atc.worklist.v1+xml"))
        if attrs(root).get("objectSetIsComplete") != "true":
            raise ToolError("ATC 가 끝까지 실행되지 않았습니다.")
        out = []
        for e in root.iter():
            if local(e.tag) == "finding":
                a = attrs(e)
                out.append((int(a.get("priority") or 1),
                            f"{where(a.get('location', ''))} {a.get('checkTitle', '')}: {a.get('messageTitle', '')}"))
        return variant, out

    def lock(self, uri):
        text = self.call("POST", uri, stateful=True, _action="LOCK", accessMode="MODIFY",
                         accept="application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result")

        def tag(n):
            m = re.search(rf"<{n}>([^<]*)</{n}>", text)
            return html.unescape(m.group(1)).strip() if m else ""
        if not tag("LOCK_HANDLE"):
            raise ToolError(f"잠금 실패: {uri}")
        return tag("LOCK_HANDLE"), tag("CORRNR")

    def activate(self, objs):
        refs = "".join(f"<adtcore:objectReference adtcore:uri={quoteattr(u)} adtcore:name={quoteattr(n)}/>"
                       for u, n in objs)
        text = self.call("POST", "/sap/bc/adt/activation", f'<?xml version="1.0" encoding="UTF-8"?>'
                         f"<adtcore:objectReferences {CORE}>{refs}</adtcore:objectReferences>",
                         "application/xml", "application/xml", method="activate", preauditRequested="true")
        if not text.strip():
            return []
        root = ET.fromstring(text)
        errs = []
        for e in root.iter():
            a = attrs(e)
            if local(e.tag) == "msg" and a.get("type") in ("E", "A", "X"):
                errs.append(f"{a.get('objDescr', '')} {' '.join(t.strip() for t in e.itertext() if t.strip())}")
            if local(e.tag) == "properties" and a.get("activationExecuted") == "false" and not errs:
                errs.append("활성화가 실행되지 않음")
        if any(local(e.tag) == "inactiveObjects" for e in root.iter()):
            errs.append("함께 활성화해야 할 비활성 객체가 남아 있음")
        return errs


def local(tag):
    return tag.rsplit("}", 1)[-1]


def attrs(e):
    return {local(k): v for k, v in e.attrib.items()}


def where(uri):
    path, _, frag = uri.partition("#")
    pos = re.search(r"start=(\d+)", frag)
    parts = path.split("/")
    name = parts[-3] if len(parts) > 3 and parts[-2] in ("source", "includes") else parts[-1]
    part = "" if parts[-1] in ("main", name) else f"({parts[-1]})"
    return f"{urllib.parse.unquote(name).upper()}{part}{':' + pos.group(1) if pos else ''}"


def mark(sources, step, ok):
    """이 내용(hash)이 어떤 검증을 통과했는지 기록. Stop 훅이 읽는다."""
    data = load_state("verified.json")
    for s in sources:
        h = digest(s.text())
        rec = data.get(s.key)
        if not rec or rec["hash"] != h:
            # 배포 실패는 소스를 고쳐도 다시 배포에 성공할 때까지 남긴다
            rec = {"hash": h, **({"deploy": False} if rec and rec.get("deploy") is False else {})}
        rec[step] = ok
        data[s.key] = rec
    save_state("verified.json", data)


def do_check(adt, sources):
    msgs = adt.check(sources)
    errors = [m for t, m in msgs if t in ("E", "A", "X")]
    for t, m in msgs:
        print(f"[{t}] {m}")
    mark(sources, "check", not errors)
    if errors:
        raise CheckFailed(f"문법 오류 {len(errors)}건")
    print(f"문법 체크 통과: {', '.join(s.key for s in sources)}")


def atc_keys(found):
    """줄번호를 뺀 ATC 지적 (수정으로 줄이 밀려도 같은 지적으로 본다)."""
    return Counter(re.sub(r"^(\S+?):\d+ ", r"\1 ", f) for _, f in found)


def do_verify(adt, sources, steps, known=None):
    """시스템 활성 버전에 대한 Unit/ATC. known: 수정 전부터 있던 ATC 지적."""
    groups = by_object(sources)
    problems = []
    if "test" in steps:
        uris = [u for u, g in groups.items() if g[0].kind in ("clas", "prog")]
        count, fails = adt.unit(uris) if uris else (0, [])
        for f in fails:
            print(f"[UNIT] {f}")
        print(f"ABAP Unit: 테스트 {count}개, 실패 {len(fails)}건" + (" ← 테스트가 없습니다" if not count else ""))
        if fails:
            problems.append("ABAP Unit 실패")
    if "atc" in steps:
        limit = int(adt.cfg.get("atc_fail_priority", 2))
        variant, found = adt.atc(list(groups))
        left, bad = Counter(known or {}), 0
        for p, f in sorted(found):
            key = next(iter(atc_keys([(p, f)])))
            old = left[key] > 0
            left[key] -= 1
            bad += p <= limit and not old
            print(f"[ATC P{p}{' 기존' if old else ''}] {f}")
        print(f"ATC({variant}): 지적 {len(found)}건, 그중 차단 대상(P1~P{limit}, 기존 지적 제외) {bad}건")
        if bad:
            problems.append("ATC 지적")
    if problems:
        raise CheckFailed(", ".join(problems))


def do_get(adt, names):
    base = load_state("base.json")
    for n in names:
        s = Source(SRC / Path(n).name)
        text = adt.read(s)
        if text is None:
            raise ToolError(f"시스템에 없음: {s.key} (새 객체는 사람이 Eclipse 에서 먼저 생성)")
        if s.path.exists() and digest(s.text()) not in (digest(text), base.get(s.key)):
            raise ToolError(f"{s.key} 에 배포하지 않은 로컬 수정이 있어 덮어쓰지 않았습니다. 사람에게 확인하세요.")
        SRC.mkdir(exist_ok=True)
        s.path.write_text(text, encoding="utf-8", newline="\n")
        base[s.key] = digest(text)
        save_state("base.json", base)
        print(f"src/{s.key} ({text.count(chr(10))}줄)")


def do_deploy(adt, paths, tr):
    if not re.fullmatch(r"[A-Z0-9]{3}K\d{6}", tr or ""):
        raise ToolError("이송 번호가 필요합니다: --tr DEVK900123 (사람이 만든 번호)")
    sources = with_siblings(paths)
    groups = by_object(sources)
    allowed = [p.upper() for p in adt.cfg.get("allowed_packages", [])]
    base = load_state("base.json")
    for uri, group in groups.items():
        pkg = adt.package(uri)
        if pkg is None:
            raise ToolError(f"{group[0].name}: 시스템에 없음. 사람이 Eclipse 에서 먼저 생성하세요.")
        if not any(fnmatch.fnmatchcase(pkg, p) for p in allowed):
            raise ToolError(f"{group[0].name}: 패키지 {pkg or '?'} 는 허용 목록에 없습니다.")
    changed = []
    for s in sources:
        now = adt.read(s)
        if now is None:
            raise ToolError(f"{s.key}: 시스템에 이 include 가 없습니다. 사람이 Eclipse 에서 먼저 생성하세요.")
        if digest(now) == digest(s.text()):
            continue
        if base.get(s.key) != digest(now):
            raise ToolError(f"{s.key}: 받은 뒤 시스템 소스가 바뀌었거나 get 하지 않았습니다. 덮어쓰지 않고 중단합니다.")
        changed.append(s)
    do_check(adt, sources)
    # 수정 전 ATC 지적을 기억한다. 배포가 끝까지 성공할 때까지 유지해야 재시도 때 새 지적이 '기존'이 되지 않는다.
    atc_base = load_state("atc_base.json")
    for uri in groups:
        if uri not in atc_base:
            atc_base[uri] = atc_keys(adt.atc([uri])[1])
    save_state("atc_base.json", atc_base)
    for uri, group in by_object(changed).items():
        handle, corr = adt.lock(uri)
        try:
            if corr and corr != tr:
                raise ToolError(f"{group[0].name}: 이미 다른 이송 {corr} 에 있습니다.")
            for s in group:
                # 잠근 뒤 다시 비교해 확인과 저장 사이의 변경을 막는다
                if digest(adt.read(s) or "") != base[s.key]:
                    raise ToolError(f"{s.key}: 저장 직전에 시스템 소스가 바뀌었습니다.")
                adt.call("PUT", s.src_uri, s.text(), "text/plain; charset=utf-8", stateful=True,
                         lockHandle=handle, corrNr=tr)
                base[s.key] = digest(s.text())
                save_state("base.json", base)
                print(f"저장: {s.key} → {tr}")
        finally:
            adt.call("POST", uri, stateful=True, _action="UNLOCK", lockHandle=handle)
    errs = adt.activate([(u, g[0].name) for u, g in groups.items()])
    if errs:
        mark(sources, "deploy", False)
        print("\n".join(f"[활성화] {e}" for e in errs))
        raise CheckFailed("활성화 실패 (비활성 버전으로 저장된 상태)")
    print("활성화 완료")
    mark(sources, "deploy", False)  # Unit/ATC 까지 통과해야 True
    do_verify(adt, sources, ("test", "atc"), sum((Counter(atc_base[u]) for u in groups), Counter()))
    mark(sources, "deploy", True)
    save_state("atc_base.json", {u: k for u, k in atc_base.items() if u not in groups})
    print("배포 검증 통과. 이송 릴리스는 사람이 합니다.")


def do_docu(adt, words, standard, obj):
    params = {"version": "X" if standard else "5"}
    if obj:
        params.update({"sap-language": "EN", "object": words})
    else:
        params.update({"format": "eclipse", "language": "EN", "query": words})
    text = adt.call("GET", "/sap/bc/adt/docu/abap/langu", accept="application/vnd.sap.adt.docu.v1+html", **params)
    links = dict(re.findall(r'href="adtcom:[^"]*object=(\w+)[^"]*"[^>]*>(.*?)</a>', text, re.S))
    body = re.sub(r"(?s)<(script|style|head)\b.*?</\1>", "", text)
    body = re.sub(r"(?i)<br\s*/?>|</(p|div|h\d|li|tr|pre)>", "\n", body)
    noise = {"ABAP Keyword Documentation", "Select VersionStandard ABAPABAP Cloud", "Mail Feedback", "Open in Browser"}
    lines = [ln.strip() for ln in html.unescape(re.sub(r"<[^>]+>", "", body)).splitlines()
             if ln.strip() and ln.strip() not in noise]
    if not obj and links and len(lines) < 40:
        print("검색 결과 (docu <ID> --object 로 본문 조회):")
        for oid, title in links.items():
            print(f"  {oid.upper():40} {html.unescape(re.sub(r'<[^>]+>', '', title)).strip()}")
    else:
        print("\n".join(lines))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["doctor", "search", "get", "show", "docu", "check", "test", "atc", "deploy"])
    p.add_argument("args", nargs="*")
    p.add_argument("--tr", help="deploy: 이송 번호")
    p.add_argument("--type", default="clas", choices=sorted({k[0] for k in KINDS.values()}), help="show: 객체 종류")
    p.add_argument("--standard", action="store_true", help="docu: Standard ABAP 문서")
    p.add_argument("--object", action="store_true", help="docu: 인자를 문서 ID 로 취급")
    a = p.parse_args(argv)
    if a.cmd != "doctor" and not a.args:
        p.error("대상을 지정하세요")
    try:
        adt = Adt()
        if a.cmd == "doctor":
            adt.call("GET", "/sap/bc/adt/discovery", accept="application/atomsvc+xml")
            print(f"접속 OK: {adt.host} client {adt.client}\n허용 패키지: {adt.cfg.get('allowed_packages')}")
        elif a.cmd == "search":
            for q in a.args:
                text = adt.call("GET", "/sap/bc/adt/repository/informationsystem/search", accept="application/xml",
                                operation="quickSearch", query=q, maxResults="50")
                for e in ET.fromstring(text).iter():
                    if local(e.tag) == "objectReference":
                        x = attrs(e)
                        print(f"{x.get('name', ''):32} {x.get('type', ''):8} {x.get('packageName', ''):20} {x.get('description', '')}")
        elif a.cmd == "get":
            do_get(adt, a.args)
        elif a.cmd == "show":
            ext = next(e for e, k in KINDS.items() if k[0] == a.type and k[2] == "source/main")
            for n in a.args:
                text = adt.read(Source(n.replace("/", "#") + ext))
                if text is None:
                    raise ToolError(f"시스템에 없음: {n} ({a.type})")
                print(text)
        elif a.cmd == "docu":
            do_docu(adt, " ".join(a.args), a.standard, a.object)
        elif a.cmd == "check":
            do_check(adt, with_siblings(a.args))
        elif a.cmd in ("test", "atc"):
            do_verify(adt, [Source(x) for x in a.args], (a.cmd,))
        else:
            do_deploy(adt, a.args, a.tr)
    except CheckFailed as e:
        print(f"실패: {e}", file=sys.stderr)
        return 1
    except (ToolError, ET.ParseError, KeyError, json.JSONDecodeError) as e:
        print(f"실행 불가: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
