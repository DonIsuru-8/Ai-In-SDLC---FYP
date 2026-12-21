# AI-Driven SDLC Framework for Solo Developers

COMP1682 Final Year Project.

An orchestrator that guides a solo developer through nine SDLC stages with LLM agents.
The developer approves each stage, decisions are logged, and a security gate blocks
unresolved high-severity findings.

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Generated code is written to `generated/`. Running its tests executes AI-written code
on your computer, so read it before you agree. It is not sandboxed.

At the Security and Quality stage, Semgrep scans the generated code with the rules in
`sdlc/rules.yml`. HIGH findings block the stage until the code is fixed.

When all nine stages are approved, `PROJECT.md` in the project's `generated/` folder
records each output, the decision log and requirements traceability.

## Web interface

Needs Node.js. Build it once, and again after changing the frontend:

```powershell
cd frontend
npm install
npm run build
cd ..
```

Then run `python -m sdlc.web` (add `--fake` for the free offline model) and open
http://127.0.0.1:8000. Frontend tests: `npm test` inside `frontend`.

## Test

```powershell
python -m pytest
```

## Run

```powershell
python -m sdlc          # uses Claude, needs ANTHROPIC_API_KEY in a .env file
python -m sdlc --fake   # free and offline, no key needed
```
