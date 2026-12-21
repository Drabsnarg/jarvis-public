"""The outreach draft (STEP5_DESIGN section 5): text only, from a fixed template, held in the
approval queue. It is clearly labelled as a concept built from the business's public website and
carries the CAN-SPAM placeholders (postal address, opt-out line) and the sender placeholder, which
CJ fills in by hand before any send. Sending is not built. No AI writes or changes this text.

Audit A1-02: the draft only says what is true. What the concept has is described ONLY from the
features read back from the built page (sample.features); nothing is said about https or hosting
(Jarvis hosts nothing), about the page being quick, or about details being up to date. What
Jarvis does not know stays an explicit blank for CJ: who CJ is and what CJ does, CJ's contact
details, and the business's phone or email when its site showed none.
"""
from jarvis_engine import approval_queue as aq

from . import scoring

LINK_PLACEHOLDER = "[LINK TO THE SAMPLE - CJ adds this before sending]"
SCREENSHOT_PLACEHOLDER = "[ATTACH THE SCREENSHOTS - CJ attaches them before sending]"
IDENTITY_PLACEHOLDER = "[YOUR NAME / WHAT YOU DO]"
CONTACT_PLACEHOLDER = "[YOUR CONTACT DETAILS - CJ fills this in before sending]"
THEIR_CONTACT_PLACEHOLDER = ("[THEIR PHONE / EMAIL - not found on their website; CJ adds it to the concept and "
                             "here, or deletes this line]")


def concept_lines(feat):
    """One plain sentence per feature the built page really has (sample.features), in a fixed order."""
    out = []
    phone, email = feat.get("phone"), feat.get("email")
    if phone and email:
        out.append("Your phone number (%s) and email address (%s) are shown at the top of the page." % (phone, email))
    elif phone:
        out.append("Your phone number (%s) is shown at the top of the page." % phone)
    elif email:
        out.append("Your email address (%s) is shown at the top of the page." % email)
    if feat.get("mobile"):
        out.append("It is laid out for phones as well as computers.")
    if feat.get("static"):
        out.append("It is one small page (about %d KB) with no scripts and nothing loaded from other sites."
                   % feat["kb"])
    return out


def draft(prospect, screenshots=0, feat=None):
    """{"subject", "body"} for one flagged business. `feat` is sample.features() of the built page;
    without it the draft says nothing about the concept's features."""
    # D33 H4: one plain line whatever the name holds (no line break can reach the subject)
    name, site = scoring.clean(prospect["name"], 120) or "your business", scoring.clean(prospect["url"], 300)
    lines = ["Hello %s team," % name, "",
             "I am %s. I came across your website (%s) and put together a free one-page concept "
             "of how a refreshed site could look." % (IDENTITY_PLACEHOLDER, site), "",
             aq.CONCEPT_NOTICE.format(business=name), "",
             "What I noticed on your current site:"]
    lines += ["- " + r["text"] for r in prospect["reasons"]]
    has = concept_lines(feat or {})
    if has:
        lines += ["", "What the concept has:"] + ["- " + b for b in has]
    if feat is not None and not feat.get("phone") and not feat.get("email"):
        lines += ["", THEIR_CONTACT_PLACEHOLDER]
    lines += ["", "You can see the concept here: " + LINK_PLACEHOLDER]
    if screenshots:
        lines += [SCREENSHOT_PLACEHOLDER]
    lines += ["", "If you would like to talk about it, just reply to this email. If not, no problem at all.", "",
              "Best regards,", aq.SENDER_PLACEHOLDER, CONTACT_PLACEHOLDER, aq.ADDRESS_PLACEHOLDER, "",
              aq.OPT_OUT_PLACEHOLDER]
    return {"subject": aq.SUBJECT_PREFIX + name, "body": "\n".join(lines)}
