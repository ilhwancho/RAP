"""ADT 로 개발 객체 생성·소스 쓰기·활성화·실행 (docs/adt-object-deploy.md 절차의 스크립트 버전).

사용 (python):
    from adt_deploy import Adt
    a = Adt()
    a.ensure_package("ZCIH_X", "desc")
    a.deploy("ddls", "ZI_X", "desc", "ZCIH_X", source)      # 없으면 생성, 소스 PUT
    a.activate([("ddls", "ZI_X")])                         # [(kind, name)] → 메시지 목록
    print(a.classrun("ZCL_X"))
CLI:
    python tools/adt/adt_deploy.py deploy <kind> <NAME> <PACKAGE> <file> [--desc ..] [--activate]
    python tools/adt/adt_deploy.py activate <kind>:<NAME> ...
    python tools/adt/adt_deploy.py run <CLASS>
kind: tabl, ddls, ddlx, bdef, clas, srvd, aplo, sajc, sajt
"""
import argparse
import os
import re
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adt_login import HOST, csrf_token, login  # noqa: E402

RESP = "CB9980000051"
ADTCORE = 'xmlns:adtcore="http://www.sap.com/adt/core"'

KINDS = {
    "tabl": dict(coll="/sap/bc/adt/ddic/tables", ct="application/vnd.sap.adt.tables.v2+xml", type="TABL/DT",
                 root='blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"'),
    "ddls": dict(coll="/sap/bc/adt/ddic/ddl/sources", ct="application/vnd.sap.adt.ddlSource+xml", type="DDLS/DF",
                 root='ddl:ddlSource xmlns:ddl="http://www.sap.com/adt/ddic/ddlsources"'),
    "ddlx": dict(coll="/sap/bc/adt/ddic/ddlx/sources", ct="application/vnd.sap.adt.ddic.ddlx.v1+xml", type="DDLX/EX",
                 root='ddlx:ddlxSource xmlns:ddlx="http://www.sap.com/adt/ddic/ddlxsources"'),
    "bdef": dict(coll="/sap/bc/adt/bo/behaviordefinitions", ct="application/vnd.sap.adt.blues.v1+xml", type="BDEF/BDO",
                 root='blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"'),
    "clas": dict(coll="/sap/bc/adt/oo/classes", ct="application/vnd.sap.adt.oo.classes.v4+xml", type="CLAS/OC",
                 root='class:abapClass xmlns:class="http://www.sap.com/adt/oo/classes"'),
    "aplo": dict(coll="/sap/bc/adt/applicationlog/objects", ct="application/vnd.sap.adt.blues.v1+xml", type="APLO/TYP",
                 root='blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"', json=True),
    "sajc": dict(coll="/sap/bc/adt/applicationjob/catalogs", ct="application/vnd.sap.adt.blues.v2+xml", type="SAJC",
                 root='blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"', json=True),
    "sajt": dict(coll="/sap/bc/adt/applicationjob/templates", ct="application/vnd.sap.adt.blues.v2+xml", type="SAJT",
                 root='blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue"', json=True),
    "srvd": dict(coll="/sap/bc/adt/ddic/srvd/sources", ct="application/vnd.sap.adt.ddic.srvd.v1+xml", type="SRVD/SRV",
                 root='srvd:srvdSource xmlns:srvd="http://www.sap.com/adt/ddic/srvdsources" srvd:srvdSourceType="S"'),
}
MSG_RE = re.compile(r'<msg [^>]*type="([EWI])"[^>]*>.*?<shortText><txt>(.*?)</txt>', re.S)


class Adt:
    def __init__(self):
        self.s = login()
        self.s.headers["x-csrf-token"] = csrf_token(self.s)
        self.s.headers["X-sap-adt-sessiontype"] = "stateful"

    def close(self):
        """stateful 세션 종료 → 이 세션이 잡은 잠금(삭제·생성 객체 포함) 해제.
        안 하면 스크립트가 끝난 뒤에도 세션 타임아웃(약 30분)까지 'currently editing' 으로 잠김."""
        try:
            self.s.get(f"{HOST}/sap/bc/adt/core/discovery", params={"sap-sessioncmd": "logoff"})
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def uri(self, kind, name):
        return f"{KINDS[kind]['coll']}/{name.lower()}"

    def exists(self, kind, name):
        return self.s.get(HOST + self.uri(kind, name)).status_code == 200

    def ensure_package(self, name, desc, parent="ZLOCAL"):
        if self.s.get(f"{HOST}/sap/bc/adt/packages/{name.lower()}").status_code == 200:
            return False
        body = f"""<pak:package xmlns:pak="http://www.sap.com/adt/packages" {ADTCORE}
  adtcore:name="{name}" adtcore:type="DEVC/K" adtcore:description="{escape(desc)}" adtcore:responsible="{RESP}" adtcore:masterLanguage="EN">
  <adtcore:packageRef adtcore:name="{name}"/>
  <pak:attributes pak:packageType="development" pak:languageVersion="5"/>
  <pak:superPackage adtcore:name="{parent}"/>
  <pak:applicationComponent/>
  <pak:transport><pak:softwareComponent pak:name="ZLOCAL"/><pak:transportLayer pak:name=""/></pak:transport>
  <pak:translation/><pak:useAccesses/><pak:packageInterfaces/><pak:subPackages/>
</pak:package>"""
        r = self.s.post(f"{HOST}/sap/bc/adt/packages", data=body.encode(),
                        headers={"Content-Type": "application/vnd.sap.adt.packages.v2+xml"})
        if r.status_code >= 300:
            raise RuntimeError(f"package {name}: {r.status_code} {r.text[:500]}")
        return True

    def create(self, kind, name, desc, package):
        k = KINDS[kind]
        tag = k["root"].split()[0]
        body = (f'<{k["root"]} {ADTCORE} adtcore:name="{name}" adtcore:type="{k["type"]}" '
                f'adtcore:description="{escape(desc[:60])}" adtcore:responsible="{RESP}" adtcore:masterLanguage="EN"'
                + (' adtcore:abapLanguageVersion="cloudDevelopment"' if k.get("json") else "") + '>'
                f'<adtcore:packageRef adtcore:name="{package}"/></{tag}>')
        r = self.s.post(HOST + k["coll"], data=body.encode("utf-8"), headers={"Content-Type": k["ct"]})
        if r.status_code >= 300:
            raise RuntimeError(f"create {kind} {name}: {r.status_code} {re.sub('<[^>]+>', ' ', r.text)[:500]}")

    def lock(self, uri):
        r = self.s.post(f"{HOST}{uri}", params={"_action": "LOCK", "accessMode": "MODIFY"},
                        headers={"Accept": "application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result"})
        m = re.search(r"<LOCK_HANDLE>(.*?)</LOCK_HANDLE>", r.text)
        if not m:
            raise RuntimeError(f"lock {uri}: {r.status_code} {r.text[:300]}")
        return m.group(1)

    def unlock(self, uri, h):
        self.s.post(f"{HOST}{uri}", params={"_action": "UNLOCK", "lockHandle": h})

    def write(self, kind, name, source, part="source/main"):
        uri = self.uri(kind, name)
        h = self.lock(uri)
        try:
            if kind == "clas" and part.startswith("includes/") and \
                    self.s.get(f"{HOST}{uri}/{part}").status_code == 404:
                # 로컬 테스트 클래스 등 클래스 include 는 처음 쓸 때 만들어야 함
                inc = {"testclasses": "testclasses", "implementations": "implementations",
                       "definitions": "definitions", "macros": "macros"}[part.split("/")[1]]
                r = self.s.post(f"{HOST}{uri}/includes", params={"lockHandle": h},
                                data=(f'<?xml version="1.0" encoding="UTF-8"?><class:abapClassInclude '
                                      f'xmlns:class="http://www.sap.com/adt/oo/classes" {ADTCORE} '
                                      f'adtcore:name="dummy" class:includeType="{inc}"/>').encode(),
                                headers={"Content-Type": "application/vnd.sap.adt.oo.classincludes+xml"})
                if r.status_code >= 300:
                    raise RuntimeError(f"create include {name}/{inc}: {r.status_code} {r.text[:300]}")
            ct = "application/json" if KINDS[kind].get("json") else "text/plain; charset=utf-8"
            r = self.s.put(f"{HOST}{uri}/{part}", params={"lockHandle": h}, data=source.encode("utf-8"),
                           headers={"Content-Type": ct})
            if r.status_code >= 300:
                raise RuntimeError(f"put {name}/{part}: {r.status_code} {re.sub('<[^>]+>', ' ', r.text)[:500]}")
        finally:
            self.unlock(uri, h)

    def delete(self, kind, name):
        """lock → DELETE ?lockHandle= (삭제되면 잠금도 사라짐). 다른 객체가 참조하면 실패 → 상태코드·메시지 반환."""
        uri = self.uri(kind, name)
        h = self.lock(uri)
        r = self.s.delete(f"{HOST}{uri}", params={"lockHandle": h})
        if r.status_code >= 300:
            self.unlock(uri, h)
            return f"{r.status_code} {re.sub('<[^>]+>', ' ', r.text)[:300]}"
        return "deleted"

    def deploy(self, kind, name, desc, package, source, part="source/main"):
        if not self.exists(kind, name):
            self.create(kind, name, desc, package)
        self.write(kind, name, source, part)

    def activate(self, objs):
        refs = "".join(f'<adtcore:objectReference adtcore:uri="{self.uri(k, n)}" adtcore:name="{n.upper()}"/>' for k, n in objs)
        r = self.s.post(f"{HOST}/sap/bc/adt/activation", params={"method": "activate", "preauditRequested": "true"},
                        data=f'<adtcore:objectReferences {ADTCORE}>{refs}</adtcore:objectReferences>',
                        headers={"Content-Type": "application/xml"})
        msgs = []
        for m in re.finditer(r"<msg [^>]*>.*?</msg>", r.text, re.S):
            blk = m.group(0)
            t = re.search(r'type="(\w)"', blk).group(1)
            txt = " ".join(re.findall(r"<txt>(.*?)</txt>", blk, re.S))
            obj = re.search(r'objDescr="([^"]*)"', blk)
            msgs.append((t, (obj.group(1) + ": " if obj else "") + txt))
        return msgs

    def aunit(self, cls):
        """ABAP Unit 실행 → (테스트 메서드 목록, [(제목, 상세)] 실패·예외)."""
        import html
        body = ('<?xml version="1.0" encoding="UTF-8"?><aunit:runConfiguration xmlns:aunit="http://www.sap.com/adt/aunit">'
                '<external><coverage active="false"/></external><options><uriType value="semantic"/>'
                '<testDeterminationStrategy sameProgram="true" assignedTests="false"/>'
                '<testRiskLevels harmless="true" dangerous="true" critical="true"/>'
                '<testDurations short="true" medium="true" long="true"/></options>'
                f'<adtcore:objectSets {ADTCORE}><objectSet kind="inclusive"><adtcore:objectReferences>'
                f'<adtcore:objectReference adtcore:uri="{self.uri("clas", cls)}"/>'
                '</adtcore:objectReferences></objectSet></adtcore:objectSets></aunit:runConfiguration>')
        r = self.s.post(f"{HOST}/sap/bc/adt/abapunit/testruns", data=body.encode(),
                        headers={"Content-Type": "application/vnd.sap.adt.abapunit.testruns.config.v4+xml",
                                 "Accept": "application/vnd.sap.adt.abapunit.testruns.result.v2+xml"})
        if r.status_code >= 300:
            raise RuntimeError(f"aunit {cls}: {r.status_code} {re.sub('<[^>]+>', ' ', r.text)[:400]}")
        methods = re.findall(r'<testMethod [^>]*adtcore:name="([^"]+)"', r.text)
        alerts = [(html.unescape(t), [html.unescape(d) for d in re.findall(r'<detail text="([^"]*)"', blk)])
                  for t, blk in re.findall(r'<alert [^>]*>\s*<title>(.*?)</title>(.*?)</alert>', r.text, re.S)]
        return methods, alerts

    def classrun(self, cls):
        r = self.s.post(f"{HOST}/sap/bc/adt/oo/classrun/{cls.upper()}", headers={"Accept": "text/plain"})
        return r.content.decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("deploy")
    d.add_argument("kind", choices=KINDS)
    d.add_argument("name")
    d.add_argument("package")
    d.add_argument("file")
    d.add_argument("--desc", default="")
    d.add_argument("--part", default="source/main")
    d.add_argument("--activate", action="store_true")
    ac = sub.add_parser("activate")
    ac.add_argument("objs", nargs="+", help="kind:NAME")
    rn = sub.add_parser("run")
    rn.add_argument("cls")
    au = sub.add_parser("aunit", help="ABAP Unit 실행 (실패 있으면 exit 1)")
    au.add_argument("cls")
    a = ap.parse_args()
    adt = Adt()
    if a.cmd == "deploy":
        adt.deploy(a.kind, a.name, a.desc or a.name, a.package, open(a.file, encoding="utf-8").read(), a.part)
        print("written", a.name)
        if a.activate:
            for t, m in adt.activate([(a.kind, a.name)]):
                print(t, m)
    elif a.cmd == "activate":
        for t, m in adt.activate([tuple(o.split(":", 1)) for o in a.objs]):
            print(t, m)
    elif a.cmd == "aunit":
        ms, al = adt.aunit(a.cls)
        print(f"{len(ms)} test methods, {len(al)} alerts")
        for t, d in al:
            print("FAIL", t, "|", " | ".join(d[:3]))
        sys.exit(1 if al else 0)
    else:
        print(adt.classrun(a.cls))


if __name__ == "__main__":
    main()
