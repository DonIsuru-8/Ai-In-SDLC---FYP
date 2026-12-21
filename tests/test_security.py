import pytest

from sdlc import security
from sdlc.llm import FakeLLM
from sdlc.orchestrator import Orchestrator
from sdlc.stages import Stage
from sdlc.state import Action, ProjectState, StageError
from sdlc.storage import ProjectStore

BAD_CODE = {
    "sql-built-from-strings": 'db.execute(f"SELECT * FROM u WHERE n = \'{name}\'")',
    "eval-or-exec": "eval(user_input)",
    "shell-command": "import os\nos.system(command)",
    "unsafe-deserialisation": "import pickle\npickle.loads(data)",
    "weak-hash": "import hashlib\nhashlib.md5(data)",
    "fast-password-hash": "import hashlib\nhashlib.sha256(password.encode())",
    "hardcoded-secret": 'ADMIN_PASSWORD = "admin123"',
}


def test_every_known_bad_pattern_is_found():
    files = {f"f{i}.py": code + "\n" for i, code in enumerate(BAD_CODE.values())}

    findings = security.scan(files)

    assert {f.rule for f in findings if f.blocks} == set(BAD_CODE)


def test_safe_code_has_no_findings():
    safe = (
        "import hashlib\nimport os\n"
        'db.execute("SELECT * FROM u WHERE n = ?", (name,))\n'
        "hashlib.scrypt(password, salt=os.urandom(16), n=2**14, r=8, p=1)\n"
    )

    assert security.scan({"app.py": safe}) == []


def test_a_nosemgrep_comment_cannot_hide_a_finding():
    assert security.scan({"app.py": "eval(x)  # nosemgrep\n"})


def test_code_that_cannot_be_parsed_is_not_treated_as_safe():
    findings = security.scan({"app.py": "def broken(:\n    eval(x)\n"})

    assert [(f.rule, f.blocks) for f in findings] == [("syntax-error", True)]


def test_bad_code_blocks_the_stage_until_it_is_fixed(tmp_path):
    class UnsafeThenFixed(FakeLLM):
        unsafe = True
        prompt = ""

        def complete(self, system, prompt):
            self.prompt = prompt
            reply = super().complete(system, prompt)
            if self.unsafe:
                reply = reply.replace("return a + b", "return eval(a)")
                reply = reply.replace("add(2, 3) == 5", "add('5', 0) == 5")
            return reply

    llm = UnsafeThenFixed()
    store = ProjectStore(tmp_path / "test.db")
    orchestrator = Orchestrator(ProjectState("Shop", "Idea"), llm, store, tmp_path)

    def build_to_security():
        while orchestrator.state.current_stage is not Stage.SECURITY:
            orchestrator.propose()
            if orchestrator.state.current_stage is Stage.TESTING:
                assert orchestrator.run_tests()[0]
            orchestrator.approve("ok")
        orchestrator.propose()

    build_to_security()
    with pytest.raises(StageError, match="security gate"):
        orchestrator.approve("ok")
    assert orchestrator.state.log[-1].action is Action.BLOCKED

    llm.unsafe = False
    orchestrator.reopen(Stage.DEVELOPMENT, "remove eval")
    orchestrator.propose()
    assert "eval-or-exec" in llm.prompt
    orchestrator.approve("fixed")
    build_to_security()
    orchestrator.approve("clean")

    assert orchestrator.state.current_stage is Stage.VALIDATION
