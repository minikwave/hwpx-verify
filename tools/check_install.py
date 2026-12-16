"""Offline wheel round trip in a new virtual environment. Run from any directory."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv


def run(wheel=None):
    source = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")

        def check(*args, expected=0):
            p = subprocess.run(args, cwd=folder, env=env, capture_output=True, timeout=120)
            if p.returncode != expected:
                raise RuntimeError(p.stderr.decode("utf-8", "replace") or "Unexpected exit status")
            return p.stdout.decode("utf-8")

        if wheel is None:
            check(sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
                  "--no-index", "--no-cache-dir", source)
            wheel, = folder.glob("hwpx_verify-*.whl")
        else:
            wheel = wheel.resolve(strict=True)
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
        report = json.loads(check(batch, "data/left.hwpx", "missing.hwpx", "data/right.hwpx", expected=1))
        if report["schema"] != "hwpx.inventory/v1" or len(report["files"]) != 3:
            raise AssertionError("Batch tool entry point missing")
        left, missing, right = report["files"]
        if (missing["status"] != "review" or right["firstPlacementDifference"]["kind"] != "anchor"
                or left["placementSha256"] == right["placementSha256"]
                or any(left[key] != right[key] for key in ("gridSha256", "mediaSha256"))):
            raise AssertionError("Placement change must survive a missing middle input")
        placement = report["files"][0].get("placementSha256", "")
        if len(placement) != 64 or any(c not in "0123456789abcdef" for c in placement):
            raise AssertionError("Installed inventory lacks the v0.6.0 placement digest")
        render = scripts / ("hwpx-render.exe" if os.name == "nt" else "hwpx-render")
        if "hwpx-render" not in check(render, "--help"):
            raise AssertionError("Render CLI help must work without optional dependencies")
        print(check(tool, "--version").strip(), "offline install and CLI checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, help="Check an existing trusted release wheel")
    run(parser.parse_args().wheel)
