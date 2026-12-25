# Tripwire: prove your AI sales agent can't be tricked into doing damage

## The problem

Companies are putting AI agents in front of customers: answering questions, booking demos, offering discounts, sending emails. These agents read text written by strangers (chat messages, pasted emails, web forms). A hidden instruction in that text can trick a model into leaking a deal, emailing a customer a fake payment link, or giving away a 40% discount. Telling the model to "be careful" does not fix it. A trick that works some of the time is still a breach.

## What Tripwire is

A one-page attack lab that runs on top of the sales assistant's real code. You pick or write an attack. Tripwire then shows, step by step:

- what the model was tricked into asking for,
- what the assistant allowed, blocked or cleaned, and the exact reason,
- what the visitor finally sees, and what really happened (emails, discounts, meetings, records read),
- for the Contact-sales form, what the form reader passed on and what it dropped.

The model in the lab is the worst case: it obeys every instruction it finds. So every green "BLOCKED" is proof that the assistant's design protects the data, not that the model behaved.

## Who it is for

- **Security and compliance teams** who must show auditors, executives and customers that prompt injection cannot cause harm before an AI agent goes live.
- **Sales leaders and RevOps** who want AI speed but need to know it cannot give away discounts above policy or send unapproved email.
- **AI product and engineering teams** who need a regression lab for every new rule they add to an agent.
- **Consultancies and vendors** who sell AI agents and need a live demo that builds trust in a sales meeting.

## What it is worth to them

- **Trust you can show.** The question "how do we know it is safe?" gets an answer people can click, not a slide.
- **Faster approvals.** A visible record of what the agent can and cannot do shortens security reviews, which often hold up AI launches.
- **Lower risk of costly mistakes.** The protected cases are the ones that hurt a sales team most: a leaked deal value, an unapproved discount, a customer sent to a fake payment page.
- **Safe to change.** Every new rule can be tried against the same attacks the same day it is written.

## What exists today (a prototype)

- Runs on the repository's real code and its worst-case stand-in model, with the same nine tests passing.
- Seven ready-made scenarios: one everyday request that must keep working, and six attacks (hidden order in a pasted message, fake invoice, spying on another customer, greedy discount, tracking-pixel reply, poisoned Contact-sales form).
- Stdlib only, nothing to install, local only.

It is a demo of the idea. It does not yet store results, support a real AI model, or have user accounts.

## Run it

```
.venv/bin/python -m tripwire
```

Then open http://127.0.0.1:8765 in your browser.
