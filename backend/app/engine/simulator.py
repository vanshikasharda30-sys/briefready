"""Rule-based simulated client. Speaks in character, reveals little by little, never decides."""

import re
from dataclasses import dataclass

from app.engine.schemas import SimulatorReply, SimulatorReport
from app.engine.text import detect


@dataclass
class Item:
    ref: str
    title: str
    category: str  # confirmed | unclear | missing | contradiction
    capability: str | None
    question: str
    quote: str = ""


_TOPIC_WORDS = {
    "budget": r"\bbudget|\bcost|\bspend|\bprice|\bafford|\bmoney",
    "deadline": r"\bdeadline|\bdate\b|\bwhen\b|\blaunch|\blive\b|\btimeline|\bschedule",
    "timeline": r"\bdeadline|\bwhen\b|\blaunch|\btimeline|\bsoon\b|\basap\b|\bhurry|\bdriving",
    "visual_style": r"\bpremium|\bdesign|\bbrand|\bstyle|\bluxur|\breference|\binspir|\bcolou?r|\bfeel\b",
    "ui_style": r"\bmodern|\blook|\blayout|\bexample|\bdesign|\bwebsites? (?:do )?you (?:like|admire)",
    "categories": r"\bproducts?\b|\bcatalog|\bcategor|\bcollection|\bitems?\b|\bsizes?\b",
    "registration": r"\baccounts?\b|\bsign[- ]?(?:up|in)|\bguests?\b|\blog[- ]?in|\bregist",
    "payment_gateway": r"\bpay|\bcards?\b|\bcash\b|\bupi\b|\bgateway",
    "delivery": r"\bdeliver|\bship|\bcourier|\bpostage",
    "refunds": r"\brefund|\breturns?\b|\bexchange",
    "availability": r"\bhours\b|\bslots?\b|\bopen\b|\bavailab",
    "cancellations": r"\bcancel|\breschedul",
    "roles": r"\broles?\b|\bpermission|\bwho (?:will )?use",
    "integrations": r"\bintegrat|\bexisting (?:data|system)|\bimport|\bconnect",
    "notifications": r"\bnotif|\balerts?\b|\bemail",
    "page_content": r"\bpages?\b|\bcontent|\bcopy\b|\btext\b",
}

# First, second and third time a topic comes up. None of these lines makes a decision.
_LINES = {
    "budget": ("I was hoping you could give me an idea. I haven't set a number yet. What do projects like this usually cost?",
        "I'd like to avoid surprises, that's the main thing. I still need to work out what I can put aside.",
        "I can't give you a figure today. I'll have to look at my accounts first."),
    "deadline": ("Soon, really! I don't have an exact date, though. How long does something like this normally take?",
        "There's no fixed event behind it. I'm just worried about losing time. I haven't picked a date.",
        "I need to think about the date properly. I can't commit to one right now."),
    "timeline": ("I'd just like it up as quickly as we can manage. I haven't tied it to a particular day. What would slow it down?",
        "If I'm honest, I'm impatient more than anything. I haven't decided what could wait until later.",
        "I don't have more to add on timing yet."),
    "visual_style": ("I want people to feel it's a quality brand the moment they land on it. I haven't put it into words beyond that. What do you usually ask for?",
        "I know it when I see it! I haven't collected any reference websites yet. Would a few examples help you?",
        "I'd rather react to something you show me. I haven't settled on colours or a style."),
    "ui_style": ("You know, clean and up to date, not like an old website. Is that enough to go on?",
        "I don't have specific websites in mind. Could you show me two or three directions to compare?",
        "I haven't thought about it in more detail than that."),
    "payment_gateway": ("Good question. I haven't decided how people should pay. What do most small shops do?",
        "I'm a bit nervous about fees and setting things up. What are my options?",
        "I'd want to compare the costs before choosing. I can't say yet."),
    "categories": ("It's clothing, but I haven't made a proper list of what goes online first. How detailed does it need to be?",
        "I'd have to count. I also haven't checked which items have decent photos.",
        "Let me not guess. I need to go through the stock before I answer that."),
    "registration": ("Hmm, I hadn't thought about accounts. Is it annoying for customers if they have to sign up?",
        "I can see both sides. I haven't decided. What would you lose without accounts?",
        "I'd need to think about that one."),
    "delivery": ("I haven't worked out delivery yet. Does the website need to know that from the start?",
        "I haven't spoken to any couriers, so I can't tell you areas or prices.",
        "That's still open, sorry. I need to look into it."),
    "refunds": ("I don't have a written policy. Do I need one before we launch?",
        "I'd like to be fair to customers, but I haven't decided on any rules.",
        "I'll have to write something down. I don't have an answer today."),
}
_DEFAULT_MISSING = ("I haven't decided that yet, to be honest. Why does it matter at this stage?",
    "I can see it's important, but I don't have an answer. What do other clients usually choose?",
    "I'll need to come back to you on that one.")
_DEFAULT_UNCLEAR = ("It's what I had in mind, but I haven't pinned down the details. What do you need to know?",
    "I could go either way on the specifics. What would you want to know first?",
    "I don't have anything more definite than that yet.")

GREETING = ("Hi, thanks for making the time. You've seen my message, so you know roughly what I'm after. "
            "I'm not very technical, so please bear with me. Where would you like to start?")


def match_topics(text: str, items: list[Item]) -> list[Item]:
    found = {d.key for d in detect(text)}
    scored = []
    for item in items:
        words = _TOPIC_WORDS.get(item.capability or "")
        hits = len(re.findall(words, text, re.I)) if words else 0
        if item.capability in found:
            hits += 1
        title_words = [w for w in re.findall(r"[a-z]{4,}", item.title.lower())]
        hits += sum(1 for w in title_words if re.search(rf"\b{w}", text, re.I))
        if hits:
            scored.append((hits + (0.5 if item.category != "confirmed" else 0), item))
    scored.sort(key=lambda s: -s[0])
    return [item for _, item in scored]


def reply(question: str, items: list[Item], asked_before: list[str]) -> SimulatorReply:
    topics = match_topics(question, items)
    open_topics = [t for t in topics if t.category != "confirmed"]
    if not topics:
        if re.match(r"\s*(?:hi|hello|hey|good (?:morning|afternoon|evening))\b", question, re.I) and len(question) < 60:
            return SimulatorReply(reply="Hello! Good to meet you. What would you like to know first?", topics=[], undecided=False)
        return SimulatorReply(
            reply="I'm not sure I can answer that. I haven't thought about it, and I may not have understood. Could you ask it in a simpler way?",
            topics=[], undecided=True)
    if not open_topics:
        fact = topics[0]
        said = f" I did say “{fact.quote}”" if fact.quote else ""
        return SimulatorReply(reply=f"Yes, that part I'm sure about.{said} Is there anything about it that worries you?",
            topics=[fact.ref], undecided=False)

    lines = []
    chosen = open_topics[:2]
    for item in chosen:
        level = min(asked_before.count(item.ref), 2)
        options = _LINES.get(item.capability or "") or (_DEFAULT_MISSING if item.category == "missing" else _DEFAULT_UNCLEAR)
        if item.category == "contradiction":
            options = ("Oh, did I say both? I hadn't noticed they clash. What happens if we try to do both?",
                "I'm torn. I haven't decided which one matters more.", "Let me sleep on it. I can't choose right now.")
        lines.append(options[level])
    text = lines[0]
    if len(lines) > 1:
        text += f" As for {chosen[1].title.lower()}: " + lines[1][0].lower() + lines[1][1:] if not lines[1].startswith("I") else f" As for {chosen[1].title.lower()}: {lines[1]}"
    if len(open_topics) > 2:
        text += " And that was a lot at once! Can we take the rest one at a time?"
    return SimulatorReply(reply=text, topics=[t.ref for t in chosen], undecided=True)


def clarification_message(client: str, questions: list[str]) -> str:
    if not questions:
        return f"Hi {client or 'there'},\n\nThank you for your answers. We have everything we need and will send the project specification for your approval.\n\nBest regards"
    numbered = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
    return (f"Hi {client or 'there'},\n\nThank you for telling us about your project. Before we finalise the scope, "
            f"could you help us with {'this question' if len(questions) == 1 else f'these {len(questions)} questions'}?\n\n{numbered}\n\n"
            "Short answers are fine. If something is not decided yet, please say so and we can talk through the options.\n\nBest regards")


def report(client: str, items: list[Item], asked: list[str]) -> SimulatorReport:
    open_items = [i for i in items if i.category != "confirmed"]
    addressed = [i for i in open_items if i.ref in asked]
    missed = [i for i in open_items if i.ref not in asked]
    # Missed topics first: the real client has not heard those questions at all.
    questions = [i.question for i in [*missed, *addressed] if i.question]
    return SimulatorReport(
        addressed=[i.ref for i in addressed], missed=[i.ref for i in missed],
        uncertainties=[f"{i.title}: discussed, but the simulated client had not decided." for i in addressed]
        + [f"{i.title}: never discussed." for i in missed],
        suggested_questions=questions, clarification_message=clarification_message(client, questions))
