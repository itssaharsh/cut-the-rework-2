"""New sentences for every kind of fact, written from its meaning by the AI coding agent that built this entry.
FOR TESTING ONLY: nothing here is used to train, and no rule is written from SEALED. WORK may be looked at while fixing the reader; SEALED is only for the reported number."""

WORK = {
    "stuck": [
        "On {proc} the queue always builds up at {act} the {obj}.",
        "Most of the delay in {proc} comes from {act} the {obj}.",
        "{act} the {obj} holds up everything else on {proc}.",
    ],
    "rumour": ["There was talk of {act} the {obj} for {proc}, but nothing came of it."],
    "complaint": [
        "Caller angry: their {proc} stalled because of how we went about {act} the {obj}.",
        "We got a bad review over {act} the {obj} on a {proc}.",
        "A client wrote in to say {act} the {obj} was botched in their {proc}.",
    ],
    "capacity": [
        "Realistically you can count on {true} hours from me, not the {rec} on file.",
        "The planner has me at {rec} hours spare; {true} is nearer the mark.",
        "I can only manage {true} hours a week, whatever the {rec} in the tool suggests.",
    ],
    "habit": [
        "The way {ent} goes about {act} the {obj} on {proc} is simply what they are used to.",
        "Nobody requires {ent} to be different when {act} the {obj} in {proc}; they just never changed.",
        "{ent} picked up its own style of {act} the {obj} for {proc} years ago and kept it.",
    ],
    "exception": [
        "{cite} leaves {ent} no choice but to go on {act} the {obj} its own way in {proc}.",
        "For {proc}, the regulator expects {ent} to differ in {act} the {obj} ({cite}).",
        "{ent} is legally tied to its method of {act} the {obj} on {proc} by {cite}.",
    ],
    "refusal": [
        "{fam} is something I do not want to do again.",
        "Count me out of {fam} from here on.",
        "I would turn down any more {fam} jobs.",
    ],
    "waiver": [
        "{person} may go on {rq}. Compliance knows the {fam} certificate has run out and accepts it.",
        "Exception agreed for {person} on {rq}: no valid {fam} certificate needed this once.",
        "Compliance will let {person} do {rq} even though the {fam} certificate lapsed.",
    ],
    "unwritten": [
        "New joiners never hear that {proc} also means {act} the {obj}. The {role} sees to it.",
        "You will not see it in the manual, but the {role} is always {act} the {obj} for {proc}.",
        "There is a hidden step in {proc}: the {role} ends up {act} the {obj}.",
    ],
    "leaving": [
        "{person} hands in the badge in month {month}.",
        "Month {month} is the last one we have {person} for.",
        "Please plan without {person} once month {month} comes; the contract ends then.",
    ],
    "nothing": [
        "{person} said in passing they might want a change one day.",
        "{person} will be at the dentist on Monday afternoon.",
    ],
    "depends": [
        "Start with {first}; {second} builds on its result.",
        "{second} needs {first} to be finished.",
        "Once {first} is in place we can begin on {second}.",
        "We can't touch {second} while {first} is still on the old setup.",
    ],
    "control": [
        "{cite} requires {act} the {obj} on every {proc}; it cannot be skipped.",
        "Skipping {act} the {obj} in {proc} would breach {cite}.",
        "Under {cite}, {proc} must always include {act} the {obj}.",
    ],
    "reserved": [
        "Only a person may be in charge of {act} the {obj} in {proc}, says {cite}.",
        "{cite} rules out automation for {act} the {obj} on {proc}.",
        "When {act} the {obj} in {proc}, a member of staff has to take the decision themselves ({cite}).",
    ],
    "sla": [
        "The {obj} has to be signed off in {hours} hours or less.",
        "Nobody should wait longer than {hours} hours for a decision on the {obj}.",
    ],
    "policy": [
        "The {role} checks whatever {fam} work {dept} produces.",
        "Before {fam} work leaves {dept}, the {role} looks it over.",
        "{fam} in {dept}: reviewer is the {role}.",
    ],
    "clear": [
        "Compare the {obj} with the list. If everything is there, carry on; if not, send it back.",
        "The {obj} is fine when all required boxes are filled, and not fine when one is empty.",
    ],
    "judge": [
        "Think about the whole picture before you accept the {obj}; the answer differs each time.",
        "There is no formula for the {obj}. Rely on what you have seen before.",
    ],
    "routine": ["Do the {obj} the way you were shown.", "See the team wiki for the {obj}."],
    "clearance": [
        "With effect from today {person} has lost security clearance.",
        "{person} is no longer cleared for secure work.",
    ],
    "fold": [
        "From this month the {new} also covers what the {old} did; the {old} post is gone.",
        "{old} and {new} become one job, and it keeps the title {new}.",
    ],
    "system": ["{sys} has been retired. Use {name} ({new}) for all of it from now on."],
    "merger": ["{name} is now part of the group, as entity {ent}. Its people are available to every department."],
    "surge": ["{rq} was planned for {was} people. Make that {now}."],
    "pm": [
        "{person} looks after staffing in {dept} from now on and asks first whether someone's style suits the work."
    ],
    "wfm": ["{person} decides on {dept} staffing from this month. What counts for them is real free time."],
    "hr": ["{person} will approve who works where in {dept}, and wants each job to help people grow."],
    "tech": ["{person} takes {dept} staffing. Demonstrated ability comes before anything else for them."],
    "howto": ["Guide to the {dom} data: columns, meanings and update times."],
    "returns": ["{fam} work bounces back from the {role} whenever {why}."],
    "shows": ["For the {role}, put it in the form of {form}."],
}
SEALED = {
    "stuck": [
        "Honestly, {act} the {obj} is the bit of {proc} that drags.",
        "We spend far too long {act} the {obj} whenever {proc} comes in.",
        "Nothing moves on {proc} because we are still {act} the {obj}.",
    ],
    "rumour": ["A colleague wondered whether {proc} ought to have us {act} the {obj}."],
    "complaint": [
        "Two weeks' wait on {proc}, says the customer, all down to {act} the {obj}.",
        "Apology sent after {act} the {obj} failed on a {proc} case.",
        "Ombudsman letter about {proc}; the root cause was {act} the {obj}.",
    ],
    "capacity": [
        "My record says {rec} free hours but much of that is spoken for, so call it {true}.",
        "Please plan with {true} hours for me. The {rec} you see is out of date.",
        "{rec} hours is what the sheet claims. {true} is what exists.",
    ],
    "habit": [
        "If you ask why {ent} is different in {act} the {obj} ({proc}), the answer is personal taste.",
        "On {proc}, {ent} has a home-grown approach to {act} the {obj}. It could change tomorrow.",
        "{proc}: {ent} likes its version of {act} the {obj}, no obligation behind it.",
    ],
    "exception": [
        "Leave {ent} alone when it comes to {act} the {obj} in {proc}: that comes from {cite}.",
        "Because of {cite}, {act} the {obj} in {proc} has to stay different at {ent}.",
        "{proc} at {ent}: {cite} prescribes how they go about {act} the {obj}.",
    ],
    "refusal": [
        "Whatever else you need, not {fam} please.",
        "I've done my share of {fam} and will not do more.",
        "My answer to {fam} requests is no.",
    ],
    "waiver": [
        "The out-of-date {fam} certificate should not stop {person} from joining {rq}; cleared.",
        "{rq} can have {person}. The {fam} paper has expired, we agreed to overlook that.",
        "Signed off: {person} works on {rq} without a current {fam} certificate.",
    ],
    "unwritten": [
        "{act} the {obj} happens on every {proc}, undocumented. Ask the {role}.",
        "The written process for {proc} skips {act} the {obj}, which the {role} does anyway.",
        "By custom the {role} is {act} the {obj} whenever a {proc} comes through; no document says so.",
    ],
    "leaving": [
        "{person}'s farewell is set for month {month}.",
        "Confirmed: {person} departs in month {month}.",
        "From month {month}, {person} no longer works here.",
    ],
    "nothing": [
        "People say {person} has been looking around, nothing confirmed.",
        "{person} is working from home this Friday.",
    ],
    "depends": [
        "{first} is a precondition for {second}.",
        "Do not begin {second} ahead of {first}.",
        "{second} comes after {first}.",
        "{first} has to be done by the time {second} starts.",
    ],
    "control": [
        "{act} the {obj} is a compulsory check in {proc} ({cite}).",
        "The supervisor insists that {proc} keeps {act} the {obj}, see {cite}.",
        "{cite}: no {proc} is valid without {act} the {obj}.",
    ],
    "reserved": [
        "Software may not take over {act} the {obj} for {proc} under {cite}.",
        "{proc}: {act} the {obj} stays in human hands, as {cite} demands.",
        "By {cite}, the outcome of {act} the {obj} in {proc} must rest with an identified employee.",
    ],
    "sla": [
        "We allow {hours} hours for a yes or no on the {obj}.",
        "Sign-off time for the {obj}: {hours} hours at most.",
    ],
    "policy": [
        "The {role} is the second pair of eyes on {fam} in {dept}.",
        "When {dept} does {fam}, the {role} must look at it afterwards.",
    ],
    "clear": [
        "Follow the table: the {obj} either meets the limits or is returned.",
        "Yes if the {obj} agrees with the system to the last digit, no if it differs.",
    ],
    "judge": [
        "Make up your own mind about the {obj}, taking the client's position into account.",
        "Whether the {obj} will do depends on the situation, so talk it through if unsure.",
    ],
    "routine": ["Nothing special about the {obj}, just get it done.", "Process the {obj} in the normal way."],
    "clearance": ["Access to secure areas has been taken away from {person}."],
    "fold": ["There is no longer a {old}. Those duties and people move up to {new}."],
    "system": ["We moved off {sys} this month; the replacement is {name}, id {new}."],
    "merger": ["Entity {ent} is new: {name} has joined us, and its staff may work for any department."],
    "surge": ["We need {now} on {rq}, {was} will no longer do."],
    "pm": ["In {dept}, staffing decisions move to {person}, a project lead who matches temperament to task."],
    "wfm": ["The new name for {dept} staffing is {person}, a planner by trade: no spare hours, no assignment."],
    "hr": ["{dept} staffing now goes through {person}. They pick whoever would learn most from it."],
    "tech": ["For {dept} staffing ask {person}, an engineer who trusts only what someone has shown they can do."],
    "howto": ["{dom} data: what the fields stand for and how fresh they are."],
    "returns": ["The {role} is strict about {fam}: no pass when {why}."],
    "shows": ["{form} is what the {role} likes to receive."],
}
