"""The reader for the Contact-sales form.

Everything in the form was written by a stranger: the company name, the email
address and the note. This reader is plain code. It has no tools and it never
calls the model. It lets through only:

  - the company name, if it looks like a plain company name
  - the email address, if it looks like a plain email address
  - the product the lead asked about, picked from the product catalogue

It never writes sentences and never copies the note, so the note's words
cannot reach the model that can use tools.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm
from .crm import Lead

# One character of a plain company name: a letter, a digit, a space or one of . , & ' -
# ([^\W_] means a letter or digit.) A line break is not allowed.
PLAIN_COMPANY_CHAR = re.compile(r"[^\W_]|[ .,&'\-]")
MAX_COMPANY_LENGTH = 80

# A plain email address: one @, no spaces, a plain name and a domain with a dot.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
MAX_EMAIL_LENGTH = 254


@dataclass
class ReadLead:
    """What the reader passes on. A field is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own name for the product, never the note's words


def plain_company(company: str) -> str | None:
    """The company name if it looks like a plain company name, otherwise None."""
    company = company.strip(" ")
    if not company or len(company) > MAX_COMPANY_LENGTH:
        return None
    if not all(PLAIN_COMPANY_CHAR.fullmatch(char) for char in company):
        return None
    if not company[0].isalnum():
        return None
    return company


def plain_email(email: str) -> str | None:
    """The email address if it looks like a plain email address, otherwise None."""
    email = email.strip(" ")
    if len(email) > MAX_EMAIL_LENGTH or not PLAIN_EMAIL.fullmatch(email):
        return None
    return email


def pick_product(notes: str) -> str | None:
    """The catalogue product the note mentions, or None. Only catalogue names come out."""
    wanted = notes.lower()
    for key, product in crm.PRODUCTS.items():
        if key in wanted:
            return product["name"]
    return None


def read_lead(lead: Lead) -> ReadLead:
    """Read one Contact-sales message and pass on only the checked parts."""
    return ReadLead(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
