"""The open sentence model. It reads each different sentence once and scores a few plain statements about it; a small trained head turns the scores into a decision."""
import math
import time

NAME = "cross-encoder/nli-deberta-v3-xsmall"  # Apache-2.0, 71 million parameters
REVISION = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
# For each open reading: the statements put to the model, and the answer each one speaks for before any training.
ASK = {
    "rule": [("This step must not be removed or skipped.", "control"), ("This step must be done by a human, not by a machine.", "reserved"), ("Software is not allowed to do this.", "reserved"), ("The step is compulsory.", "control")],
    "instruction": [("A fixed rule decides this.", "clear"), ("This needs personal judgement.", "judge"), ("Just do the work as usual.", "routine")],
    "approver": [("They care about whether a working style fits the task.", "pm"), ("They care about who has free time.", "wfm"), ("They care about personal development.", "hr"), ("They care about proof of skill.", "tech")],
    "depends": [("Project Alpha must come before Project Beta.", "p1"), ("Project Beta must come before Project Alpha.", "p2")],
}
ANSWERS = {"rule": ["control", "reserved"], "instruction": ["clear", "judge", "routine"], "approver": ["pm", "wfm", "hr", "tech"], "depends": ["p1", "p2"]}
# Names are swapped for neutral words, so the model never sees a process name, a process number or a person.
PLAIN = {"<obj>": "document", "<act>": "handling", "<proc>": "the claims process", "<cite>": "Rule 5", "<person>": "Sam", "<dept>": "Finance", "<role>": "the manager", "<p1>": "Project Alpha", "<p2>": "Project Beta", "<ent>": "Unit 2", "<sys>": "the system"}


def plain(masked):
    for slot, word in PLAIN.items():
        masked = masked.replace(slot, word)
    return masked[:1].upper() + masked[1:]


def untrained(task):
    """The head before training: each statement speaks for its own answer."""
    rows = [[float(a == speaks_for) for a in ANSWERS[task]] for _, speaks_for in ASK[task]]
    return rows + [[0.0] * len(ANSWERS[task])]


def chances(head, scores):
    s = [sum(x * row[k] for x, row in zip(scores + [1.0], head)) for k in range(len(head[0]))]
    top = max(s)
    e = [math.exp(x - top) for x in s]
    return [x / sum(e) for x in e]


def fit(task, examples, pull=.1, rounds=600, step=.3):
    """Multinomial regression on (scores, answer), one example per sentence pattern, pulled towards the untrained head."""
    start = untrained(task)
    head = [row[:] for row in start]
    for _ in range(rounds):
        grad = [[pull * (w - w0) for w, w0 in zip(row, row0)] for row, row0 in zip(head, start)]
        for scores, answer in examples:
            p = chances(head, scores)
            for i, x in enumerate(scores + [1.0]):
                for k, a in enumerate(ANSWERS[task]):
                    grad[i][k] += x * (p[k] - (a == answer)) / len(examples)
        head = [[w - step * g for w, g in zip(row, g_row)] for row, g_row in zip(head, grad)]
    return head


class Encoder:
    """Loaded once; remembers every sentence it has read."""
    def __init__(self):
        self.net, self.seen, self.tokens, self.seconds = None, {}, 0, 0.0

    def load(self):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.words = AutoTokenizer.from_pretrained(NAME, revision=REVISION)
        self.net = AutoModelForSequenceClassification.from_pretrained(NAME, revision=REVISION).eval().to(self.device)
        label = {v.lower(): k for k, v in self.net.config.id2label.items()}
        self.yes, self.no = label["entailment"], label["contradiction"]

    def read(self, task, masked):
        """Score every sentence not read before, in one batch."""
        new = sorted({t for t in masked if (task, t) not in self.seen}, key=len)
        if not new:
            return
        if self.net is None:
            self.load()
        import torch
        begun = time.time()
        pairs = [(plain(t), statement) for t in new for statement, _ in ASK[task]]
        batch = self.words([a for a, _ in pairs], [b for _, b in pairs], return_tensors="pt", padding=True, truncation=True).to(self.device)
        with torch.no_grad():
            out = self.net(**batch).logits
        gap = ((out[:, self.yes] - out[:, self.no]) / 4).tolist()
        n = len(ASK[task])
        for i, t in enumerate(new):
            self.seen[(task, t)] = gap[i * n:(i + 1) * n]
        self.tokens += int(batch["attention_mask"].sum())
        self.seconds += time.time() - begun


ENCODER = Encoder()


class Choices:
    """Answers the four open readings for one company: the model's view, moved by how this company's approver treated the same sentence before."""
    def __init__(self, heads):
        self.heads, self.past = heads, {}

    def learn(self, task, rows):
        for text, answer in rows:
            counts = self.past.setdefault((task, text), dict.fromkeys(ANSWERS[task], 0))
            counts[answer] += 1

    def __call__(self, task, text):
        ENCODER.read(task, [text])
        p = chances(self.heads[task], ENCODER.seen[(task, text)])
        counts = self.past.get((task, text), {})
        return max(zip(ANSWERS[task], p), key=lambda x: 3 * x[1] + counts.get(x[0], 0))[0]
