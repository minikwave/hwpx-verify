"""Offline wheel round trip in a new virtual environment. Run from any directory."""
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv


def run():
    source = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")

        def check(*args, expected=0):
            p = subprocess.run(args, cwd=folder, env=env, capture_output=True, timeout=120)
            if p.returncode != expected:
                raise RuntimeError(p.stderr.decode("utf-8", "replace") or "Unexpected exit status")
            return p.stdout.decode("utf-8")

        check(sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
              "--no-index", "--no-cache-dir", source)
        wheel, = folder.glob("hwpx_verify-*.whl")
        venv.create(folder / "env", with_pip=True)
        scripts = folder / "env" / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        tool = scripts / ("hwpx-verify.exe" if os.name == "nt" else "hwpx-verify")
        check(python, "-I", "-m", "pip", "install", "--no-index", "--no-deps", wheel)
        check(sys.executable, "-B", source / "demo.py", "data")
        result = json.loads(check(python, "-I", "-m", "hwpx_verify", "--locate",
                                  "data/before.hwpx", "--before", "1200"))
        if [c["column"] for c in result["candidates"]] != [1, 2]:
            raise AssertionError("Expected both duplicate amount locations")
        args = ("--table", "1", "--row", "1", "--column", "2", "--before", "1200", "--after", "1400")
        for name, status, code in (("after", "MATCH", 0), ("unapproved", "DIFFERENT", 1),
                                   ("missing", "UNSUPPORTED", 2)):
            result = json.loads(check(tool, "data/before.hwpx", f"data/{name}.hwpx",
                                      *args, expected=code))
            if result["status"] != status or result["submissionAuthorized"] is not False:
                raise AssertionError("Unexpected comparison contract")
        if "후보 2개" not in check(tool, "--locate", "data/before.hwpx", "--ko"):
            raise AssertionError("Korean output was not UTF-8")
        batch = scripts / ("hwpx-inventory.exe" if os.name == "nt" else "hwpx-inventory")
        report = json.loads(check(batch, "data/before.hwpx", "missing.hwpx", expected=1))
        if report["schema"] != "hwpx.inventory/v1" or len(report["files"]) != 2:
            raise AssertionError("Batch tool entry point missing")
        print(check(tool, "--version").strip(), "offline install and CLI checks passed")


if __name__ == "__main__":
    run()
