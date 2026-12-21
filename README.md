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

## Test

```powershell
python -m pytest
```

## Run

```powershell
python -m sdlc
```

The model is currently a fake one, so no API key is needed.
