# One small reader, and each company's own past

Saharsh, solo, all eight jobs. Points are out of 90, without cost.

A sentence model takes two sentences and says how far the first supports the second; it writes nothing. Ours is small, open and used as published, for the sentences whose meaning is open. Plain code does the rest and learns each company's words and habits from its own approved work.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **87.1** | 71.6 | 14.3 | 47.0 |
| Hard test, 11 companies, 3 runs | **85.6** | | | 21.2 |
| One industry kept out at a time, 18 companies | **85.7** | | | 21.6 |

In the last two rows every step name, layout and log field is made up and every fact is said in new sentences, of which we only ever saw the total score. The companies are the training and practice ones we built on. Made-up words are the worst case for a word list: on your hidden set the plain code scores 26.6.

**What our work adds:** we train no weights. `full` minus `untrained`, 73 points, is what our reading and learning inside each company bring to the same model. With 0 to 12 past corrections we score 77.1 to 77.4; with the full history, 87.1. **What it costs:** 193 tokens and 3.3 seconds per company on four virtual processors, with no graphics card.

## How it works

A company explains its own words: an instruction, a log line and the next entity's checklist describe the same step, so lining them up shows which names match. What a sentence names decides what kind of fact it is. The model settles four questions: control or reserved to a person; fixed rule, judgement or routine; what a new staffing approver cares about; which project comes first.

For unwritten habits, one helper scores every option against this company's past approved work and keeps the one that reproduces most of it. It is the same for every company and is listed in `run.json`. Each month's records change the picture; we solve again and send only what moved.

**The sequence**, the same for every company: (1) line up the files to find which names and columns match; (2) the model reads the open sentences; (3) the helper learns the unwritten habits, and code answers jobs 1 to 5; (4) it learns the staffing approvers, and code fills the teams; (5) the scheduler builds the plan; (6) each month's records go through the same steps. This is our scaffold: generic steps around the model, which calls no tools itself.

## Process numbers carry no weight

In all 130 training and practice memos on dependencies, the process that goes first has the lower number. We reported this and never used it; you have since shuffled the hidden companies. Our answers in `full/` stayed the same, line for line, apart from the new numbers. `test_rework.py` repeats the check on the other 18 companies, three shuffles each.

## How to read the folders

- `untrained/` is the bare published model picking each field from plain statements (`bare.py`), with no rules, examples or links between files; upskilling and monthly changes stay empty in that arm.
- `runs/` agree because nothing is random (the plan search has a fixed seed). `card_off/` equals `full/`: we never read the card.
- Code decides everything except the four readings.
- An AI coding agent wrote most of the code. No hosted model's output became labels or answers. No code is copied. Ideas: Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`), one meaning per sentence pattern, and a company explains its own words; Filippo Gombac (`filobayesian/cut-the-rework-second-shift`), replaying past approvals to tell the approvers apart.
