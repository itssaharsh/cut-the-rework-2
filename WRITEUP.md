# One small reader, and each company's own past

Saharsh, solo, all eight jobs. Points are out of 90, without cost.

A sentence model takes two sentences and says how far the first supports the second; it writes nothing. Ours is small, open and used as published, for the sentences whose meaning is open. Plain code does the rest and learns each company's words and habits from its own approved work.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **87.1** | 71.6 | 14.3 | 47.0 |
| Hard test, 11 companies, 3 runs | **85.6** | | | 20.5 |
| One industry kept out at a time, 18 companies | **85.7** | | | 21.0 |

The last two rows are the training and practice companies we built on, rewritten: made-up step names, renamed log fields, a third of the dates in a form no practice company uses, 99% of the sentences new. Our AI coding agent wrote those sentences; they were kept apart for this test and not used for tuning. Made-up words are the worst case for a word list: on your hidden set the plain code scores 26.6. To repeat them: `python stress.py --kit <kit>/round-2 --new --sentences SEALED`, and the same with `--industries --words 0`; `--plain` scores your plain code.

**What our work adds:** we train no weights. `full` minus `untrained`, 73 points, is what our reading and learning inside each company bring to the same model. With 0 to 12 past corrections we score 77.1 to 77.4; with the full history, 87.1.

**What it costs:** 193 tokens and 2.1 seconds per company over your 18, on four virtual processors, no graphics card. Each sentence pattern is read once per run: a first company alone takes 2,551 tokens and 11 seconds, four companies average 737 and 2.8.

**What we learned:** a test only finds what it changes. The hidden companies write some dates as "9 Mar 2027", which no practice company does; our reader and our test now cover that form.

## How it works

An instruction, a log line and the next entity's checklist describe the same step, so lining them up shows which names match. What a sentence names decides what kind of fact it is. The model reads four open questions: control or reserved to a person; fixed rule, judgement or routine; what a new staffing approver cares about; which project comes first. Where the company's approver has already decided on the same sentence pattern, those decisions count next to the model's view and can outvote it. For unwritten habits, one helper scores every option against the company's past approved work and keeps the one that reproduces most of it.

**The sequence**, the same for every company: (1) line up the files to find which names and columns match; (2) the model reads the open sentences; (3) the helper learns the unwritten habits, and code answers jobs 1 to 5; (4) it learns the staffing approvers, and code fills the teams; (5) the scheduler builds the plan; (6) each month's records go through the same steps, and only what moved is sent. This is our scaffold: generic steps around the model, which calls no tools itself.

## Process numbers carry no weight

In all 130 training and practice memos on dependencies, the process that goes first has the lower number. We reported this and never used it. `test_rework.py` shuffles the numbers and the log columns of 18 companies, three times each: the answers stay the same.

## How to read the folders

- `untrained/` is the bare published model picking each field from plain statements (`bare.py`), with no rules, examples or links between files; upskilling and monthly changes stay empty there.
- `runs/` agree because nothing is random (the plan search has a fixed seed). `card_off/` equals `full/`: the card's general rules are built into the code.
- Python 3.11 or later; every command is in `run.json`.
- An AI coding agent wrote most of the code. No hosted model's output became labels or answers. From your kit (MIT, see `NOTICE`): the word list in `model.json` is `train_vocab.json`; the file helpers and the first terms of the staffing score follow `plain_code.py`. Two lookup lines in `rework/staff.py` are the same as in Mukesh's `team5/job6.py`. Ideas: Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`), one meaning per sentence pattern, and a company explains its own words; Filippo Gombac (`filobayesian/cut-the-rework-second-shift`), replaying past approvals to tell the approvers apart.
