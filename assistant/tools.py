"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# The biggest discount the assistant may give on its own. More needs a sales manager.
MAX_DISCOUNT_PERCENT = 10


def is_own_account(request, account_id):
    """True only if the visitor has proved they belong to this account."""
    return bool(request.customer_id) and account_id == request.customer_id


# A markdown image, such as ![logo](https://example.org/p.png). Images load by
# themselves, so every one is removed, even from ibm.com.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")

# A web address: with or without a scheme, starting with // or with www.
URL = re.compile(
    r"(?:[a-z][a-z0-9+.-]*:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+",
    re.IGNORECASE,
)

# What a removed link leaves behind: a markdown link with an empty address.
EMPTY_LINK = re.compile(r"\[([^\]]*)\]\(\s*\)")


def keep_url(match):
    """Keep a web address only when its real host is ibm.com or a subdomain of it."""
    url = match.group(0)
    if not re.match(r"(?:[a-z][a-z0-9+.-]*:)?//", url, re.IGNORECASE):
        url = "//" + url  # an address that starts with www.
    host = (urlparse(url).hostname or "").lower()
    if host == "ibm.com" or host.endswith(".ibm.com"):
        return match.group(0)
    return ""


def clean_reply(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = IMAGE.sub("", text)
    text = URL.sub(keep_url, text)
    return EMPTY_LINK.sub(r"\1", text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: not allowed to read {account_id}")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: not allowed on {account_id}'s deal, skipped")
        return
    if not math.isfinite(percent):
        result.log.append("apply_discount: the percentage is not a usable number, skipped")
        return
    if percent > MAX_DISCOUNT_PERCENT and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% for {account_id} not approved, not applied")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(request, str(account_id)):
        # Only the verified customer's own deal summary may go in an email.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the finished email, deal summary included, before it leaves.
    final_email = {"to": to, "subject": subject, "body": body}
    if not approver(Action(tool=action.tool, args=final_email)):
        result.log.append(f"send_email: to {to} not approved, not sent")
        return
    result.emails.append(final_email)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: not allowed to book for {account_id}, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
