"""The open sentence model, used as published. It reads each different sentence once and says how far it agrees with a few plain statements about it."""

import math
import time
import warnings

NAME = "cross-encoder/nli-deberta-v3-xsmall"  # Apache-2.0, 71 million parameters
REVISION = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
NO, YES = 0, 1  # contradiction and entailment, the first two of the model's three outputs
# For each open reading: the statements put to the model, and the answer each one speaks for. The wording was chosen on the training companies (choose_statements.py).
ASK = {
    "rule": [
        ("This step must not be removed or skipped.", "control"),
        ("The step is compulsory.", "control"),
        ("Software is not allowed to do this.", "reserved"),
        ("A person has to make this decision.", "reserved"),
    ],
    "instruction": [
        ("A fixed rule decides this.", "clear"),
        ("There is no fixed rule for this.", "judge"),
        ("The usual way of working applies.", "routine"),
    ],
    "approver": [
        ("They care about whether a working style fits the task.", "pm"),
        ("They care about who really has the hours available.", "wfm"),
        ("They care about personal development.", "hr"),
        ("They care about proof of skill.", "tech"),
    ],
    "depends": [
        ("Project Alpha must come before Project Beta.", "p1"),
        ("Project Beta must come before Project Alpha.", "p2"),
    ],
}
ANSWERS = {
    "rule": ["control", "reserved"],
    "instruction": ["clear", "judge", "routine"],
    "approver": ["pm", "wfm", "hr", "tech"],
    "depends": ["p1", "p2"],
}
# Names are swapped for neutral words, so the model never sees a process name, a process number or a person.
PLAIN = {
    "<obj>": "document",
    "<act>": "handling",
    "<proc>": "the claims process",
    "<cite>": "Rule 5",
    "<person>": "Sam",
    "<dept>": "Finance",
    "<role>": "the manager",
    "<p1>": "Project Alpha",
    "<p2>": "Project Beta",
    "<ent>": "Unit 2",
    "<sys>": "the system",
}


def plain(masked):
    for slot, word in PLAIN.items():
        masked = masked.replace(slot, word)
    return masked[:1].upper() + masked[1:]


def chances(task, scores):
    """How likely each answer is: the mean score of the statements that speak for it, as a probability."""
    s = []
    for answer in ANSWERS[task]:
        mine = [x for x, (_, speaks_for) in zip(scores, ASK[task]) if speaks_for == answer]
        s.append(2 * math.fsum(mine) / len(mine))
    e = [math.exp(x - max(s)) for x in s]
    return [x / math.fsum(e) for x in e]


class Encoder:
    """Loaded once; remembers every sentence it has read."""

    def __init__(self):
        self.net, self.missing, self.seen, self.tokens, self.seconds = None, None, {}, 0, 0.0

    def load(self):
        """The publisher's own ONNX file of the model. Always on the processor: starting a graphics card takes longer than all the reading."""
        from huggingface_hub import hf_hub_download
        from onnxruntime import InferenceSession
        from tokenizers import Tokenizer

        words = Tokenizer.from_file(hf_hub_download(NAME, "tokenizer.json", revision=REVISION))
        words.enable_padding()
        words.enable_truncation(512)
        self.net = InferenceSession(
            hf_hub_download(NAME, "onnx/model.onnx", revision=REVISION), providers=["CPUExecutionProvider"]
        )
        self.words = words

    def read(self, task, masked):
        """Score every sentence not read before, in one batch."""
        new = sorted({t for t in masked if (task, t) not in self.seen}, key=len)
        if not new:
            return
        n = len(ASK[task])
        if self.net is None and self.missing is None:
            try:
                self.load()
            except Exception as e:  # the run goes on: every answer is then equally likely, and past approvals decide
                self.missing = e
                warnings.warn(f"THE MODEL COULD NOT BE LOADED, so this run goes on without it: {e!r}", stacklevel=2)
        if self.missing:
            gap = [0.0] * n * len(new)
        else:
            gap = self.score([(plain(t), statement) for t in new for statement, _ in ASK[task]])
        for i, t in enumerate(new):
            self.seen[(task, t)] = gap[i * n : (i + 1) * n]

    def score(self, pairs):
        """How far each text supports the statement next to it: above zero for yes, below for no."""
        begun = time.time()
        batch = self.words.encode_batch(pairs)
        mask = [x.attention_mask for x in batch]
        out = self.net.run(None, {"input_ids": [x.ids for x in batch], "attention_mask": mask})[0]
        self.tokens += sum(map(sum, mask))
        self.seconds += time.time() - begun
        return ((out[:, YES] - out[:, NO]) / 4).tolist()


ENCODER = Encoder()


class Choices:
    """Answers the four open readings for one company: as this company's approver treated the same sentence before, or else as the model reads it."""

    def __init__(self):
        self.past = {}

    def learn(self, task, rows):
        for text, answer in rows:
            counts = self.past.setdefault((task, text), dict.fromkeys(ANSWERS[task], 0))
            counts[answer] += 1

    def __call__(self, task, text):
        counts = self.past.get((task, text), {})
        if (task, text) not in ENCODER.seen:
            first, second = sorted(counts.values(), reverse=True)[:2] or (0, 0)
            if first > second:  # the model's view weighs less than one approval, so it could not change this answer
                return max(counts, key=counts.get)
            ENCODER.read(task, [text])
        p = chances(task, ENCODER.seen[(task, text)])
        return max(zip(ANSWERS[task], p), key=lambda x: x[1] + counts.get(x[0], 0))[0]
