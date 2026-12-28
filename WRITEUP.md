# One small reader, and each company's own past

Saharsh, solo, all eight jobs. Points are out of 90, without cost.

**One step in practice company D01.** Its five entities call it "Gather the risk rating", "Collect the risk score", "Obtain the exposure grade", "Obtain each exposure grade" and "Collect the risk rating". Our code lines up their checklists and joins the names. A rule says the step "may not be delegated to software". A small open model finds that this supports "Software is not allowed to do this" (1.38) far more than "This step must not be removed or skipped" (0.27), so a person keeps it. In month 5, agent A08 makes 2,400 errors in 4,000 runs. We stop the 36 steps it has had, the same 36 as the approver, and send only the answers that moved.

| | full | off | untrained | your plain code |
|---|---|---|---|---|
| 4 practice companies | **88.0** | 72.3 | 14.3 | 47.0 |
| Hard test, 11 companies, 3 runs | **86.3** | | | 20.5 |
| One industry kept out at a time, 18 companies | **86.2** | | | 21.0 |

The last two rows are the training and practice companies we built on, rewritten: new step names and log fields, 99% of the sentences new. Our AI coding agent wrote those sentences; they were kept apart for this test, and no rule was written from them.

**What our work adds:** we train no weights. `full` minus `untrained`, 74 points, is what our reading and learning inside each company bring to the same model. The model's four readings are worth 3.8 points of `full`, 10.8 of `off` and 3.6 of the hard test. With 0 to 12 past corrections we score 77.9 to 78.2; with the full history, 88.0.

**What it costs:** 148 tokens and 0.6 seconds per company over your 18, on four virtual processors, no graphics card. A first company alone takes 1,738 tokens and 2.5 seconds; four average 537 and 1.1.

**What we learned:** an approval proves something only when nothing else explains it. A step can stay with a person because a rule says so, or because money needs a signature. Once we counted only approvals with one possible reason, last year's work never contradicted itself: 0 of 174 rule sentences in 18 companies.

**The sequence**, our scaffold, the same for every company: (1) line up checklists and logs to match names; (2) the model reads four open questions: control or reserved to a person; rule, judgement or routine; what a new approver cares about; which project comes first; (3) a helper keeps the unwritten habits that best reproduce past approved work, and code answers jobs 1 to 5; (4) code learns the approvers and fills the teams; (5) a scheduler builds the plan; (6) each month's records go through the same steps. Where last year's approver settled the same sentence, that decides; elsewhere the model decides alone.

**When it asks:** with the approvals hidden, the model alone agreed with the approver on 174 of 174 rule sentences in your wording and 254 of 308 in our working rewrites. Every miss kept a step for a person that software was allowed to do. So `questions.jsonl` asks about steps that only the model's reading keeps for a person, or that hang on a habit no approval shows.

**Built on:** your kit (word list, file helpers, first terms of the staffing score); Mukesh's `cut-the-rework-round-a-team5` (two lookup lines, one meaning per sentence pattern, a company explains its own words); Filippo Gombac's `cut-the-rework-second-shift` (replaying approvals to tell approvers apart). An AI coding agent wrote most of the code. `untrained/` is the bare model picking each field from plain statements. We reported that the lower process number goes first in every known dependency memo and never used it. More: [README.md](README.md).
