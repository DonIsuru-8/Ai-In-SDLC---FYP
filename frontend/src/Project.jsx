import { useState } from "react";

const DEVELOPMENT = 4;
const TESTING = 5;
const SECURITY = 6;

const STATUS = {
  pending: "Not approved",
  approved: "Approved",
  needs_reapproval: "Needs re-approval",
};

export default function Project({ project, busy, send }) {
  const [selected, setSelected] = useState(null);
  const [reason, setReason] = useState("");

  const current = project.stages.find((s) => s.number === project.current);
  const shown = project.stages.find((s) => s.number === selected) ?? current;
  const isCurrent = shown && shown.number === project.current;
  const path = `/${encodeURIComponent(project.name)}`;

  async function act(message, action, body) {
    if (await send(message, `${path}/${action}`, body)) {
      setReason("");
      setSelected(null);
    }
  }

  function runTests() {
    const question =
      "This runs AI-written code on your computer. It is not sandboxed.\n\n" +
      `Have you read the code and tests? They will be written to:\n${project.folder}`;
    if (window.confirm(question)) {
      act("Running the tests...", "run-tests", { confirm: true });
    }
  }

  const reasonBox = (label) => (
    <label>
      {label}
      <textarea rows="3" value={reason} onChange={(e) => setReason(e.target.value)} />
    </label>
  );

  return (
    <div className="layout">
      <nav aria-label="Stages">
        {project.stages.map((stage) => (
          <button
            key={stage.number}
            className={`stage ${stage.status}`}
            aria-current={shown?.number === stage.number ? "step" : undefined}
            onClick={() => setSelected(stage.number)}
          >
            <strong>{stage.number}. {stage.title}</strong>
            <small>{stage.number === project.current ? "Current" : STATUS[stage.status]}</small>
          </button>
        ))}
      </nav>

      <section className="card">
        <p className="idea">{project.idea}</p>
        {!shown && (
          <>
            <h2>All nine stages are approved</h2>
            <p>The project record is in {project.folder}\PROJECT.md</p>
            <pre>{project.traceability}</pre>
          </>
        )}
        {shown && <h2>{shown.number}. {shown.title}</h2>}

        {isCurrent && (
          <>
            {shown.number === SECURITY && project.scanReport && <pre className="report">{project.scanReport}</pre>}
            {shown.number > SECURITY && <pre className="report">{project.traceability}</pre>}
            {!project.draft && (
              <button disabled={busy} onClick={() => act("Asking the agent. This can take a few minutes...", "propose", {})}>
                Get proposal
              </button>
            )}
            {project.draft && (
              <>
                <pre>{project.draft}</pre>
                {shown.number === TESTING && (
                  <>
                    <button disabled={busy} onClick={runTests}>Run tests</button>
                    <p className={project.testsPassed ? "passed" : "failed"}>
                      {project.testsPassed ? "Tests passed." : "Tests must pass before you can approve."}
                    </p>
                  </>
                )}
                {project.testReport && (shown.number === TESTING || shown.number === DEVELOPMENT) && (
                  <pre className="report">{project.testReport}</pre>
                )}
                {reasonBox("Why do you approve it, or what should change?")}
                <button disabled={busy || !reason.trim()} onClick={() => act("Saving...", "approve", { reason })}>
                  Approve
                </button>
                <button disabled={busy || !reason.trim()} onClick={() => act("Saving...", "revise", { reason })}>
                  Ask for changes
                </button>
              </>
            )}
          </>
        )}

        {shown && !isCurrent && (
          shown.output ? <pre>{shown.output}</pre> : <p>Nothing approved for this stage yet.</p>
        )}
        {shown && shown.status === "approved" && (
          <>
            {reasonBox("Why reopen it? Later stages will need re-approval.")}
            <button disabled={busy || !reason.trim()} onClick={() => act("Reopening...", "reopen", { stage: shown.number, reason })}>
              Reopen stage
            </button>
          </>
        )}

        {project.log.length > 0 && (
          <details>
            <summary>Decision log ({project.log.length})</summary>
            <ul>
              {project.log.map((entry, index) => (
                <li key={index}>
                  {entry.stage} · {entry.action.replace("_", " ")} · {entry.reason}
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>
    </div>
  );
}
