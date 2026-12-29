"""전환 설계서(xlsx) 하나로 검사 → CDS·UI·ABAP Unit 생성 → src/ 복사까지 한 번에 한다.

  python tools/spec-gen/build.py docs/spec/설계서.xlsx --prefix ZI_CIH_BM --test-class ZCL_CIH_BM_SPEC_UT

검사가 FAIL 이면 아무것도 만들지 않는다. 중간 결과와 manifest 는 build/<prefix>/ 에 남긴다 (커밋할 것:
다음 생성 때 뷰 번호를 이어 쓴다). 생성된 파일은 직접 고치지 말고 설계서를 고쳐 다시 만든다.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"


def run(script, *args):
    r = subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)], cwd=ROOT,
                       env={**os.environ, "PYTHONUTF8": "1"})
    if r.returncode:
        sys.exit(f"중단: {script} 실패. 생성 결과를 src/ 에 복사하지 않았습니다.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spec")
    p.add_argument("--prefix", required=True, help="CDS 접두어, 예: ZI_CIH_BM")
    p.add_argument("--test-class", required=True, help="예: ZCL_CIH_BM_SPEC_UT")
    a = p.parse_args()
    out = ROOT / "build" / a.prefix.lower()
    prev = out / "manifest.json"
    work = out.with_name(out.name + ".new")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    spec, manifest = work / "spec.json", work / "manifest.json"
    run("spec-check/check_spec.py", a.spec, "--json", spec)
    run("spec-gen/gen_cds.py", spec, "--prefix", a.prefix, "--out", work,
        *(["--prev-manifest", prev] if prev.exists() else []))
    run("spec-gen/gen_ui.py", spec, "--manifest", manifest, "--out", work / "ui")
    run("spec-gen/gen_aunit.py", spec, "--manifest", manifest, "--class", a.test_class,
        "--out", work / "aunit", "--report", work / "aunit_design.md")
    shutil.rmtree(out, ignore_errors=True)
    work.rename(out)
    files = sorted(f for f in out.rglob("*") if f.suffix in (".asddls", ".asddlxs", ".abap"))
    (ROOT / "src").mkdir(exist_ok=True)
    for f in files:
        shutil.copy(f, ROOT / "src" / f.name)
    print(f"\nsrc/ 에 {len(files)}개 파일 생성. create 와 deploy 에 함께 넣으세요:")
    print(" ".join(f"src/{f.name}" for f in files))


if __name__ == "__main__":
    main()
