# Design decisions

## 1. Start from a new codebase
No earlier prototype code is reused.

## 2. Generated projects are Python only
One language keeps testing and security scanning manageable within the project time.

## 3. Stage order is enforced by the project state
Only the current stage can be approved, so no caller can skip a stage.

## 4. Approved stages can be reopened
Later approved stages are marked for re-approval, so they cannot silently disagree
with a changed earlier decision. This supports traceability.

## 5. The decision log is append-only
Reopening adds an entry and never rewrites history.

## 6. Revision requests are logged
Each request is stored with the rejected proposal. The evaluation plan measures how
often developers revise a proposed output, and the log provides that count.

## 7. Proposals are saved until decided
Restarting shows the same proposal, so no model call is paid for twice.

## 8. Each project is one JSON record in SQLite
State and decision log are saved together in one transaction. This can be split into
separate tables if querying across projects becomes necessary.
