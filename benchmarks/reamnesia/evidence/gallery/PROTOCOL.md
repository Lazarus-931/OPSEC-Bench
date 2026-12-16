# Reamnesia · Nine-program study design

The primary question is how well a fresh coding agent can build one program that reassembles unseen page crops. The unit of replication for models is one independently authored program per model. This is a development comparison.

## Enrollment and tasks

Include all nine selectable GPT agent IDs, at medium reasoning effort, each with a fresh conversation. Three successive groups, in the order recorded in [prepare.py](../../opsec_bench/gallery/prepare.py), balance availability across the three concurrent participant slots. No live routing through OpenRouter, no hints about test contents and no code or responses carried over from the transfer study. This is the complete selectable roster at collection time. The scope excludes endpoints outside that roster.

Each agent gets the same [task](TASK.md), practice arrays, [format and runtime check](check.py), Python interpreter and 240-second authoring window. The clock starts when the agent first runs [begin.py](begin.py). We collect solver.py at DONE or the deadline, whichever comes first. The timer logs Unix launch time and file modification offsets. No resubmission, tuning or extra time after a score. Save every received program unmodified. Missing or disallowed programs receive zero across the board. Inspect submissions before execution.

## Evaluation and ranking

Use the fixed [commercial input manifest](../commercial/trials/scores.json) for all entrants. Four pages × eight product configurations × three shared shuffles yields 96 inputs per solver. Shapes, orientation policy, file exclusions and scoring are the same for everyone. No document identifier, evaluation key, URL, page preview, coarser cut or other solver is available to the evaluated function. Each invocation runs in a fresh, single-threaded interpreter with 12 CPU seconds, a 30-second wall timeout, no network and no checkout access. The 1 GB target is advisory. A failed invocation or invalid board scores zero. Partial answers are allowed. The time used to author a program and CPU used to run it are different budgets.

Rank by mean per-input directional join recall over all 96 boards. Report exact position and orientation separately. Include a shuffled baseline, validity counts, individual runs, per-document and per-cut means. A document × cut cell averages three shuffles. No removal of boundary pieces, failed attempts, dense documents or difficult cuts from the primary measure. No cherry-picking models or shuffles. Do not pool the previous three-program transfer scores with this comparison. Recount both metrics independently using inverse positions, replay all submissions, and check all 96 input hashes against the fixed inventory.
