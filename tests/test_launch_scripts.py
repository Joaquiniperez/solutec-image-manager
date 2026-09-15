"""Run the real shell entry points from unrelated working directories."""

import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
BASH = Path("C:/Program Files/Git/bin/bash.exe")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Native Windows tool stubs")


@pytest.fixture(scope="module")
def entrypoint_stub(tmp_path_factory):
    root = tmp_path_factory.mktemp("entrypoint-tools")
    source = root / "Stub.cs"
    source.write_text(r'''
using System;
using System.IO;
using System.Diagnostics;
public class Stub {
    public static void Main(string[] args) {
        string joined = string.Join(" ", args);
        string stage = joined.Contains("-m venv") ? "venv" :
            joined.Contains("app.py") ? "run" :
            (joined.Contains("pip install") || joined.StartsWith("install ")) ? "install" :
            joined.Contains("pip check") ? "check" : "python";
        File.AppendAllText(Environment.GetEnvironmentVariable("SOLUTEC_ENTRY_LOG"),
            stage + "|" + Directory.GetCurrentDirectory() + "|" + joined + "\n");
        if (stage == Environment.GetEnvironmentVariable("SOLUTEC_ENTRY_FAIL")) Environment.Exit(17);
        if (stage == "venv") {
            string executable = Process.GetCurrentProcess().MainModule.FileName;
            Directory.CreateDirectory("venv/Scripts");
            Directory.CreateDirectory("venv/bin");
            File.Copy(executable, "venv/Scripts/python.exe", true);
            File.Copy(executable, "venv/bin/python", true);
            File.WriteAllText("venv/Scripts/activate.bat", "@echo off\r\n");
            File.WriteAllText("venv/bin/activate", "\n");
        }
    }
}
''', encoding="utf-8")
    executable = root / "python.exe"
    compile_script = root / "compile.ps1"
    compile_script.write_text(
        "param($Source, $Destination)\n"
        "Add-Type -Path $Source -OutputAssembly $Destination -OutputType ConsoleApplication -ErrorAction Stop\n",
        encoding="utf-8",
    )
    result = subprocess.run([str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                             str(compile_script), str(source), str(executable)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return executable


@pytest.fixture
def scripts_fixture(tmp_path, entrypoint_stub):
    project = tmp_path / "project with spaces"
    project.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("python.exe", "python3.exe", "streamlit.exe", "pip.exe"):
        shutil.copy2(entrypoint_stub, tools / name)
    for name in ("install.bat", "run.bat", "install.sh", "run.sh"):
        shutil.copy2(ROOT / name, project / name)
    (project / "venv/Scripts").mkdir(parents=True)
    (project / "venv/bin").mkdir(parents=True)
    shutil.copy2(entrypoint_stub, project / "venv/Scripts/python.exe")
    shutil.copy2(entrypoint_stub, project / "venv/bin/python")
    (project / "venv/Scripts/activate.bat").write_text("@echo off\n", encoding="utf-8")
    (project / "venv/bin/activate").write_text("\n", encoding="utf-8")
    environment = dict(os.environ)
    environment["PATH"] = str(tools) + os.pathsep + environment["PATH"]
    environment["SOLUTEC_ENTRY_LOG"] = str(tmp_path / "calls.log")
    return project, environment


def invoke_script(project, environment, script):
    if script.endswith(".bat"):
        command = [os.environ["COMSPEC"], "/d", "/c", str(project / script)]
    else:
        if not BASH.exists():
            pytest.skip("Git Bash unavailable")
        command = [str(BASH), str(project / script)]
    result = subprocess.run(command, cwd=project.parent, env=environment, input="\n", capture_output=True,
                            text=True, errors="replace", timeout=20)
    log = Path(environment["SOLUTEC_ENTRY_LOG"])
    calls = [line.split("|", 2) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return result, calls


@pytest.mark.parametrize("script", ["run.bat", "run.sh", "install.bat", "install.sh"])
def test_entrypoint_uses_its_own_directory(scripts_fixture, script):
    project, environment = scripts_fixture
    result, calls = invoke_script(project, environment, script)
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls
    assert all(Path(cwd) == project for _, cwd, _ in calls), calls
    if script.startswith("run"):
        assert calls[-1][2] == "-m streamlit run app.py"
    else:
        assert any("-m pip install -r requirements-lock.txt" == args for _, _, args in calls)


@pytest.mark.parametrize("script,stage", [("run.bat", "run"), ("run.sh", "run"),
                                         ("install.bat", "venv"), ("install.sh", "venv"),
                                         ("install.bat", "install"), ("install.sh", "install")])
def test_entrypoint_propagates_failure_and_stops(scripts_fixture, script, stage):
    project, environment = scripts_fixture
    environment["SOLUTEC_ENTRY_FAIL"] = stage
    result, calls = invoke_script(project, environment, script)
    assert result.returncode == 17, result.stdout + result.stderr
    assert calls[-1][0] == stage
