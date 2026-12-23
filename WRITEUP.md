# One small reader, and each company's own past

Saharsh, solo, all eight jobs. Points are out of 90, without cost.

A sentence model takes two sentences and says how far the first supports the second; it writes nothing. Ours is small, open and used as published, for the sentences whose meaning is open. Plain code does the rest and learns each company's words and habits from its own approved work.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **87.1** | 71.6 | 14.3 | 47.0 |
| Hard test, 11 companies, 3 runs | **85.6** | | | 21.2 |
| One industry kept out at a time, 18 companies | **85.7** | | | 21.6 |

In the last two rows every step name, layout and log field is made up and every fact is said in new sentences, of which we only ever saw the total score. That is the worst case for a word list; on your hidden set the plain code scores 26.6. We studied our mistakes on these companies while building: the words are new, the companies are not. Only your sealed companies are a blind test.

**We train no weights, so `full` minus `untrained` is not an effect of training.** A small trained layer added about a quarter of a point on the hard test and nothing on practice; better wording of our questions gave the same, so we took it out. (Without a context folder it did help: 73.2 against 71.6.) The gain comes from reading unseen sentences and from learning inside each company. With 0 to 12 past corrections we score 77.1 to 77.4; with the full history, 87.1.

## How it works

A company explains its own words: an instruction, a log line and the next entity's checklist describe the same step, so lining them up shows which names match. What a sentence names decides what kind of fact it is. The model settles four questions: control or reserved to a person; fixed rule, judgement or routine; what a new staffing approver cares about; which project comes first. For unwritten habits we keep the setting that reproduces what this company approved before. Each month's records change that picture; we solve again and send only what moved.

## A hint we do not use

In every dependency memo, 99 of 99 in training and 31 of 31 in practice, the process that goes first has the lower number. We never use it: `test_rework.py` deals out new numbers and gets the same answers. You may want to shuffle them.

## Before you trust it

- Code decides everything except those four readings, in a fixed order. The model does not choose when tools run (`run.json`).
- `untrained/` picks every field from a list of statements (`bare.py`), because this model cannot follow an instruction. It leaves upskilling and monthly changes empty, and scores below your plain code.
- `runs/` agree because nothing is random (the plan search has a fixed seed). `card_off/` equals `full/`: we never read the card.
- Not in the files: the sponsor's weights in 20 of 113 departments. Not checked: speed on an L4; energy and education.
- An AI coding agent wrote most of the code. No hosted model's output became labels or answers. No code is copied. Ideas: Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`), one meaning per sentence pattern, and a company explains its own words; Filippo Gombac (`filobayesian/cut-the-rework-second-shift`), replaying past approvals to tell the approvers apart.
