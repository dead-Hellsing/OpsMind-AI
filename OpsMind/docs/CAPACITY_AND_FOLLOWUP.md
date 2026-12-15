# Capacity planning and solution follow-up

This phase adds dated capacity checks, reported remaining effort, and delivery follow-up after approval. It does not generate project task plans or introduce employee accounts.

## Scheduling policy

The current work calendar is Monday–Friday. Each employee's weekly capacity is divided evenly over five workdays. Task effort is spread evenly from the later of its start date and today through its deadline, including the deadline's workday. A candidate must have room on every affected day, not just enough aggregate free hours.

Reported `remaining_hours` take precedence. Without a reported estimate of remaining effort, the full original estimate is reserved conservatively. Completion percentages never imply hours of labor remaining. Completing a task releases its reservation.

Overdue unfinished tasks continue consuming capacity over the next five workdays. This recovery assumption does not move their deadline or claim that the overdue commitment can still be met. A task with no working days before its deadline cannot receive an assignment under this policy.

Untracked weekly commitments are inferred conservatively from the existing booked-hours ledger minus estimates of assigned unfinished tasks, with a floor of zero. The employee editor presents these as weekly commitments outside OpsMind. Existing booked estimates remain available internally for compatibility; the team dashboard and model tools use dated scheduled load.

Planning, model availability tools, reassignment, split-task recipients, assigned-task date changes, and deadline extensions use the same capacity service. Approval rechecks run inside the write transaction. An extension can be rejected if spreading the work into its new window would overbook later days.

The policy is a planning approximation: it assumes even effort, a common workweek, and recurring outside commitments. It does not yet model holidays, leave dates, uneven daily effort, or dependency-aware start-date optimization. Schedule-risk percentages retain the existing linear timeline heuristic; they are not a forecast of delivery probability.

## Follow-up

Every newly approved action captures task progress and the latest progress-history identifier in the same transaction as execution. Split actions include both the retained task and the delegated task. Historical actions without an execution baseline are not backfilled with invented measurements.

| Status | Meaning |
| --- | --- |
| Awaiting update | No progress update after execution; execution alone is not delivery. |
| Progress observed | The latest update shows new delivery progress, and unfinished work is not currently blocked or at high schedule risk. |
| Needs review | New evidence shows continued blockage, high risk, regression, or no new delivery progress. |
| Completed | All work covered by the action is completed. |
| Superseded | A newer approved action is being followed for that task. |

Follow-up is recalculated when the workspace is read or refreshed. It observes progress and flags the need for another assessment; it does not prove that an action caused the improvement, automatically approve another action, or run a background scheduler.

## Persistence and UI

`Task_Effort` and `Action_Followups` are additive tables. Existing operational rows were backed up and their counts checked across initialization. The API exposes a read-only capacity preview; the frontend adds remaining-hours input, dated team load, and Solution follow-up. The refreshed navy/teal palette uses separate amber, red, blue, and green state colors.

Regression coverage includes nonoverlapping and overlapping weeks, long versus short work windows, overdue reservations, effort reporting, stale approvals, conflicting extensions, and follow-up across both halves of a split task.
