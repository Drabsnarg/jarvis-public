"""v1.1.20 (D100, revised D100r1): the private-detail tiers for every query sent to a search provider.

classify() is pure. research_desk.guard() is the single choke point that calls it, for every caller,
with the query's authorship decided by the calling code path (never by model text or a request field).

CJ-AUTHORED ("cj": text CJ typed himself: the Research Desk fields, a /research or /websearch CJ typed in chat)
        sent as typed. Only accidental secrets are BLOCKED: credentials and tokens (secretscan), card
        numbers (Luhn), account/routing numbers and IBANs, and a US SSN (builder's reading 3).
AI-AUTHORED ("ai": the chat model, agents, watchlists, the pilot)
BLOCK   clear identifiers: credentials and tokens, email addresses, phone numbers, card numbers, SSNs,
        account/routing numbers, IBANs, PO boxes, ZIP+4, and a street address tied to CJ's own home
        ("my home at ...", "I live at ..."). Never sent; no approval can pass it.
CONFIRM personal detail: a bare street address (a house number at the start of the address phrase and
        a street form); a person-name-like pattern (a common given name followed by a capitalized
        word, or any saved contact name) together with private context (health, money, legal,
        family); first-person words with private context (builder's reading 1). Sent only after CJ
        approves the exact query; unattended callers (agents, watchlists, pilot) refuse and log.
ALLOW   everything else, untouched.

Text copied from mail or other private sources is handled by the taint rule, not here: once mail text
is in a conversation, every AI-authored search is refused there (research_desk.guard).
This is a heuristic. A name whose first word is not a common given name, an address written without a
number or in lower case without "my home", or a detail the model paraphrases, can still read as ALLOW.

v1.1.29 r3 (D143): private_run() is the stricter rule for every query and fetch URL (url_words) of a PRIVATE research
run; the tiers above are unchanged for every other caller.
"""
import re
import unicodedata
from urllib.parse import unquote_plus, urlsplit

from . import secretscan

BLOCK, CONFIRM, ALLOW = "block", "confirm", "allow"

# Every origin that may send a query (D100r1). Only cj_typed is CJ-authored; unattended origins treat
# CONFIRM as a refusal; ai_chat reads the conversation's mail mark.
ORIGINS = frozenset({"cj_typed", "ai_chat", "agent", "watchlist", "pilot"})
CJ_AUTHORED = frozenset({"cj_typed"})
UNATTENDED = frozenset({"agent", "watchlist", "pilot"})
CHAT_ORIGINS = frozenset({"ai_chat"})

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_US = re.compile(r"(?<![\d.-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-]?)\d{3}[\s.-]\d{4}(?![\d.-])")
PHONE_BARE = re.compile(r"(?<![\d.-])[2-9]\d{9}(?![\d.-])")
PHONE_INTL = re.compile(r"(?<!\w)\+\d{1,3}[\s.-]?\(?\d{1,4}\)?(?:[\s.-]?\d{2,4}){2,4}(?!\d)")
CARD = re.compile(r"(?<![\d-])[2-6](?:[ -]?\d){12,18}(?![\d-])")
SSN = re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])")
ACCOUNT = re.compile(r"\b(?:account|acct|routing|aba|sort code)\b\D{0,12}\d{6,}", re.I)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
PO_BOX = re.compile(r"\bp\.?\s?o\.?\s+box\s+\d+", re.I)
ZIP4 = re.compile(r"(?<![\d-])\d{5}-\d{4}(?![\d-])")

# A house number: not a quantity ("2 TB", "3 day", "8 hour", "2 bedroom", "4 wheel", "10 things").
_UNITS = (r"tb|gb|mb|kb|hours?|hrs?|days?|nights?|weeks?|months?|years?|yrs?|minutes?|mins?|seconds?|bedrooms?|"
          r"beds?|bath\w*|wheels?|doors?|cars?|lanes?|miles?|mi|km|steps?|persons?|people|players?|inch\w*|in|ft|"
          r"feet|foot|stor(?:y|ies)|seats?|speeds?|ports?|bays?|pieces?|pack|ways|things|tips|best|top|times?|x")
# Units count only in lower case ("2 bay garage", not "22 Bay Street" or "350 Second Avenue"); only the
# title-case quantity words of list headlines count in any case ("5 Best Road Bikes", "10 Things").
_TITLE_UNITS = r"best|top|ways|things|tips"
_NUM = r"(?<![\w.,-])\d{1,6}[A-Za-z]?(?!\s+(?:%s)\b)(?!\s+(?i:%s)\b)" % (_UNITS, _TITLE_UNITS)
_SUFFIX_TITLE = (r"Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Terrace|Ter|Place|Pl|"
                 r"Parkway|Pkwy|Circle|Cir|Highway|Hwy")
# A written street address: number, one to three capitalised or ordinal words, a capitalised suffix
# ("123 Main Street", "350 5th Avenue", "45 St James Street"), or "<number> Broadway".
STREET = re.compile(r"(?P<n1>%s)\s+(?:(?:[A-Z][\w'.-]*|\d+(?:st|nd|rd|th))\s+){1,3}(?:%s)\b|(?P<n2>%s)\s+Broadway\b"
                    % (_NUM, _SUFFIX_TITLE, _NUM))
# A year-like number (1900-2099) is a house number only when the street ends the phrase (reading 5):
# "2026 Elm Street, Albany" is an address; "2026 Honda Civic Road Test" is a car review.
_YEAR = re.compile(r"(?:19|20)\d\d")
_PHRASE_END = re.compile(r"\s*$|\s*[,;.:)]|\s+[a-z]")
# Any-case form, used only next to a home marker ("my home at 123 main st").
STREET_ANY = re.compile(r"%s\s+(?:[\w'.-]+\s+){1,3}(?:%s|broadway)\b" % (_NUM, _SUFFIX_TITLE.lower()), re.I)
HOME = re.compile(r"\b(?:(?:my|our)\s+(?:home|house|apartment|apt|condo|flat|place|address)|i\s+live|we\s+live|"
                  r"lives?\s+at|address\s+is)\b", re.I)

# First person. "I" counts only before a verb (so "type I diabetes" does not), and "us" only in lower
# case (so "US mortgage rates" does not). "me" is left out ("doctors near me" is ordinary).
FIRST_PERSON = re.compile(r"\b(?:[Mm][Yy]|[Oo]ur|[Mm]ine|[Mm]yself|[Ww]e|[Ww]e're|[Ww]e've|I'm|I've|us)\b|"
                          r"\b[Ii]\s+(?:have|had|am|was|owe|owed|need|got|get|take|took|can|could|should|do|did|"
                          r"feel|think|want|lost|make|earn|pay|paid|live|still|might|will)\b")
SENSITIVE = re.compile(
    r"\b(?:diagnos\w*|symptom\w*|medication\w*|prescription\w*|doctor|therapist|therapy|cancer|diabetes|"
    r"pregnan\w*|depress\w*|anxiety|hiv|std|surgery|illness|disease|biopsy|addiction|rehab|psychiatr\w*|"
    r"salary|debt\w*|loans?|mortgage|bankrupt\w*|credit score|income|savings|paycheck|inheritance|overdraft|"
    r"owe|owed|wife|wife's|husband|husband's|son|daughter|mom|mother|dad|father|kids?|child|children|"
    r"divorce|custody|sister|brother|parents?|grandma|grandpa|girlfriend|boyfriend|baby|"
    r"lawyer|attorney|arrest\w*|lawsuit|probation|settlement)\b", re.I)


def _luhn(digits):
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total, alt = total + d, not alt
    return total % 10 == 0


def _card(text):
    for m in CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and _luhn(digits):
            return True
    return False


# The number must start the address phrase: the query's start, after punctuation, after a lower-case
# word, or after a preposition. A number after a capitalized word is a model number ("PlayStation 5 Pro
# Drive", "Tesla Model 3 Highway").
_PREPOSITIONS = frozenset({"near", "at", "on", "to", "from", "by", "of", "in", "around", "behind", "opposite", "is"})


def _phrase_start(prefix):
    p = prefix.rstrip()
    if not p or p[-1] in ",;:(":
        return True
    last = p.split()[-1]
    return last[0].islower() or last.casefold() in _PREPOSITIONS


def _street(text):
    """A bare written street address (house number at the start of the address phrase, street form)."""
    for m in STREET.finditer(text):
        group = "n1" if m.group("n1") else "n2"
        if not _phrase_start(text[:m.start(group)]):
            continue
        if _YEAR.fullmatch(m.group(group)) and not _PHRASE_END.match(text, m.end()):
            continue  # reading 5: "2026 Honda Civic Road Test"
        return True
    return False


# "Reading as a personal name" (reading 4): a common given name followed by a capitalized word. Given
# names that are also ordinary words (Will, May, Bill, Mark, Grace, Rose, ...) are left out; a saved
# contact still matches under any name. Given names that are also common US place names (Austin,
# Charlotte, Jordan, Logan, Madison, Virginia, ...) are left out too, and a second word that makes the
# pair a place or an organisation ("Virginia Beach", "Grace Hospital") does not count.
GIVEN_NAMES = frozenset("""
aaron adam adrian alan albert alex alexander alexis alice alicia allison amanda amber amy andrea andrew
angela anna anne anthony antonio arthur ashley barbara benjamin beth betty beverly brandon brenda
brian brittany bruce bryan carl carlos carol caroline catherine charles cheryl chris christian
christina christine christopher cindy cynthia daniel danielle david debbie deborah debra denise dennis derek
diana diane donald donna dorothy douglas dylan edward elizabeth emily emma eric erica ethan eugene evelyn
frances frank gabriel gary george gerald gloria gregory hannah harold heather helen henry isabella jack
jacob jacqueline james jane janet janice jason jean jeffrey jennifer jeremy jerry jesse jessica joan joe
john jonathan jose joseph joshua joyce juan judith judy julia julie justin karen katherine kathleen
kathryn kathy keith kelly kenneth kevin kimberly kyle larry laura lauren lawrence linda lisa louis
margaret maria marie marilyn martha martin mary matthew megan melissa michael michelle nancy
natalie nathan nicholas nicole noah olivia pamela patricia patrick paul peter philip rachel ralph randy
raymond rebecca richard robert roger ronald ruth ryan samantha samuel sandra sara sarah scott sean sharon
shirley sophia stephanie stephen steven susan teresa terry thomas timothy tyler victoria vincent
walter wayne william zachary
""".split())
_PLACE_WORDS = frozenset("""
alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois
indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri
montana nebraska nevada hampshire jersey mexico york carolina dakota ohio oklahoma oregon pennsylvania rhode
tennessee texas utah vermont washington wisconsin wyoming north south east west new beach city county river lake
mountain valley falls springs heights island bay port fort park hospital clinic university college school
center centre bank church
""".split())
_PAIR = re.compile(r"(?<![\w'-])(?=([A-Z][a-z]+)\s+([A-Z][a-z'-]+))")


def _name_like(text):
    return any(m.group(1).casefold() in GIVEN_NAMES and m.group(2).casefold() not in _PLACE_WORDS
               for m in _PAIR.finditer(text))


def _contact(text, names):
    """Any saved contact name: a multi-word name in any case, a one-word name capitalized as a name."""
    low = " ".join(text.lower().split())
    for name in names:
        if not isinstance(name, str):
            continue
        words = name.split()
        if not words or any(len(re.sub(r"\W", "", w)) < 2 for w in words):
            continue
        if len(words) >= 2:
            if re.search(r"(?<!\w)" + re.escape(" ".join(words).lower()) + r"(?!\w)", low):
                return True
        elif re.search(r"(?<!\w)" + re.escape(words[0][0].upper() + words[0][1:]) + r"(?!\w)", text):
            return True
    return False


AUTHORS = ("cj", "ai")


def classify(text, names=(), *, authored):
    """(tier, reason) for a query written by `authored` ("cj" or "ai"; decided by the calling code
    path, never by text). reason is a short code, None for ALLOW. Never includes the text itself."""
    if authored not in AUTHORS:
        raise ValueError("unknown query author")
    if not isinstance(text, str):
        return BLOCK, "not_text"
    if secretscan.find(text):
        return BLOCK, "secret"
    if authored == "cj":  # D100r1: sent as typed, except an accidental secret
        for reason, test in (("card", _card), ("ssn", SSN.search), ("account", ACCOUNT.search),
                             ("account", IBAN.search)):
            if test(text):
                return BLOCK, reason
        return ALLOW, None
    checks = (("email", EMAIL.search), ("phone", PHONE_US.search), ("phone", PHONE_BARE.search),
              ("phone", PHONE_INTL.search), ("card", _card), ("ssn", SSN.search), ("account", ACCOUNT.search),
              ("account", IBAN.search), ("address", PO_BOX.search), ("address", ZIP4.search))
    for reason, test in checks:
        if test(text):
            return BLOCK, reason
    if HOME.search(text) and (STREET.search(text) or STREET_ANY.search(text)):
        return BLOCK, "home_address"
    if _street(text):
        return CONFIRM, "address"
    if SENSITIVE.search(text):
        if _contact(text, names):
            return CONFIRM, "contact_name"
        if _name_like(text):
            return CONFIRM, "personal_name"
        if FIRST_PERSON.search(text):
            return CONFIRM, "personal_context"
    return ALLOW, None


# v1.1.39 audits r6 to r8: the accidental-secret check for text CJ types (and, since r8, for every outgoing query). THE LIST:
#   * what secretscan finds, a card number (Luhn), an SSN, an IBAN, an account / routing number with its label (classify);
#   * an SSN label followed by nine digits, a spaced or dotted SSN, a query that is only nine digits;
#   * a LABEL (password, passwd, pwd, passcode, passphrase, pin, cvv, cvc, pass; api / access / auth / secret / private key or
#     token; key, token, secret) followed by a VALUE, directly or after "for / to / on / of / at / in" and up to five words
#     (_labelled). Talk ABOUT one ("my password is not working", "password rules", "pin 13") is not a value.
# Anything else CJ types goes out as typed (D161).
_LABEL = re.compile(r"\b(?:(?P<pw>pass\s?words?|passwd|pwd|passcode|passphrase)|(?P<pin>pin(?:\s?(?:code|number))?)|"
                    r"(?P<cvv>(?:cvv|cvc)2?)|(?P<key>(?:api|access|auth|authentication|secret|private|client|bearer)\s?"
                    r"(?:key|token|secret))|(?P<weak>key|token|secret)|(?P<pas>pass))\b", re.I)
# One or more connectors in a row ("is:", "is now", "was =", "'s"); v1.1.39 audit r9.
_CONNECT = (r"(?:(?:['\u2019]s\b|\b(?:is|was|are|were|now|currently|equals?|set\s+to|changed\s+to|(?:will|would|should|used\s+to|has|had)\s+(?:be|been)|"
            r"just|still|actually|called|really|simply|literally|basically|probably|usually|also)\b|->|=>|\.{2,}|"
            r"[=:#\-\u2013\u2014\u2026>(\[])"
            r"\s*)")
_DIRECT = re.compile(r"\s*(?:(?:number|code)\b\s*)?(%s*)[\"'`\u201c\u2018]?(\S+)" % _CONNECT, re.I)
_VIA = re.compile(r"\s+(?:for|to|on|of|at|in|from)\b(?:\s+[\w'.@]+){1,5}?\s*(%s+)[\"'`\u201c\u2018]?(\S+)" % _CONNECT, re.I)
# "change my PIN to 4821", "a password of hunter22", "my password for gmail hunter22" (v1.1.39 audit r10)
_TO = re.compile(r"\s+(?:to|of|as)\s+(?:be\s+)?[\"'`\u201c\u2018]?(\S+)", re.I)
_VIA_DIGITS = re.compile(r"\s+(?:for|to|on|of|at|in|from)\b(?:\s+[A-Za-z']+){1,5}?\s+(\d{4,8})(?!\w)", re.I)
_TALK = frozenset("not wrong incorrect expired too weak strong being been compromised hacked leaked invalid correct never no "
                  "always required the a an what lost stolen changed reset in on safe secure saved blank missing my your "
                  "protected locked needed asked it case stuck easy hard bad good old new same different unknown forgotten "
                  "gone broken short long required rejected refused denied blocked disabled enabled empty there here how why "
                  "when where who for to of at by from with and or if but so still now just only also very really shared "
                  "pwned strength length public private hidden visible optional mandatory unique value true false null none".split())
_YEAR = re.compile(r"(?:19|20)\d\d\Z")


def _is_value(kind, conn, value, mine):
    """True when `value`, after a secret's label and an optional connector, reads as the secret itself."""
    v = value.split("&", 1)[0].strip("\"'`.,;:!?()[]{}<>\u2018\u2019\u201c\u201d")
    low, digits = v.casefold(), sum(c.isdigit() for c in v)
    if low in _TALK or low.endswith("ing") or low.startswith(("http://", "https://")):
        return False
    letters = any(c.isalpha() for c in v)
    if v.isdigit():  # a year needs a connector ("pin is 2026", not "password 2026")
        short = 3 if kind == "cvv" else 4
        return kind in ("pw", "pin", "cvv", "key") and short <= len(v) and (bool(conn) or not _YEAR.match(v)) or (
            kind in ("weak", "pas") and conn in ("=", ":") and len(v) >= 4)
    if conn == "=":
        return len(v) >= 4
    if kind == "pin" and mine and conn and low in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"):
        return True  # "my pin is four eight two one"
    if kind == "pin" and not mine:
        return False
    mixed = letters and (digits > 0 or any(c in "!@#$%^*" for c in v))
    if kind == "pw":
        if conn == ":":
            return len(v) >= 4
        if conn in ("is", "was"):
            return (mixed and len(v) >= 5) or len(v) >= (4 if mine else 14)
        return mixed and len(v) >= 6
    if kind == "key":
        if conn in ("is", "was", ":"):
            return (mixed and len(v) >= 6) or len(v) >= 12
        return mixed and len(v) >= 10
    if kind in ("weak", "pas"):
        return mixed and ((conn == ":" and len(v) >= 6) or (conn in ("is", "was") and kind == "weak" and len(v) >= 8))
    return kind == "pin" and mine and mixed and conn in ("is", "was", ":") and len(v) >= 4


def _conns(run):
    """The kinds of connector in a run ("is: " -> is and ":"), as _is_value reads them; [""] for none."""
    run = run.casefold()
    kinds = [k for k in ("=", ":") if k in run]
    if re.search(r"[a-z>]", run):  # is / was / now / 's / ->
        kinds.append("is")
    return kinds or ([run.strip()] if run.strip() else [""])


def _labelled(text, weak=True):
    """True when `text` gives a labelled secret. weak=False leaves out bare key / token / secret / pass (ordinary chat)."""
    for m in _LABEL.finditer(text):
        kind = m.lastgroup
        if not weak and kind in ("weak", "pas"):
            continue
        tail, mine = text[m.end():m.end() + 120], bool(re.search(r"\bmy\b[^.?!\n]{0,60}\Z", text[:m.start()], re.I))
        for rx in (_DIRECT, _VIA):
            got = rx.match(tail)
            if got and any(_is_value(kind, conn, got.group(2), mine) for conn in _conns(got.group(1))):
                return True
        got = _TO.match(tail)
        if got and _is_value(kind, "", got.group(1), mine):
            return True
        if kind in ("pw", "key"):  # each word after "for X": letters and digits mixed reads as the value
            words = re.match(r"\s+(?:for|to|on|of|at|in|from)\b((?:\s+\S+){1,6})", tail, re.I)
            for w in (words.group(1).split()[1:] if words else ()):
                if any(ch.isalpha() for ch in w) and any(ch.isdigit() for ch in w) and _is_value(kind, "", w, mine):
                    return True
        got = _VIA_DIGITS.match(tail)
        if got and kind in ("pw", "pin") and not _YEAR.match(got.group(1)):
            return True
    return False


_SECRET_FORMS = (
    ("account", re.compile(r"\b(?:account|acct|routing)\b\D{0,12}\d{6,}", re.I)),
    ("ssn", re.compile(r"\b(?:ssn|itin|social\s?security)\b\D{0,16}\d{3}[\s.\-]?\d{2}[\s.\-]?\d{4}(?!\d)", re.I)),
    ("ssn", re.compile(r"(?<![\d.\-])\d{3}([ .])\d{2}\1\d{4}(?![\d\-])")),
    ("ssn", re.compile(r"\A\s*\d{9}\s*\Z")),
)
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")


def _secret_in(text):
    tier, reason = classify(text, authored="cj")
    if tier != ALLOW:
        return reason
    words = re.sub(r"[_\-]+", " ", _CAMEL.sub(" ", text))  # account_number, accountNumber, acct-no
    for t in (text, words):
        if _labelled(t):
            return "secret"
        for reason, rx in _SECRET_FORMS:
            if rx.search(t):
                return reason
    return None


def chat_secret(text):
    """v1.1.39 audit r7: an accidental password, PIN or SSN in an ORDINARY chat message, refused before it is stored. Narrower
    than typed_secret: pasted code ("key=value") and talk about an account number stay allowed, since they are not a search."""
    form = unicodedata.normalize("NFKC", text) if isinstance(text, str) else ""
    form = "".join(c for c in form if unicodedata.category(c) != "Cf")
    if SSN.search(form):
        return "ssn"
    for t in (form, re.sub(r"[_\-]+", " ", form)):
        if _labelled(t, weak=False):
            return "secret"
        for reason, rx in _SECRET_FORMS:
            if reason == "ssn" and not rx.pattern.startswith(r"\A") and rx.search(t):
                return reason
    return None


def typed_secret(text):
    """v1.1.39 audit r5 (D161): the reason code of an accidental secret in text CJ typed (a search, a page address), else None.
    Read as written, percent-decoded (a few times over) and with URL separators as spaces."""
    form = unicodedata.normalize("NFKC", text) if isinstance(text, str) else ""
    form = "".join(c for c in form if unicodedata.category(c) != "Cf")  # full-width digits, invisible characters
    for _ in range(4):
        for t in (form, _URL_SEPARATORS.sub(" ", form)):
            reason = _secret_in(t)
            if reason:
                return reason
        plain = unquote_plus(form)
        if plain == form:
            break
        form = plain
    return None


def private_run(text, names=()):
    """v1.1.29 r3 (D143): the stricter rule for a search query or a fetch URL's words inside a PRIVATE research run.
    On top of the AI-authored tiers (classify), a saved contact name, a personal-name-like pair or a written street
    address in any case counts with or without private context: in that run it can only have come from CJ's
    private question. (tier, reason); the reason never includes the text."""
    tier, reason = classify(text, names, authored="ai")
    if tier != ALLOW:
        return tier, reason
    if _contact(text, names):
        return CONFIRM, "contact_name"
    if _name_like(text):
        return CONFIRM, "personal_name"
    if STREET_ANY.search(text):
        return CONFIRM, "address"
    return ALLOW, None


_URL_SEPARATORS = re.compile(r"[/=&?#+]+")


def url_words(url, *, host=False):
    """v1.1.29 r3 (D143): a URL's path, query and fragment as words for the query rules, twice: as written, and with
    hyphens and underscores as spaces ("/123-main-street" -> "123 main street"; "?owner=Robert+Examplesen" ->
    "owner Robert Examplesen"); dots stay, so an email keeps its form. v1.1.29 r4 (D144): host=True puts the host part
    (any user part included) in front, as written and with its labels as words ("123-main-street.example.org" ->
    "123 main street example org"); the default leaves the host out (a search result's host, see private_url)."""
    try:
        parts = urlsplit(url if isinstance(url, str) else "")
    except ValueError:
        return ""
    text = " ".join(_URL_SEPARATORS.sub(" ", unquote_plus(" ".join((parts.path, parts.query, parts.fragment)))).split())
    words = "%s ; %s" % (text, " ".join(re.sub(r"[-_]+", " ", text).split()))
    if not host:
        return words
    netloc = unquote_plus(parts.netloc)
    return "%s ; %s ; %s" % (netloc, " ".join(re.sub(r"[-_.:@]+", " ", netloc).split()), words)


def _host(url):
    try:
        return (urlsplit(url if isinstance(url, str) else "").hostname or "").rstrip(".")
    except ValueError:
        return ""


def result_hosts(urls):
    """v1.1.29 r4 (D144): the exact hosts of a run's own search-result URLs."""
    return {h for h in map(_host, urls) if h}


def private_url(url, names=(), *, result_hosts=()):
    """v1.1.29 r4 (D144): (tier, reason) for ONE fetch hop inside a PRIVATE research run (the private_run rule).
    Provenance, like D100r1: a host taken from this run's own search results (`result_hosts`, exact match) is a
    public site's name, so only its path, query and fragment are checked; any other URL (model-built, from the
    question or from memory) is checked in full, hostname included. Called before every hop is requested."""
    host = _host(url)
    return private_run(url_words(url, host=not host or host not in set(result_hosts)), names)
