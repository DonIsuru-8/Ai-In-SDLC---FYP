"""Writes generated code to its own folder and runs its tests.

This is not a sandbox: generated code runs with the developer's own permissions,
which is why the terminal interface asks before running it.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_BLOCK = re.compile(
    r"^=== FILE: (.+?) ===[ \t]*\n(.*?)^=== END FILE ===[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")  # no "..", no hidden files
_SUFFIXES = {".py", ".txt", ".md", ".json", ".html", ".css", ".js", ".sql"}
_MANIFEST = "sdlc_files.json"
_PYTEST_INI = "[pytest]\ntestpaths = tests\npythonpath = .\n"


def parse_files(text: str) -> dict[str, str]:
    """Extract the files from a proposal, rejecting unsafe paths."""
    files = {}
    for path, content in _BLOCK.findall(text.replace("\r\n", "\n")):
        path = path.strip().replace("\\", "/")
        parts = path.split("/")
        if (
            not all(_PART.fullmatch(part) for part in parts)
            or Path(path).suffix not in _SUFFIXES
            or path == _MANIFEST
        ):
            raise ValueError(f"Unsafe or unsupported file path: {path}")
        files[path] = content
    return files


def keep_unchanged_files(reply: str, previous: str) -> str:
    """Add back the earlier files that a revised proposal did not repeat."""
    returned = parse_files(reply)
    missing = [
        f"=== FILE: {path} ===\n{content}=== END FILE ===\n"
        for path, content in parse_files(previous).items()
        if path not in returned
    ]
    if not missing:
        return reply
    return "\n".join([reply, "Unchanged files, kept from before:", *missing])


def development_files(text: str) -> dict[str, str]:
    files = parse_files(text)
    if not any(path.endswith(".py") for path in files):
        raise ValueError("The proposal has no Python files. Ask for a revision.")
    if any(path.lower().startswith("tests/") for path in files):
        raise ValueError("Tests belong to the Testing stage. Ask for a revision.")
    return files


def test_files(text: str) -> dict[str, str]:
    files = parse_files(text)
    if not files or not all(path.startswith("tests/") for path in files):
        raise ValueError("Test files must all be inside tests/. Ask for a revision.")
    return files


class Workspace:
    def __init__(self, root: str | Path, project_name: str) -> None:
        slug = re.sub(r"[^a-z0-9]+", "-", project_name.lower()).strip("-")
        digest = hashlib.sha1(project_name.encode()).hexdigest()[:6]
        self.folder = Path(root) / f"{slug or 'project'}-{digest}"

    def write(self, files: dict[str, str]) -> None:
        """Replace previously generated files. Files you added yourself are kept."""
        self.folder.mkdir(parents=True, exist_ok=True)
        manifest = self.folder / _MANIFEST
        if manifest.exists():
            for old in json.loads(manifest.read_text(encoding="utf-8")):
                if old not in files:
                    (self.folder / old).unlink(missing_ok=True)

        for path, content in files.items():
            target = self.folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        manifest.write_text(json.dumps(sorted(files)), encoding="utf-8")
        (self.folder / "pytest.ini").write_text(_PYTEST_INI, encoding="utf-8")

    def run_tests(self, timeout: int = 120) -> tuple[bool, str]:
        """Run the generated tests. Returns whether they passed and the report."""
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("ANTHROPIC_")  # keep the API key away from it
        }
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        command += ["-c", "pytest.ini", "--rootdir", "."]
        try:
            result = subprocess.run(
                command,
                cwd=self.folder,
                env=env,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            return False, f"Tests did not finish within {timeout} seconds."
        report = (result.stdout + result.stderr)[-4000:]
        return result.returncode == 0, report
