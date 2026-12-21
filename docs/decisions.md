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
