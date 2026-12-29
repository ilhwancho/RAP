"""모의 ADT 서버로 배포 안전장치와 훅을 시험. 실행: python -m unittest discover tests"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent.parent
OBJ = "/sap/bc/adt/oo/classes/zcl_x"
MAIN = OBJ + "/source/main"
TESTS = OBJ + "/includes/testclasses"
OK_SRC = "CLASS zcl_x IMPLEMENTATION.\nENDCLASS.\n"
TR = "DEVK900123"


class Sap(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, text, code=200, ctype="application/xml"):
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("x-csrf-token", "T")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        s, url = self.server, urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        s.log.append((self.command, url.path, q))
        if not s.exists and url.path.startswith(OBJ):
            return self.reply("", 404)
        if url.path == "/sap/bc/adt/oo/classes" and self.command == "POST":
            s.exists, s.source, s.created = True, "SHELL", body
            return self.reply("", 201)
        if url.path == OBJ + "/includes":
            s.tests = ""
            return self.reply("", 201)
        if url.path == TESTS and self.command == "PUT":
            s.tests = body
            return self.reply("")
        if url.path == TESTS:
            return self.reply("", 404) if s.tests is None else self.reply(s.tests, ctype="text/plain")
        if url.path == MAIN and self.command == "PUT":
            s.source = body
            return self.reply("")
        if url.path == MAIN:
            return self.reply(s.source.replace("\n", "\r\n"), ctype="text/plain")
        if url.path == OBJ and self.command == "POST":
            return self.reply(f"<a><LOCK_HANDLE>H</LOCK_HANDLE><CORRNR>{s.corr}</CORRNR></a>")
        if url.path == OBJ:
            return self.reply('<c xmlns:adtcore="x"><adtcore:packageRef adtcore:name="ZAI_SANDBOX"/></c>')
        if url.path.endswith("/checkruns"):
            src = base64.b64decode(re.search(r"content>([^<]*)<", body).group(1)).decode()
            msg = f'<checkMessage uri="{MAIN}#start=2,1" type="E" shortText="BAD"/>' if "syntaxerr" in src else ""
            return self.reply(f'<r><checkReport triggeringUri="{OBJ}" status="processed">{msg}</checkReport></r>')
        if url.path.endswith("/activation"):
            return self.reply('<m><msg type="E"><t>FAIL</t></msg></m>' if "actfail" in s.source else "")
        if url.path.endswith("/testruns"):
            alert = '<alert severity="critical"><title>ASSERT</title></alert>' if "unitfail" in s.source else ""
            return self.reply(f'<r><testClass name="LTC"><testMethod name="M">{alert}</testMethod></testClass></r>')
        if url.path.endswith("/customizing"):
            return self.reply('<p name="systemCheckVariant" value="V"/>')
        if url.path.endswith("/atc/worklists"):
            return self.reply("W", ctype="text/plain")
        if "/atc/worklists/" in url.path:
            line = s.source.count("\n")
            found = [f'<finding priority="1" checkTitle="C" messageTitle="{m}" location="{MAIN}#start={line},0"/>'
                     for m in ("oldfinding", "newfinding") if m in s.source]
            return self.reply(f'<w objectSetIsComplete="true">{"".join(found)}</w>')
        return self.reply("<ok/>")

    do_GET = do_POST = do_PUT = handle_any


class HarnessTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        for d in ("tools", ".claude"):
            shutil.copytree(HERE / d, self.dir / d)
        (self.dir / "src").mkdir()
        (self.dir / ".harness").mkdir()
        self.sap = ThreadingHTTPServer(("127.0.0.1", 0), Sap)
        self.sap.source, self.sap.corr, self.sap.log = OK_SRC, "", []
        self.sap.exists, self.sap.tests, self.sap.created = True, None, ""
        threading.Thread(target=self.sap.serve_forever, daemon=True).start()
        self.addCleanup(self.sap.server_close)
        self.addCleanup(self.sap.shutdown)
        self.configure(["ZAI_*"])
        self.file = self.dir / "src" / "zcl_x.clas.abap"
        self.env = {**os.environ, "ADT_USER": "u", "ADT_PASSWORD": "p", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        self.env.pop("ADT_COOKIE", None)

    def configure(self, packages):
        (self.dir / ".harness" / "config.json").write_text(json.dumps({
            "host": f"http://127.0.0.1:{self.sap.server_port}", "client": "100", "allowed_packages": packages}))

    def run_py(self, *args, stdin=""):
        r = subprocess.run([sys.executable, *args], cwd=self.dir, env=self.env, input=stdin,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout + r.stderr

    def adt(self, *args):
        return self.run_py("tools/adt/adt.py", *args)

    def hook(self, action, **data):
        return self.run_py(".claude/hooks/harness.py", action, stdin=json.dumps({"session_id": "s1", **data}))

    def deploy(self):
        return self.adt("deploy", "--tr", TR, "src/zcl_x.clas.abap")

    def puts(self):
        return [x for x in self.sap.log if x[0] == "PUT"]

    def get_and_edit(self, extra):
        self.assertEqual(self.adt("get", "zcl_x.clas.abap")[0], 0)
        self.file.write_text(OK_SRC + extra, encoding="utf-8")

    def test_deploy_ok(self):
        self.get_and_edit("* 한글 주석\n")
        code, out = self.deploy()
        self.assertEqual(code, 0, out)
        self.assertIn("한글", self.sap.source)
        self.assertEqual(self.puts()[0][2]["corrNr"], TR)
        self.assertTrue(any(x[2].get("_action") == "UNLOCK" for x in self.sap.log))

    def test_deploy_refused_without_writing(self):
        def refused(code_expected, text):
            code, out = self.deploy()
            self.assertEqual(code, code_expected, out)
            self.assertIn(text, out)
            self.assertEqual(self.puts(), [])
        self.file.write_text(OK_SRC + "* x\n")
        refused(2, "get 하지 않았습니다")
        self.file.unlink()
        self.get_and_edit("* x\n")
        self.sap.source += "* 다른 사람 수정\n"
        refused(2, "시스템 소스가 바뀌었거나")
        self.sap.source = OK_SRC
        self.configure(["ZOTHER*"])
        refused(2, "허용 목록")
        self.configure([])
        refused(2, "허용 목록")
        self.configure(["ZAI_*"])
        self.sap.corr = "DEVK999999"
        refused(2, "다른 이송")
        self.assertTrue(any(x[2].get("_action") == "UNLOCK" for x in self.sap.log))
        self.sap.corr = ""
        self.file.write_text(OK_SRC + "syntaxerr\n")
        refused(1, "문법 오류")
        self.assertEqual(self.adt("deploy", "src/zcl_x.clas.abap")[0], 2)

    def test_create_then_deploy_with_new_test_include(self):
        self.sap.exists = False
        self.file.write_text('"! 신규 클래스\n' + OK_SRC, encoding="utf-8")
        (self.dir / "src" / "zcl_x.clas.testclasses.abap").write_text("* tests\n")
        self.assertEqual(self.deploy()[0], 2, "create 없이 배포 불가")
        create = ("create", "--tr", TR, "--package")
        self.assertEqual(self.adt(*create, "ZOTHER", "src/zcl_x.clas.abap")[0], 2)
        self.assertFalse(self.sap.exists)
        code, out = self.adt(*create, "ZAI_SANDBOX", "src/zcl_x.clas.abap")
        self.assertEqual(code, 0, out)
        self.assertIn("신규 클래스", self.sap.created)
        code, out = self.deploy()
        self.assertEqual(code, 0, out)
        self.assertIn("신규", self.sap.source)
        self.assertEqual(self.sap.tests, "* tests\n")

    def test_deploy_verification_failures(self):
        for word, text in (("actfail", "활성화 실패"), ("unitfail", "ABAP Unit 실패"), ("newfinding", "ATC 지적")):
            with self.subTest(word):
                self.file.unlink(missing_ok=True)
                self.sap.source = OK_SRC
                self.get_and_edit(word + "\n")
                code, out = self.deploy()
                self.assertEqual(code, 1, out)
                self.assertIn(text, out)

    def test_old_atc_finding_allowed_new_one_stays_blocked(self):
        self.sap.source = OK_SRC + "oldfinding\n"
        self.get_and_edit("* 추가\noldfinding\n")
        self.assertEqual(self.deploy()[0], 0)
        self.file.write_text(OK_SRC + "oldfinding\nnewfinding\n")
        self.assertEqual(self.deploy()[0], 1)
        self.assertEqual(self.deploy()[0], 1, "재시도로 새 지적이 기존 지적이 되면 안 된다")

    def test_atc_finding_in_test_code_does_not_block(self):
        sys.path.insert(0, str(HERE / "tools" / "adt"))
        import adt as tool

        class Fake:
            cfg = {}

            def atc(self, uris):
                return "V", [(1, tool.where(part + "#start=5,0") + " C: M")]
        for part, blocked in ((TESTS, False), (MAIN, True)):
            try:
                tool.do_verify(Fake(), [tool.Source("zcl_x.clas.abap")], ("atc",))
                self.assertFalse(blocked)
            except tool.CheckFailed:
                self.assertTrue(blocked)

    def test_get_keeps_local_edit(self):
        self.get_and_edit("* 내 수정\n")
        self.assertEqual(self.adt("get", "zcl_x.clas.abap")[0], 2)
        self.assertIn("내 수정", self.file.read_text(encoding="utf-8"))

    def test_edited_hook(self):
        self.file.write_text("syntaxerr\n")
        data = {"tool_input": {"file_path": str(self.file)}}
        self.assertEqual(self.hook("edited", **data)[0], 2)
        self.file.write_text(OK_SRC)
        self.assertEqual(self.hook("edited", **data)[0], 0)
        self.assertEqual(self.hook("edited", tool_input={"file_path": str(self.dir / "README.md")})[0], 0)

    def test_stop_hook(self):
        self.file.write_text(OK_SRC)
        self.hook("start")
        self.assertEqual(self.hook("stop"), (0, ""))
        self.file.write_text("syntaxerr\n")
        self.assertEqual([self.hook("stop")[0] for _ in range(3)], [2, 2, 2])
        code, out = self.hook("stop")
        self.assertEqual(code, 0)
        self.assertIn("사람이 확인", out)
        self.file.write_text(OK_SRC + "* y\n")
        self.assertIn("미배포", self.hook("stop")[1])

    def test_stop_after_deploy(self):
        self.get_and_edit("")
        self.hook("start")
        self.file.write_text(OK_SRC + "unitfail\n")
        self.deploy()
        self.assertEqual(self.hook("stop")[0], 2)
        self.file.write_text(OK_SRC + "* fixed\n")
        self.assertEqual(self.hook("stop")[0], 2, "고쳤어도 재배포 전에는 완료가 아니다")
        self.assertEqual(self.deploy()[0], 0)
        self.assertIn("✅", self.hook("stop")[1])

    def test_stop_when_sap_down(self):
        self.hook("start")
        self.file.write_text(OK_SRC)
        self.env["ADT_PASSWORD"] = ""
        code, out = self.hook("stop")
        self.assertEqual(code, 0)
        self.assertIn("검증 안 됨", out)

    def test_guard(self):
        def code(cmd):
            return self.hook("guard", tool_input={"command": cmd})[0]
        dep = f"python tools/adt/adt.py deploy --tr {TR} src/zcl_x.clas.abap"
        for ok in ("git status", f"python tools/adt/adt.py create --tr {TR} --package ZAI_X src/zcl_x.clas.abap", "python tools/adt/adt.py check src/zcl_x.clas.abap", dep):
            self.assertEqual(code(ok), 0, ok)
        for bad in ("curl https://h/sap/bc/adt/x", "type .harness\\config.json", "echo $ADT_PASSWORD",
                    "py tools\\adt\\adt.py deploy --tr X", "cd x && " + dep, dep + "; rm x"):
            self.assertEqual(code(bad), 2, bad)


if __name__ == "__main__":
    unittest.main()
