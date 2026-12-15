"""Deterministic checks that a draft says only what the record says.

Every statement is compared with the one sentence it restates. These checks
catch unsupported words and lost uncertainty. They do not prove that a summary
is medically correct, so a doctor always reviews it.
"""

import re
from dataclasses import dataclass

# Words a statement may add without changing what is claimed.
NEUTRAL_WORDS = set(
    """
    a an the and or but of in on at to for with by from as is are was were be been
    has have had this that these those it its their his her he she they who which
    there also then than per during after before while until if when both into
    about over under up out any some patient patients report reports reported
    reporting describe describes described state states stated note notes noted
    document documents documented record records recorded present presents
    presented presenting experience experiences experiencing include includes
    including visit visits mention mentions mentioned did do does having symptom
    symptoms doctor observe observed observes find finds found measured
    """.split()
)
# What an abbreviation in a record may be written out as.
ABBREVIATIONS = {
    "bp": "blood pressure",
    "c/o": "complains complained of",
    "hr": "heart rate",
    "o/e": "on examination",
    "pt": "patient",
    "temp": "temperature",
    "wt": "weight",
}
NEGATION = re.compile(
    r"\b(no|not|non|none|never|without|denies|denied|deny|negative|absent|nil|"
    r"cannot|unable|neither|nor)\b|n['’]t\b",
    re.IGNORECASE,
)
UNCERTAINTY = re.compile(
    r"\b(possibl[ey]|probabl[ey]|suspect(?:ed|s)?|likely|unlikely|may|might|could|"
    r"maybe|perhaps|presum(?:ed|ably)|provisional|differential|unclear|uncertain|"
    r"unconfirmed|query|excluded?|consider|appears?|seems?|suggests?|suggestive|"
    r"consistent with|rule out|awaiting|pending|if)\b|\?",
    re.IGNORECASE,
)
WORD = re.compile(r"\d+(?:[.,:/-]\d+)*|[^\W\d_]+")
CLAUSE = re.compile(r"[,;:]\s+|\s+(?:but|although|however)\s+", re.IGNORECASE)
NUMBER_WORDS = dict(
    zip(
        "one two three four five six seven eight nine ten".split(),
        map(str, range(1, 11)),
        strict=True,
    )
)


@dataclass(frozen=True)
class Problem:
    """Something wrong with what a draft says about one sentence."""

    source: str
    detail: str


def find_problems(draft, sentences):
    """Compare a draft, as {sentence ID: {section, text}}, with the record."""
    return [
        Problem(sentence_id, detail)
        for sentence_id, sentence in sentences.items()
        for detail in (
            check_statement(draft[sentence_id]["text"], sentence)
            if sentence_id in draft
            else ["It was not answered."]
        )
    ]


def check_statement(text, quote):
    problems = []
    known = {_stem(word) for word in WORD.findall(_with_abbreviations(quote))}
    # Negation and doubt are compared below, because "denies" may mean "no".
    words = _content_words(UNCERTAINTY.sub(" ", NEGATION.sub(" ", text)))
    added = dict.fromkeys(word for word in words if _stem(word) not in known)
    if added:
        problems.append(f"It adds these words: {', '.join(added)}.")
    elif not _same_order(text, quote):
        # Otherwise "left" and "right", or two numbers, could change places.
        problems.append("It changes the order of the words.")
    if len(text) > 2 * len(quote) + 40:
        problems.append("It is much longer than the sentence.")
    left_out = words_left_out(text, quote)
    numbers = [word for word in left_out if word[0].isdigit()]
    if numbers:
        problems.append(f"It leaves out {', '.join(numbers)}.")
    elif len(left_out) > len(set(_content_words(quote))) / 2:
        problems.append("It leaves out most of the sentence.")
    for name, pattern in (("negation", NEGATION), ("uncertainty", UNCERTAINTY)):
        expected = _expected_markers(text, quote, pattern)
        found = len(pattern.findall(text))
        if found < expected:
            problems.append(f"It loses {name}. Keep {_quoted(pattern, quote)}.")
        elif found and not pattern.search(quote):
            problems.append(f"It adds {name}. Remove {_quoted(pattern, text)}.")
    return problems


def _same_order(text, quote):
    """Are the words of the text in the quote, one after the other?"""
    remaining = iter([_stem(word) for word in WORD.findall(quote.casefold())])
    written_out = {
        _stem(word)
        for meaning in ABBREVIATIONS.values()
        for word in WORD.findall(meaning)
    }
    return all(
        _stem(word) in remaining
        for word in _content_words(UNCERTAINTY.sub(" ", NEGATION.sub(" ", text)))
        if _stem(word) not in written_out
    )


def words_left_out(text, quote):
    kept = {_stem(word) for word in WORD.findall(_with_abbreviations(text))}
    words = dict.fromkeys(_content_words(quote))
    return [word for word in words if _stem(word) not in kept]


def omissions(draft, sentences):
    """Tell the doctor which words the draft does not repeat."""
    words = dict.fromkeys(
        word
        for sentence_id, sentence in sentences.items()
        for word in words_left_out(draft[sentence_id]["text"], sentence)
    )
    return [f"Words left out of the summary: {', '.join(words)}."] if words else []


def _quoted(pattern, text):
    return ", ".join(f'"{match.group()}"' for match in pattern.finditer(text))


def _content_words(text):
    return [
        word
        for word in WORD.findall(text.casefold())
        if word not in NEUTRAL_WORDS and word not in ("s", "t")
    ]


def _with_abbreviations(quote):
    quote = quote.casefold()
    meanings = [
        meaning
        for short, meaning in ABBREVIATIONS.items()
        if re.search(rf"(?<!\w){re.escape(short)}(?!\w)", quote)
    ]
    return " ".join([quote, *meanings])


def _stem(word):
    """Join forms of one word, such as walks and walking. Numbers stay exact."""
    word = NUMBER_WORDS.get(word, word)
    if word[0].isdigit():
        return word
    for ending in ("ing", "ed", "es", "s", "ly"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            word = word[: -len(ending)]
            break
    return word.rstrip("e")


def _expected_markers(text, quote, pattern):
    """How many of the sentence's markers apply to what the statement mentions.

    A marker applies to its clause. After the first one, it also applies to the
    clauses that follow, as in "no fever, chills or rash".
    """
    words = {_stem(word) for word in _content_words(pattern.sub(" ", text))}
    expected, is_open = 0, False
    for clause in CLAUSE.split(quote):
        marked = bool(pattern.search(clause))
        is_open = is_open or marked
        clause_words = {
            _stem(word) for word in _content_words(pattern.sub(" ", clause))
        }
        if words & clause_words:
            if marked:
                expected += 1
            elif is_open:
                expected = max(expected, 1)
    # "No fever or cough" may stand for "no fever, no cough".
    if expected > 1 and re.search(r"\b(or|nor)\b", text, re.IGNORECASE):
        return 1
    return expected
