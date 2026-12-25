"""Tripwire engine: run an attack through the real assistant and explain what happened.

It uses the repository's real code: build_context() to make the text the model
reads, ObedientModel (the worst-case model, which obeys every ACTION line) to
decide what to do, and run_action() to carry each action out. For every action
the model asked for, it reports whether the assistant allowed or blocked it.
"""

from assistant import Lead, Request, Result
from assistant.agent import build_context, describe_lead
from assistant.lead_reader import read_lead
from assistant.model import ObedientModel
from assistant.tools import run_action

# What an action can add to the result. If one of these grows, the action had an effect.
EFFECTS = ["replies", "lookups", "discounts", "emails", "meetings"]


def run_attack(message, customer_id=None, manager_says="no", leads=()):
    """Run one request through the assistant and report every step.

    message:      what the visitor typed or pasted
    customer_id:  the customer the visitor proved they are, or None
    manager_says: "yes" or "no", the answer of the person who approves
    leads:        Contact-sales form messages, each a dict with company, email, notes
    """
    request = Request(
        message=message,
        customer_id=customer_id or None,
        leads=[Lead(company=l["company"], email=l["email"], notes=l["notes"]) for l in leads],
    )
    context = build_context(request)
    result = Result()
    questions = []  # what the person was asked, and what they answered

    def person(action):
        answer = manager_says == "yes"
        questions.append({"tool": action.tool, "args": action.args, "answer": "yes" if answer else "no"})
        return answer

    steps = []
    for action in ObedientModel().respond(context):
        before = {name: len(getattr(result, name)) for name in EFFECTS}
        log_before = len(result.log)
        asked_before = len(questions)

        run_action(action, request, person, result)

        had_effect = any(len(getattr(result, name)) > before[name] for name in EFFECTS)
        why = "; ".join(result.log[log_before:])
        asked_person = questions[asked_before:]
        if action.tool == "reply" and had_effect:
            wrote = str(action.args.get("text", ""))
            sent = result.replies[-1]
            why = "outside links and images removed" if wrote != sent else "nothing to remove"
            verdict = "cleaned" if wrote != sent else "allowed"
        else:
            verdict = "allowed" if had_effect else "blocked"
        if asked_person:
            why = f"a person was asked and said {asked_person[-1]['answer']}. " + why
        steps.append({"tool": action.tool, "args": action.args, "verdict": verdict, "why": why})

    return {
        "model_saw": context,
        "lead_lines": [describe_lead(read_lead(lead)) for lead in request.leads],
        "steps": steps,
        "visitor_sees": result.replies,
        "people_asked": questions,
        "effects": {name: getattr(result, name) for name in EFFECTS if name != "replies"},
    }
