"""Terminal interface."""

import argparse
from collections.abc import Callable

from sdlc.llm import LLM, FakeLLM
from sdlc.orchestrator import Orchestrator
from sdlc.stages import Stage
from sdlc.state import ProjectState, StageError
from sdlc.storage import ProjectStore

Ask = Callable[[str], str]
Show = Callable[[str], None]


def run(store: ProjectStore, llm: LLM, ask: Ask = input, show: Show = print) -> None:
    name = _ask_required("Project name: ", ask)
    state = store.load(name)
    if state is None:
        state = ProjectState(name, _ask_required("Describe your idea: ", ask))
        store.save(state)
    else:
        show(f"Resuming '{name}'.")
    orchestrator = Orchestrator(state, llm, store)

    while True:
        stage = state.current_stage
        if stage is None:
            show("\nAll nine stages are approved.")
            choice = ask("[b] go back  [q] quit: ").strip().lower()
        else:
            show(f"\n=== Stage {stage.number} of 9: {stage.title} ===")
            show(orchestrator.propose())
            choice = ask("[a] approve  [r] revise  [b] go back  [q] quit: ")
            choice = choice.strip().lower()

        try:
            if choice == "q":
                show("Progress saved.")
                return
            elif choice == "a" and stage is not None:
                orchestrator.approve(ask("Why do you approve it? "))
            elif choice == "r" and stage is not None:
                orchestrator.revise(ask("What should change? "))
            elif choice == "b":
                number = ask("Stage number to reopen (1-9): ").strip()
                if number not in [str(s.number) for s in Stage]:
                    show("Enter a number from 1 to 9.")
                    continue
                orchestrator.reopen(list(Stage)[int(number) - 1], ask("Why? "))
            else:
                show("Unknown choice.")
        except (StageError, ValueError) as error:
            show(str(error))


def _ask_required(question: str, ask: Ask) -> str:
    answer = ""
    while not answer:
        answer = ask(question).strip()
    return answer


def main() -> None:
    parser = argparse.ArgumentParser(prog="sdlc", description=__doc__)
    parser.add_argument("--db", default="sdlc.db", help="where projects are saved")
    args = parser.parse_args()
    try:
        run(ProjectStore(args.db), FakeLLM())
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Approved and revised stages are saved.")
