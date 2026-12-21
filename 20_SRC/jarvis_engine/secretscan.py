"""Secret scan for imported text (D6; D33 part 4): deterministic patterns, no AI.

find(text) -> [Finding(kind, start, end)] (sorted, not overlapping); redact(text) replaces each one
with "[REDACTED <kind>]". Kinds: private_key, aws_key, api_key, github_token, slack_token,
google_key, bearer_token, jwt, password, card_number (13-19 digits that pass the Luhn check).
A finding never carries the matched text itself, so it can be stored and shown safely.
"""
import re
from dataclasses import dataclass

PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
                               re.S)),
    ("aws_key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("api_key", re.compile(r"\b(sk-(ant-|proj-)?[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|csk-[A-Za-z0-9]{20,})\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer_token", re.compile(r"\b[Bb]earer\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("password", re.compile(r"(?i)\b(password|passwd|pwd|passcode|secret|api[_ -]?key|access[_ -]?token|token)\b"
                            r"\s*[:=]\s*[\"']?[^\s\"',;]{4,}")),
]
_DIGITS = re.compile(r"(?<![0-9])(?:[0-9][ -]?){12,18}[0-9](?![0-9])")


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int


def _luhn(digits):
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def find(text):
    if not isinstance(text, str) or not text:
        return []
    raw = []
    for kind, rx in PATTERNS:
        raw += [Finding(kind, m.start(), m.end()) for m in rx.finditer(text)]
    for m in _DIGITS.finditer(text):
        digits = re.sub(r"[ -]", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn(digits):
            raw.append(Finding("card_number", m.start(), m.end()))
    out = []
    for f in sorted(raw, key=lambda f: (f.start, -(f.end - f.start))):
        if out and f.start < out[-1].end:  # overlapping: keep the earlier, longer one
            if f.end > out[-1].end:
                out[-1] = Finding(out[-1].kind, out[-1].start, f.end)
            continue
        out.append(f)
    return out


def redact(text, findings=None):
    findings = find(text) if findings is None else findings
    out, pos = [], 0
    for f in findings:
        out.append(text[pos:f.start])
        out.append("[REDACTED %s]" % f.kind)
        pos = f.end
    out.append(text[pos:])
    return "".join(out)


def kinds(findings):
    """{kind: count} for showing what was found without showing it."""
    out = {}
    for f in findings:
        out[f.kind] = out.get(f.kind, 0) + 1
    return out
