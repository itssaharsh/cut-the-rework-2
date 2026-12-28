# Cut the Rework, Round 2: one small reader, and each company's own past

A 71-million-parameter open model, used as published, reads the sentences whose meaning is open. Plain code does the rest and learns each company's words and habits from its own approved work. All eight jobs, on a processor, 0.6 seconds per company.

| Points of 90 | ours | your plain code |
|---|---|---|
| 4 practice companies | **88.0** | 47.0 |
| Hard test: step names, log fields and 99% of the sentences rewritten, 11 companies, 3 runs | **86.3** | 20.5 |

**Example.** One step, five names: "Gather the risk rating", "Collect the risk score", "Obtain the exposure grade", "Obtain each exposure grade", "Collect the risk rating". A rule says it "may not be delegated to software", so a person keeps it. When an agent starts failing in month 5, we stop the same 36 steps as the approver.

```
pip install -r requirements.txt
python run.py --data <folder of companies> --out <folder>
```

The one-page write-up: [WRITEUP.md](WRITEUP.md). The rest of this page is the detail behind it.

## How it works

What a sentence names decides what kind of fact it is. The model reads four open questions: control or reserved to a person; fixed rule, judgement or routine; what a new staffing approver cares about; which project comes first. Where last year's approver has already settled the same sentence, that decides; everywhere else the model decides alone.

The sequence, the same for every company:

1. Line up checklists, instructions and logs to find which names and columns match.
2. The model reads the open sentences.
3. A helper tries every unwritten habit on the company's past approved work and keeps the one that reproduces most of it, and code answers jobs 1 to 5.
4. It learns the staffing approvers, and code fills the teams.
5. The scheduler builds the plan.
6. Each month's records go through the same steps, and only what moved is sent.

This is our scaffold; the model calls no tools itself. `run.json` lists the tools.

## The tests

The hard test and the industry test are the training and practice companies we built on, rewritten: made-up step names, renamed log fields, a third of the dates in a form no practice company uses, 99% of the sentences new. Our AI coding agent wrote those sentences; they were kept apart for this test, and no rule was written from them.

```
python stress.py --kit <kit>/round-2 --new --sentences SEALED
python stress.py --kit <kit>/round-2 --industries --words 0 --new --sentences SEALED
```

`--plain` scores your plain code. `test_rework.py` shuffles process numbers and log columns and checks that no answer moves. Python 3.11 or later; every command is in `run.json`.

## When it asks

With the approvals behind each rule sentence hidden, the model alone agreed with the approver on 174 of 174 sentences in your wording and 254 of 308 in the rewrites we worked with. Every miss kept a step for a person that the approver had opened to software. So `questions.jsonl` asks which agent takes a step that only the model's reading keeps for a person, and about steps that hang on a habit no approval shows.

## How to read the folders

- `untrained/` is the bare model picking each field from plain statements (`bare.py`): no rules, examples or links between files; upskilling and monthly changes stay empty. Made on 24 December with the same model in PyTorch; with today's ONNX engine `bare.py` scores 14.2 on the practice companies instead of 14.3.
- `runs/` agree because nothing is random (the plan search has a fixed seed). `card_off/` equals `full/`: the card's general rules are built into the code.

## What it builds on

No hosted model's output became labels or answers. From your kit (MIT, see `NOTICE`): the word list in `model.json` is `train_vocab.json`; the file helpers and the first terms of the staffing score follow `plain_code.py`. Two lookup lines in `rework/staff.py` are the same as in Mukesh's `team5/job6.py`. Ideas: Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`), one meaning per sentence pattern, and a company explains its own words; Filippo Gombac (`filobayesian/cut-the-rework-second-shift`), replaying past approvals to tell the approvers apart. An AI coding agent wrote most of the code.
