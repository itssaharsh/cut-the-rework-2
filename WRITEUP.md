# One small reader, and each company's own past

Saharsh, solo, all eight jobs. Points are out of 90, without cost.

**One step in practice company D01.** Its five entities call it "Gather the risk rating", "Collect the risk score", "Obtain the exposure grade", "Obtain each exposure grade" and "Collect the risk rating". Our code lines up the five checklists of that process and joins the names. A rule adds: "pulling together the exposure grade for Provider change (bulk) may not be delegated to software." A small open model compares that sentence with plain statements. It supports "Software is not allowed to do this" (1.38) far more than "This step must not be removed or skipped" (0.27), so a person keeps the step. In month 5, agent A08 makes 2,400 errors in 4,000 runs. We stop the 36 steps it has had, the same 36 as the approver, and send only the answers that moved.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **88.0** | 72.3 | 14.3 | 47.0 |
| Hard test, 11 companies, 3 runs | **86.3** | | | 20.5 |
| One industry kept out at a time, 18 companies | **86.2** | | | 21.0 |

The last two rows are the training and practice companies we built on, rewritten: made-up step names, renamed log fields, a third of the dates in a form no practice company uses, 99% of the sentences new. Our AI coding agent wrote those sentences; they were kept apart for this test, and no rule was written from them. To repeat it: `python stress.py --kit <kit>/round-2 --new --sentences SEALED`, and the same with `--industries --words 0`; `--plain` scores your plain code.

**What our work adds:** we train no weights. `full` minus `untrained`, 74 points, is what our reading and learning inside each company bring to the same model. The four readings of the model are worth 3.8 points of `full`, 10.8 of `off` and 3.6 of the hard test. With 0 to 12 past corrections we score 77.9 to 78.2; with the full history, 88.0.

**What it costs:** 148 tokens and 0.6 seconds per company over your 18, on four virtual processors, no graphics card. A first company alone takes 1,738 tokens and 2.5 seconds; four companies average 537 and 1.1.

**What we learned:** an approval proves something only when nothing else explains it. A step can stay with a person because a rule says so, or because money needs a signature. Once we counted only approvals with a single possible reason, last year's work never contradicted itself: 0 of 174 rule sentences in 18 companies.

## How it works

What a sentence names decides what kind of fact it is. The model reads four open questions: control or reserved to a person; fixed rule, judgement or routine; what a new staffing approver cares about; which project comes first. Where last year's approver has already settled the same sentence, that decides; everywhere else the model decides alone.

**The sequence**, the same for every company: (1) line up checklists, instructions and logs to find which names and columns match; (2) the model reads the open sentences; (3) a helper tries every unwritten habit on the company's past approved work and keeps the one that reproduces most of it, and code answers jobs 1 to 5; (4) it learns the staffing approvers, and code fills the teams; (5) the scheduler builds the plan; (6) each month's records go through the same steps, and only what moved is sent. This is our scaffold; the model calls no tools itself.

**When it asks.** With the approvals behind each rule sentence hidden, the model alone agreed with the approver on 174 of 174 sentences in your wording and 254 of 308 in the rewrites we worked with. Every miss kept a step for a person that the approver had opened to software. So `questions.jsonl` asks which agent takes a step that only the model's reading keeps for a person, and about steps that hang on a habit no approval shows.

## How to read the folders

- `untrained/` is the bare model picking each field from plain statements (`bare.py`): no rules, examples or links between files; upskilling and monthly changes stay empty.
- `runs/` agree because nothing is random (the plan search has a fixed seed). `card_off/` equals `full/`: the card's general rules are built into the code.
- Process numbers carry no weight: we reported that the lower number goes first in every known dependency memo and never used it, and `test_rework.py` shuffles them without moving an answer.
- Python 3.11 or later; every command is in `run.json`.
- An AI coding agent wrote most of the code. No hosted model's output became labels or answers. From your kit (MIT, see `NOTICE`): the word list in `model.json` is `train_vocab.json`; the file helpers and the first terms of the staffing score follow `plain_code.py`. Two lookup lines in `rework/staff.py` are the same as in Mukesh's `team5/job6.py`. Ideas: Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`), one meaning per sentence pattern, and a company explains its own words; Filippo Gombac (`filobayesian/cut-the-rework-second-shift`), replaying past approvals to tell the approvers apart.
