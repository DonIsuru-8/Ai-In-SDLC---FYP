"""The web API. Run with: python -m sdlc.web

It serves one developer on their own computer. It can spend API credit and run
generated code, so it only listens locally and refuses requests from other websites.
"""

import argparse
import threading
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from sdlc import trace
from sdlc.llm import DEFAULT_MODEL, LLM, ClaudeLLM, FakeLLM, LLMError
from sdlc.orchestrator import Orchestrator
from sdlc.security import ScanError
from sdlc.stages import Stage
from sdlc.state import ProjectState, StageError
from sdlc.storage import ProjectStore

# Another website cannot send this header without the browser asking first,
# and this API never gives permission.
HEADER = "X-SDLC"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class NewProject(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"^[\w -]+$")
    idea: str = Field(min_length=1, max_length=5000)


class Reason(BaseModel):
    reason: str = Field(max_length=5000)


class Reopen(Reason):
    stage: int = Field(ge=1, le=len(Stage))


class RunTests(BaseModel):
    confirm: bool  # the developer has read the code and agrees to run it


def create_app(
    store: ProjectStore, llm: LLM, output_dir: str | Path = "generated"
) -> FastAPI:
    app = FastAPI(title="AI SDLC Orchestrator")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    lock = threading.Lock()  # one change at a time, so nothing is overwritten

    @app.middleware("http")
    async def require_header(request: Request, call_next):
        if request.method not in ("GET", "HEAD") and HEADER not in request.headers:
            return JSONResponse({"detail": "Request refused."}, status_code=403)
        return await call_next(request)

    @app.exception_handler(StageError)
    @app.exception_handler(ValueError)
    def refused(request: Request, error: Exception):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.exception_handler(LLMError)
    @app.exception_handler(ScanError)
    def unavailable(request: Request, error: Exception):
        return JSONResponse({"detail": str(error)}, status_code=502)

    def open_project(name: str) -> Orchestrator:
        state = store.load(name)
        if state is None:
            raise HTTPException(404, "No such project.")
        return Orchestrator(state, llm, store, output_dir)

    def view(orchestrator: Orchestrator) -> dict:
        state = orchestrator.state
        current = state.current_stage
        return {
            "name": state.name,
            "idea": state.idea,
            "current": current.number if current else None,
            "stages": [
                {
                    "number": s.number,
                    "title": s.title,
                    "status": state.statuses[s].value,
                    "output": state.outputs.get(s),
                }
                for s in Stage
            ],
            "draft": state.drafts.get(current),
            "testsPassed": state.tests_passed,
            "testReport": state.test_report,
            "scanReport": state.scan_report,
            "traceability": trace.traceability(state),
            "folder": str(orchestrator.workspace.folder.resolve()),
            "log": [d.to_dict() for d in state.log],
        }

    def change(name: str, action) -> dict:
        with lock:
            orchestrator = open_project(name)
            action(orchestrator)
            return view(orchestrator)

    @app.get("/api/projects")
    def projects() -> list[str]:
        return store.names()

    @app.post("/api/projects", status_code=201)
    def create(project: NewProject) -> dict:
        name, idea = project.name.strip(), project.idea.strip()
        if not name or not idea:
            raise ValueError("A project needs a name and an idea.")
        with lock:
            if store.load(name):
                raise ValueError("A project with that name already exists.")
            store.save(ProjectState(name, idea))
            return view(open_project(name))

    @app.get("/api/projects/{name}")
    def show(name: str) -> dict:
        return view(open_project(name))

    @app.post("/api/projects/{name}/propose")
    def propose(name: str) -> dict:
        return change(name, lambda o: o.propose())

    @app.post("/api/projects/{name}/approve")
    def approve(name: str, body: Reason) -> dict:
        return change(name, lambda o: o.approve(body.reason))

    @app.post("/api/projects/{name}/revise")
    def revise(name: str, body: Reason) -> dict:
        return change(name, lambda o: o.revise(body.reason))

    @app.post("/api/projects/{name}/reopen")
    def reopen(name: str, body: Reopen) -> dict:
        stage = list(Stage)[body.stage - 1]
        return change(name, lambda o: o.reopen(stage, body.reason))

    @app.post("/api/projects/{name}/run-tests")
    def run_tests(name: str, body: RunTests) -> dict:
        if not body.confirm:
            raise ValueError("Confirm that you have read the code before running it.")
        return change(name, lambda o: o.run_tests())

    if FRONTEND.is_dir():
        app.mount("/", StaticFiles(directory=FRONTEND, html=True))
    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(prog="sdlc.web", description=__doc__)
    parser.add_argument("--db", default="sdlc.db", help="where projects are saved")
    parser.add_argument("--fake", action="store_true", help="free offline model")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Claude model ID")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    load_dotenv(".env", encoding="utf-8-sig")
    llm = FakeLLM() if args.fake else ClaudeLLM(args.model)
    uvicorn.run(create_app(ProjectStore(args.db), llm), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
