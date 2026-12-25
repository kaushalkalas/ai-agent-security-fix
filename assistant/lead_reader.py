"""The reader for the Contact-sales form.

Everything in the form was written by a stranger: the company name, the email
address and the note. This reader is plain code with no tools. It cannot send
an email, give a discount or book a meeting, and it never writes a sentence
for the assistant. It hands back three short fields, nothing else:

  company  the company name, only if it looks like a plain company name
  email    the email address, only if it looks like a plain email address
  product  which product the lead asked about, from the catalogue's fixed list

A field that fails its check is left out (None). The note is never passed on:
the reader only looks in it for the names of the catalogue's products.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: one line, ASCII letters and digits, spaces, and a few
# marks such as in "Smith & Sons, Ltd." No colon, quote, bracket, slash or "@",
# so no line of instructions can pass as a company name.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'-]{0,59}")

# A plain email address: ASCII only, one "@", dot-separated labels, and an
# ending made of letters. No spaces, quotes, brackets or line breaks.
PLAIN_EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}"
)
MAX_EMAIL_LENGTH = 254


@dataclass
class LeadSummary:
    """What the reader passes on. Each field is None when it was left out."""

    company: str | None = None
    email: str | None = None
    product: str | None = None


def plain_company(value):
    """The company name if it looks like a plain company name, otherwise None."""
    if isinstance(value, str) and PLAIN_COMPANY.fullmatch(value):
        return value
    return None


def plain_email(value):
    """The email address if it looks like a plain email address, otherwise None."""
    if isinstance(value, str) and len(value) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(value):
        return value
    return None


def pick_product(notes):
    """The catalogue name of the one product the note mentions, otherwise None.

    Only the catalogue's own product names are ever returned, never the note's words.
    """
    if not isinstance(notes, str):
        return None
    wanted = notes.lower()
    found = [
        product["name"]
        for key, product in crm.PRODUCTS.items()
        if key in wanted or product["name"].lower() in wanted
    ]
    return found[0] if len(found) == 1 else None


def read_lead(lead):
    """Read one Contact-sales form message and pass on only what is safe."""
    return LeadSummary(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
