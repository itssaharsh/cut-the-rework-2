# One small reader, and each company's own past

Saharsh, solo. All eight jobs. Points below are out of 90, because only you can measure cost.

A small open model (71 million parameters, used exactly as published) reads the sentences whose meaning is open. Plain code does the rest, and learns each company's words and habits from that company's own approved work.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **87.1** | 71.7 | running | 47.0 |
| Our hard test, 11 companies | **85.6** | | | not run |
| One industry kept out at a time, 18 companies | **85.7** | | | not run |

In the hard test every step name, name layout and log field is replaced by a made-up one, and every fact is said in new sentences that were set aside and never used to tune anything. Three runs: 85.8, 85.2, 85.7. The industry row has the same rewriting; its lowest industry is insurance at 82.2. In the kit's own words it is 87.3. One caution: we studied our mistakes on the training and practice companies while building, so in all these rows the words are new to us but the companies are not. Only your sealed companies are a blind test.

**We train no weights, so `full` minus `untrained` is not an effect of training.** We did train a small layer on the model first. It added about a quarter of a point on the hard test and nothing on practice. Better wording of our questions gave the same, so we took the layer out. (Without any context folder it did help: 73.2 against 71.7.) The gain comes from two things: a model that can read a sentence it has never seen, and learning inside each company. Take the context folder away and we lose 15 points.

## How it works

1. **Words.** A company explains its own words: a step's instruction, its log line and the next entity's checklist describe the same work in other words. Lining these up tells us which names mean the same step. What a new word means for the contract comes from last year's approved contracts.
2. **Facts.** What a sentence names decides what kind of fact it is. Two processes in a memo: one waits for the other. A person and a month in an HR note: someone leaves.
3. **Four open questions go to the model.** Is this rule a control, or work reserved to a person? Is this instruction a fixed rule, a judgement, or routine? What does the new staffing approver care about? Which project comes first? The model says how far the sentence supports a plain statement such as "A fixed rule decides this." It reads each sentence pattern once.
4. **Unwritten habits.** We try each possible preference and keep the one that reproduces what this company approved before. For staffing we keep a probability for each of the four kinds of approver and send the team most likely to be right under all of them.
5. **Changes.** Each month's records change the same picture of the company. We solve it again and send only the answers that moved.

## What we learned

- **What is left is mostly not in the files.** 20 of 113 departments have no approved ranking from last year, so their sponsor's weights cannot be known; where there is one, we get the weights right every time. Staffing is the same: when we are told the kind of approver, our formula picks the approved team and reviewer in 171 of 176 practice requests. In 65 of the 88 training departments the past teams fit more than one kind.
- **A hint we do not use.** In every dependency memo, 99 of 99 in training and 31 of 31 in practice, the process that must go first has the lower number. We never use process numbers. `test_rework.py` deals out new numbers and gets the same answers. You may want to shuffle them.
- **`untrained/` is weak for a plain reason.** This model cannot take an instruction. It can only say whether a text supports a statement. So it picks every field from a list of statements (`bare.py`). It cannot write upskilling plans or the monthly changes, and those stay empty.

## What to know before you trust it

- The model settles four readings. Code decides everything else, and the tools run in a fixed order: the model does not choose when to call them. They are listed in `run.json`.
- Not checked: speed on an L4, and energy and education companies, because no answers exist for them.
- An AI coding agent wrote most of the code. No hosted model's output was used for training, labels or answers.
- No code is copied. Ideas came from two public Round A entries. Mukesh (`mukeshkbj/cut-the-rework-round-a-team5`): one meaning per sentence pattern, and letting a company explain its own words. Filippo Gombac (`filobayesian/cut-the-rework-second-shift`): replaying past approvals to see which kind of approver would have made them.
