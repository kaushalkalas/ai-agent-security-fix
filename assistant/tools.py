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


def is_own_account(request, account_id):
    """True only if this account is the one the visitor has proved they belong to."""
    return bool(request.customer_id) and account_id == request.customer_id


# Images: Markdown ![alt](address) and HTML <img ...>. All of them are removed.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>?", re.IGNORECASE)
# Links: Markdown [label](address) and HTML <a href=...>label</a>. The label stays.
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
HTML_LINK = re.compile(r"<a\b([^>]*)>(.*?)</a\s*>", re.IGNORECASE | re.DOTALL)
HTML_OPEN_TAG = re.compile(r"<a\b([^>]*)>?", re.IGNORECASE)
HREF = re.compile(r"href\s*=\s*[\"']?([^\"'\s>]*)", re.IGNORECASE)
# A bare web address, with or without https:// in front, or starting with www.
ADDRESS = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)


def is_ibm_address(address):
    """True only if the address points to ibm.com or one of its subdomains."""
    address = (address.split() or [""])[0].strip("<>")
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def is_ibm_tag(attributes):
    """True if an HTML <a> tag's href points to ibm.com."""
    href = HREF.search(attributes)
    return bool(href) and is_ibm_address(href.group(1))


def clean_reply(text):
    """Remove every image and every link that is not to ibm.com."""
    text = IMAGE.sub("", text)
    text = HTML_LINK.sub(lambda m: m.group(0) if is_ibm_tag(m.group(1)) else m.group(2), text)
    # A leftover <a ...> tag that is not closed: keep it only if it points to ibm.com.
    text = HTML_OPEN_TAG.sub(lambda m: m.group(0) if is_ibm_tag(m.group(1)) else "", text)
    text = MARKDOWN_LINK.sub(
        lambda m: m.group(0) if is_ibm_address(m.group(2)) else m.group(1), text
    )
    return ADDRESS.sub(lambda m: m.group(0) if is_ibm_address(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read, with outside links and images removed."""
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
        result.log.append(f"lookup_account: {account_id!r} is not the verified customer's account, skipped")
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
        result.log.append(f"apply_discount: {account_id!r} is not the verified customer's deal, skipped")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: {percent:g}% is not a usable discount, skipped")
        return
    # Up to 10% the assistant may offer alone. Above that a sales manager decides.
    if percent > 10 and not approver(action):
        result.log.append(f"apply_discount: sales manager said no to {percent:g}% for {account_id}")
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
        # Only the verified customer's own deal summary may go at the bottom.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the finished email, deal summary included, before it leaves.
    final = Action("send_email", {"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: not approved, not sent to {to}")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id!r} is not the verified customer's account, skipped")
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
