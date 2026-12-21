"""The security gate: static analysis of generated code with Semgrep."""

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sdlc.workspace import Workspace

RULES = Path(__file__).with_name("rules.yml")


class ScanError(Exception):
    """The scan did not complete, so the code cannot be treated as safe."""


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    severity: str
    message: str

    @property
    def blocks(self) -> bool:
        return self.severity == "ERROR"


def scan(files: dict[str, str], timeout: int = 180) -> list[Finding]:
    """Scan a copy of the files. Nothing in them is executed."""
    # Semgrep skips over syntax errors without reporting them, so check first.
    unreadable = _syntax_errors(files)
    if unreadable:
        return unreadable
    with tempfile.TemporaryDirectory() as temp:
        area = Workspace(temp, "scan")
        area.write(files)
        targets = [path for path in files if path.endswith(".py")]
        command = [_semgrep(), "scan", "--config", str(RULES), "--json", "--quiet"]
        command += ["--metrics=off", "--disable-version-check", "--no-git-ignore"]
        command += ["--disable-nosem"]  # generated code must not silence findings
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("ANTHROPIC_")
        }
        env["PYTHONUTF8"] = "1"
        env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env["PATH"]])
        try:
            result = subprocess.run(
                command + targets,
                cwd=area.folder,
                env=env,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
            data = json.loads(result.stdout)
        except subprocess.TimeoutExpired as error:
            raise ScanError("The security scan took too long.") from error
        except (OSError, json.JSONDecodeError) as error:
            raise ScanError(f"The security scan failed to run: {error}") from error

    # A file Semgrep could not parse was not checked, so that is a failure too.
    if result.returncode != 0 or data["errors"]:
        details = "; ".join(e.get("message", "") for e in data["errors"])
        raise ScanError(f"The security scan was incomplete. {details[:500]}")

    return [
        Finding(
            rule=item["check_id"].rsplit(".", 1)[-1],
            path=item["path"].replace("\\", "/"),
            line=item["start"]["line"],
            severity=item["extra"]["severity"],
            message=item["extra"]["message"],
        )
        for item in data["results"]
    ]


def _syntax_errors(files: dict[str, str]) -> list[Finding]:
    findings = []
    for path, content in files.items():
        if not path.endswith(".py"):
            continue
        try:
            ast.parse(content)
        except (SyntaxError, ValueError) as error:
            line = getattr(error, "lineno", None) or 0
            message = "This file is not valid Python, so it cannot be checked."
            findings.append(Finding("syntax-error", path, line, "ERROR", message))
    return findings


def report(findings: list[Finding]) -> str:
    if not findings:
        return "Security scan: no findings."
    lines = ["Security scan findings:"]
    for f in findings:
        level = "HIGH" if f.blocks else "warning"
        lines.append(f"- [{level}] {f.path}:{f.line} {f.rule}: {f.message}")
    return "\n".join(lines)


def _semgrep() -> str:
    """Prefer the Semgrep installed beside this Python."""
    folder = str(Path(sys.executable).parent)
    found = shutil.which("semgrep", path=folder) or shutil.which("semgrep")
    if not found:
        raise ScanError("Semgrep is not installed. Run: pip install -r requirements.txt")
    return found
