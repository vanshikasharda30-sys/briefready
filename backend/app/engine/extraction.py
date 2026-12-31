"""Rule-based requirement extraction: the engine behind demo mode and the live-AI fallback."""

import re

from app.engine.catalog import CAPABILITIES, PROJECT_KINDS, TOPICS
from app.engine.schemas import RequirementDraft
from app.engine.text import Span, clause_around, detect, sentences

# word, title, capability, description, risk, question
VAGUE = [
    (r"\b(?:premium|luxur(?:y|ious)|high[- ]end|classy|elegant)\b", "Premium design", "visual_style",
     "The client wants a “{word}” result but has not said what that means in practice.",
     "“{Word}” is subjective, so design approval may take many rounds.",
     "When you say “{word}”, which two or three websites do you have in mind, and what do you like about them?"),
    (r"\b(?:modern|contemporary|sleek|trendy|cool|beautiful|stylish|attractive|professional[- ]looking|clean)\b", "Modern appearance", "ui_style",
     "“{Word}” describes a feeling, not a specification.",
     "The design may be rejected for reasons nobody wrote down.",
     "What does “{word}” look like to you? Is there a colour, layout or website that captures it?"),
    (r"\b(?:as soon as possible|asap|a\.s\.a\.p|urgent(?:ly)?|quickly|right away|immediately|very soon|soon)\b", "Launch timeline", "timeline",
     "The client wants to launch quickly but gave no date.",
     "Each side may imagine a different date, and quality may be cut to meet it.",
     "You said “{word}”. What date do you have in mind, and what is driving it?"),
    (r"\b(?:user[- ]friendly|easy to use|intuitive|simple)\b", "Ease of use", None,
     "“{Word}” is not measurable as written.",
     "There is no agreed way to decide whether the product meets this.",
     "Who will use it, and what must they be able to do without help?"),
    (r"\b(?:scalable|robust|secure|high[- ]performance|super fast|lightning fast|fast)\b", "Performance and reliability", None,
     "“{Word}” has no target attached.",
     "Infrastructure may be over- or under-built.",
     "How many people will use this at the busiest moment, and what is too slow?"),
    (r"\b(?:etc\.?|and so on|and more|other (?:features|stuff|things)|basic features|standard features|usual features|everything)\b", "Open-ended features", None,
     "The list of features is left open (“{word}”).",
     "Unlisted features become unpaid work later.",
     "Can you list every feature you expect behind “{word}”?"),
    (r"\b(?:like|similar to) (?:amazon|flipkart|uber|airbnb|instagram|netflix|zara|shopify|swiggy|zomato|myntra)\b", "Comparison with another product", None,
     "The client compares the project with a much larger product (“{word}”).",
     "Expectations may match a product built by hundreds of people.",
     "Which specific parts of that product do you need at launch?"),
]

CONTRADICTIONS = [
    ("Accounts versus guest-only use",
     r"\b(?:no|without|don['’]t (?:want|need)) (?:any )?(?:\w+ )?(?:accounts?|log-?in|sign-?ups?|registration)\b|\bguest (?:only|checkout only)\b",
     r"\border history\b|\bloyalty\b|\breward points\b|\bsaved address(?:es)?\b|\b(?:customer|user) profiles?\b|\bmembers?hips?\b",
     "Saved customer features need an account, but accounts are ruled out."),
    ("Online payment versus cash only",
     r"\bcash only\b|\bonly (?:accept )?cash\b|\bno online payments?\b|\bonly cash\b",
     r"\bpayment gateway\b|\b(?:credit|debit) cards?\b|\brazorpay\b|\bstripe\b|\bpaypal\b|\bupi\b|\bpay online\b",
     "The message rules out online payment and also asks for it."),
    ("Low budget versus premium result",
     r"\b(?:cheap(?:est)?|low[- ]cost|low budget|tight budget|small budget|minimal budget|as little as possible)\b",
     r"\b(?:premium|luxur(?:y|ious)|high[- ]end|world[- ]class|best in class)\b",
     "A premium result and a very low budget are hard to deliver together."),
    ("Fast launch versus extensive scope",
     r"\b(?:as soon as possible|asap|urgent(?:ly)?|(?:in|within) (?:a|one|1|two|2|three|3|few) (?:days?|weeks?)|this week|next week)\b",
     r"\b(?:complete|full[- ]featured|everything|all (?:the )?features|like (?:amazon|flipkart|uber|airbnb)|comprehensive)\b",
     "A very short timeline conflicts with a very large scope."),
    ("Simple versus feature-rich",
     r"\b(?:keep it simple|very simple|just a simple|basic (?:website|site|app)|one[- ]page|single page)\b",
     r"\b(?:lots of features|many features|all (?:the )?features|advanced|dashboard|admin panel|blog|payment gateway)\b",
     "The project is described as simple and as feature-rich."),
]

MONEY = re.compile(r"(?:₹|rs\.?|inr|\$|usd|€|£)\s?\d[\d,.]*\s?(?:k|lakhs?|lacs?|crores?|thousand|million)?\b|\b\d[\d,.]*\s?(?:k|lakhs?|lacs?|crores?|thousand|million)?\s?(?:rupees|inr|dollars|usd|euros?|pounds)\b", re.I)
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE = re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?(?: of)? {_MONTH}\b(?:,? \d{{4}})?|\b{_MONTH} \d{{1,2}}(?:st|nd|rd|th)?\b(?:,? \d{{4}})?|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}/\d{{1,2}}/\d{{2,4}}\b", re.I)
DURATION = re.compile(r"\b(?:in|within) (?:the next )?(a|one|two|three|four|five|six|eight|\d{1,2}) (day|week|month)s?\b", re.I)

# A date is only a project deadline when its sentence is about finishing the work,
# so "returns within 7 days" is not read as a launch date.
_FINISH = re.compile(r"\b(?:launch\w*|live|ready|deadline|finish\w*|complet\w*|done|online by|go online|need (?:it|this|the|everything)|want (?:it|this)|due|built|build)\b", re.I)
_NOT_FINISH = re.compile(r"\b(?:returns?|refunds?|exchanges?|cancel\w*|shipping|delivery|dispatch\w*|warranty)\b", re.I)


def deadline_match(text: str) -> re.Match | None:
    for sentence in sentences(text):
        if _FINISH.search(sentence.text) and not _NOT_FINISH.search(sentence.text):
            for pattern in (DATE, DURATION):
                if m := pattern.search(text, sentence.start, sentence.end):
                    return m
    return None


def project_type(text: str) -> str:
    found = {d.key for d in detect(text) if d.stance != "negated"}
    return next((kind for key, kind in PROJECT_KINDS.items() if key in found), "general")


def _audience(text: str) -> str:
    m = re.search(r"\bfor (?:my|our|a|an|the) ((?:[\w-]+ ){0,3}?(?:brand|business|company|store|shop|clinic|salon|restaurant|school|startup|agency|studio|gym|cafe|hotel|practice))\b", text, re.I)
    if not m:
        return ""
    noun = m.group(1).lower()
    return f" for {'an' if noun[0] in 'aeiou' else 'a'} {noun}"


def extract(text: str, include_missing: bool = True) -> list[RequirementDraft]:
    found = detect(text)
    out: list[RequirementDraft] = []

    for d in found:
        cap = CAPABILITIES[d.key]
        if d.key == "budget":
            continue  # handled with amounts below
        quote = d.sentence.text if len(d.sentence.text) <= 240 else clause_around(text, d.sentence, d.start, d.end).text
        is_kind = d.key in PROJECT_KINDS
        if d.stance == "negated":
            out.append(RequirementDraft(title=f"Not included: {cap.label}", category="confirmed", confidence="high",
                description=f"The client said this is not wanted: “{quote}”", quotes=[quote], capability=d.key, excluded=True,
                risk="If this is added later it is a change of scope.", question=f"Just to confirm: you do not need “{cap.label}”, now or later?"))
        elif d.stance == "hedged":
            out.append(RequirementDraft(title=cap.label, category="unclear", confidence="medium",
                description="The client mentioned this but has not committed to it.", quotes=[quote], capability=d.key,
                risk="Treating a possibility as a decision leads to unplanned work.", question=cap.question))
        else:
            title = cap.label + (_audience(d.sentence.text) if is_kind else "")
            out.append(RequirementDraft(title=title, category="confirmed", confidence="high",
                description=f"Stated by the client: “{quote}”", quotes=[quote], capability=d.key,
                risk="The type of project is clear, but its features are not defined yet." if is_kind else "The details still need to be agreed.",
                question=cap.question))

    out += _money_and_dates(text)
    has_date = any(r.capability == "deadline" for r in out)

    seen_titles = set()
    for pattern, title, capability, desc, risk, question in VAGUE:
        if capability == "timeline" and has_date:
            continue
        m = re.search(pattern, text, re.I)
        if not m or title in seen_titles:
            continue
        seen_titles.add(title)
        word = m.group(0).lower()
        sentence = _sentence_at(text, m.start())
        quote = clause_around(text, sentence, m.start(), m.end()).text
        fill = {"word": word, "Word": word[:1].upper() + word[1:]}
        out.append(RequirementDraft(title=title, category="unclear", confidence="high" if capability else "medium",
            description=desc.format(**fill), quotes=[quote], capability=capability,
            risk=risk.format(**fill), question=question.format(**fill)))

    for title, left, right, why in CONTRADICTIONS:
        a, b = re.search(left, text, re.I), re.search(right, text, re.I)
        if a and b and (a.end() <= b.start() or b.end() <= a.start()):
            quotes = [clause_around(text, _sentence_at(text, m.start()), m.start(), m.end()).text for m in (a, b)]
            out.append(RequirementDraft(title=title, category="contradiction", confidence="medium", description=why,
                quotes=list(dict.fromkeys(quotes)), risk="Building either version may disappoint the client.",
                question=f"You mentioned “{a.group(0)}” and also “{b.group(0)}”. Which one matters more?"))

    if include_missing:
        covered = {r.capability for r in out if r.capability}
        for topic in TOPICS[project_type(text)]:
            if not covered & set(topic.covered_by):
                out.append(RequirementDraft(title=topic.title, category="missing", confidence="high",
                    description=topic.description, quotes=[], capability=topic.capability, risk=topic.risk, question=topic.question))
    return out


def _sentence_at(text: str, pos: int) -> Span:
    return next(s for s in sentences(text) if s.start <= pos < s.end)


def _money_and_dates(text: str) -> list[RequirementDraft]:
    out = []
    money = MONEY.search(text)
    if money:
        s = _sentence_at(text, money.start())
        if re.search(r"\b(?:budget|spend|afford|cost|pay you|invest|price)\b", s.text, re.I):
            amount = money.group(0).strip()
            hedged = re.search(r"\b(?:around|about|roughly|approximately|maybe|up to|between)\b", s.text, re.I)
            out.append(RequirementDraft(title=f"Budget: {amount}", category="unclear" if hedged else "confirmed",
                confidence="medium" if hedged else "high", description=f"The client gave a figure: “{s.text}”", quotes=[s.text],
                capability="budget", risk="It is not stated whether this includes hosting, content and taxes.",
                question="Does this budget include hosting, content, photography and taxes?"))
    elif m := re.search(r"\bbudget\b", text, re.I):
        s = _sentence_at(text, m.start())
        out.append(RequirementDraft(title="Budget", category="unclear", confidence="medium",
            description="A budget is mentioned without a figure.", quotes=[s.text], capability="budget",
            risk="Scope cannot be matched to money.", question="What budget range have you set aside for this project?"))
    date = deadline_match(text)
    if date:
        s = _sentence_at(text, date.start())
        hedged = re.search(r"\b(?:around|about|roughly|maybe|hopefully|ideally)\b", s.text, re.I)
        out.append(RequirementDraft(title=f"Deadline: {date.group(0)}", category="unclear" if hedged else "confirmed",
            confidence="medium" if hedged else "high", description=f"The client gave a date: “{s.text}”", quotes=[s.text],
            capability="deadline", risk="Late feedback or content moves this date.",
            question="Is this date fixed, and what happens if it slips?"))
    return out
