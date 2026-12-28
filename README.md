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

How it works, what we learned and how to repeat every number: [WRITEUP.md](WRITEUP.md)
