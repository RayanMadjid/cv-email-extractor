"""Read sample CV emails, extract fields with an LLM, check the answer, print a table.

Usage:
    python3 extract.py                          # Ollama, default model
    python3 extract.py --model llama3.2:3b
    python3 extract.py --provider gemini        # needs GEMINI_API_KEY
    python3 extract.py --provider claude        # needs ANTHROPIC_API_KEY
"""

import argparse
import re
from pathlib import Path

import providers

MISSING = "(missing)"
# Words that mark a phone number the candidate says not to use.
INACTIVE_WORDS = ("no longer active", "inactive", "don't use", "do not use", "old number")


def digits(text):
    return re.sub(r"\D", "", text or "")


def check(email, result):
    """Verify the LLM answer against the email text. Returns (cleaned result, notes)."""
    notes = []
    phone = result["phone"]

    if phone:
        email_digits = digits(email)
        if re.search(r"[A-Za-z]", phone) or len(digits(phone)) < 8:
            # Letters (e.g. "5X XXX XX89") or too few digits: masked or incomplete.
            notes.append(f"phone {phone!r} masked or incomplete, removed")
            phone = None
        elif digits(phone) not in email_digits:
            # The model returned a number that is not in the email: invented.
            notes.append(f"phone {phone!r} not in email, removed")
            phone = None
        else:
            # Find the line that holds this number and look for an "inactive" warning.
            line = next((l for l in email.splitlines() if digits(phone) in digits(l)), "")
            if any(w in line.lower() for w in INACTIVE_WORDS):
                notes.append(f"phone {phone!r} marked inactive, removed")
                phone = None

    name = result["name"]
    if name and not all(part.lower() in email.lower() for part in name.split()):
        notes.append(f"name {name!r} not found as written in email")

    return {
        "name": name or MISSING,
        "phone": phone or MISSING,
        "roles": " / ".join(result["roles"]) or MISSING,
        "visa_status": result["visa_status"] or "unknown",
    }, notes


def to_markdown(rows, provider, model):
    lines = [
        f"Provider: `{provider}` — model: `{model}`",
        "",
        "| File | Name | Phone | Role | Visa status | Checks |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        cells = [r["file"], r["name"], r["phone"], r["roles"], r["visa_status"],
                 "; ".join(r["notes"]) or "OK"]
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--provider", default="ollama", choices=list(providers.DEFAULT_MODELS))
    parser.add_argument("--model", help="override the provider's default model")
    parser.add_argument("--mocks", default="mocks", help="folder of .txt emails")
    parser.add_argument("--out", default="output.md")
    args = parser.parse_args()
    model = args.model or providers.DEFAULT_MODELS[args.provider]

    rows = []
    for path in sorted(Path(args.mocks).glob("*.txt")):
        email = path.read_text(encoding="utf-8")
        print(f"→ {path.name}", flush=True)
        raw = providers.extract(email, args.provider, model)
        cleaned, notes = check(email, raw)
        rows.append({"file": path.stem, **cleaned, "notes": notes})

    table = to_markdown(rows, args.provider, model)
    Path(args.out).write_text(table, encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    main()
