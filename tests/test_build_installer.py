"""Exercise the real PowerShell build with disposable native tool stubs."""

import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows installer")


@pytest.fixture(scope="module")
def native_stub(tmp_path_factory):
    root = tmp_path_factory.mktemp("native-build-tools")
    source = root / "Stub.cs"
    source.write_text(r'''
using System;
using System.IO;
public class Stub {
    public static void Main(string[] args) {
        string joined = string.Join(" ", args);
        string stage = joined.Contains("-m pytest") ? "tests" :
            joined.Contains("smoke_pipeline") ? "smoke" :
            joined.Contains("-m pip") ? "dependencies" :
            joined.Contains("-m PyInstaller") ? "bundle" :
            joined.Contains(".iss") ? "installer" : "python";
        File.AppendAllText(Environment.GetEnvironmentVariable("SOLUTEC_STUB_LOG"), stage + "\n");
        if (stage == Environment.GetEnvironmentVariable("SOLUTEC_STUB_FAIL")) Environment.Exit(17);
        if (stage == "bundle") {
            Directory.CreateDirectory("dist/SolutecImageManager");
            File.WriteAllText("dist/SolutecImageManager/SolutecImageManager.exe", "test executable");
        }
        if (stage == "installer" && Environment.GetEnvironmentVariable("SOLUTEC_STUB_NO_ARTIFACT") != "1") {
            string directory = "release";
            foreach (string arg in args) if (arg.StartsWith("/O")) directory = arg.Substring(2);
            Directory.CreateDirectory(directory);
            File.WriteAllText(Path.Combine(directory, "SolutecImageManager-Setup-1.1.8.exe"), "new installer");
        }
    }
}
''', encoding="utf-8")
    executable = root / "python.exe"
    script = root / "compile.ps1"
    script.write_text(
        "param($Source, $Destination)\n"
        "Add-Type -Path $Source -OutputAssembly $Destination -OutputType ConsoleApplication -ErrorAction Stop\n",
        encoding="utf-8",
    )
    result = subprocess.run([str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(source), str(executable)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    return executable


@pytest.fixture
def build_fixture(tmp_path, native_stub):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/__init__.py").write_text('__version__ = "1.1.8"\n', encoding="utf-8")
    (tmp_path / "installer").mkdir()
    (tmp_path / "installer/SolutecImageManager.iss").write_text(
        '#define MyAppVersion "1.1.8"\nOutputBaseFilename=SolutecImageManager-Setup-1.1.8\n', encoding="utf-8"
    )
    (tmp_path / "release").mkdir()
    shutil.copy2(ROOT / "build_installer.ps1", tmp_path / "build_installer.ps1")
    shutil.copy2(native_stub, tmp_path / "python.exe")
    inno = tmp_path / "Inno Setup 6"
    inno.mkdir()
    shutil.copy2(native_stub, inno / "ISCC.exe")
    return tmp_path


def run_build(root, **settings):
    environment = dict(os.environ, LOCALAPPDATA=str(root), **settings)
    environment["ProgramFiles(x86)"] = str(root)
    environment["PATH"] = str(root) + os.pathsep + os.environ["SystemRoot"] + r"\System32"
    environment["SOLUTEC_STUB_LOG"] = str(root / "calls.log")
    result = subprocess.run(
        [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(root / "build_installer.ps1")],
        cwd=root.parent, env=environment, capture_output=True, text=True, errors="replace", timeout=30,
    )
    log = root / "calls.log"
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return result, calls


@pytest.mark.parametrize("failure", ["python", "dependencies", "tests", "smoke", "bundle", "installer"])
def test_build_stops_at_first_native_failure(build_fixture, failure):
    result, calls = run_build(build_fixture, SOLUTEC_STUB_FAIL=failure)
    assert result.returncode != 0, result.stdout + result.stderr
    assert calls[-1] == failure, calls
    assert "Instalador creado" not in result.stdout


def test_build_rejects_version_mismatch_before_tools_run(build_fixture):
    (build_fixture / "src/__init__.py").write_text('__version__ = "1.2.0"\n', encoding="utf-8")
    result, calls = run_build(build_fixture)
    assert result.returncode != 0
    assert calls == []


def test_build_does_not_report_stale_installer_as_new(build_fixture):
    artifact = build_fixture / "release/SolutecImageManager-Setup-1.1.8.exe"
    artifact.write_text("old installer", encoding="utf-8")
    result, calls = run_build(build_fixture, SOLUTEC_STUB_NO_ARTIFACT="1")
    assert calls[-1] == "installer"
    assert result.returncode != 0
    assert "Instalador creado" not in result.stdout
    assert artifact.read_text(encoding="utf-8") == "old installer"


def test_build_reports_only_new_verified_artifact(build_fixture):
    result, calls = run_build(build_fixture)
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls[-1] == "installer"
    artifact = build_fixture / "release/SolutecImageManager-Setup-1.1.8.exe"
    assert artifact.read_text(encoding="utf-8") == "new installer"
    assert "Instalador creado" in result.stdout
