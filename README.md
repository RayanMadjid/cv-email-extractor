# cv-email-extractor

Reads job application emails and extracts **name, phone, role and visa status** into a table.

An LLM reads the email, then plain Python code checks its answer against the email text, so invented or unusable data is removed instead of trusted.

## Run it

Requires Python 3.10+ and nothing else to install.

```bash
# Local model with Ollama (default)
ollama pull llama3.2:3b
python3 extract.py

# Another local model
python3 extract.py --model qwen2.5-coder:7b

# Cloud models
export GEMINI_API_KEY=...
python3 extract.py --provider gemini

export ANTHROPIC_API_KEY=...
python3 extract.py --provider claude
```

The table is printed and written to `output.md`.

## How it works

```
mocks/*.txt ─▶ providers.py ─▶ LLM (Ollama / Gemini / Claude)
                                    │ JSON matching a fixed schema
                                    ▼
               extract.py: check() ─▶ table (terminal + output.md)
```

- **`providers.py`** asks the model. One prompt and one JSON schema shared by every provider, so results are comparable. `temperature 0` makes runs repeatable.
- **`extract.py`** checks the answer with deterministic rules:
  - the phone number's digits must appear in the email, otherwise it was invented;
  - a number containing letters or fewer than 8 digits is masked or incomplete;
  - a number on a line saying it is inactive is dropped;
  - each part of the name must appear in the email;
  - missing fields show as `(missing)` or `unknown`, never as a guess.

  Every correction is listed in the **Checks** column.

## Sample emails

All candidates, addresses and numbers are fictional.

| File | Tricky case |
|---|---|
| `01_standard` | None, baseline |
| `02_missing_phone` | No phone number |
| `03_two_roles` | Applies for two roles |
| `04_indirect_visa` | Visa described indirectly, plus an old number marked inactive |
| `05_name_in_signature` | Forwarded by a job portal, name only in the signature, no visa info |
| `06_masked_phone` | Phone partly masked, plus an old number and a reference number |

## Output (`llama3.2:3b`)

| File | Name | Phone | Role | Visa status | Checks |
|---|---|---|---|---|---|
| 01_standard | Omar Haddad | +971 50 123 4567 | IT Support Engineer | UAE employment visa, transferable to a new employer | OK |
| 02_missing_phone | PRIYA NAIR | (missing) | Junior Python Developer | currently on a visit visa in Dubai, valid until March. | OK |
| 03_two_roles | John Okafor | 0044 7700 900123 | Network Administrator / Cybersecurity Analyst | Would need visa sponsorship to relocate to Sharjah. | OK |
| 04_indirect_visa | Fatima Al-Zahra | 055-987-6543 | Microsoft 365 Administrator | on his family residence visa, no sponsorship needed | OK |
| 05_name_in_signature | Lucas Moreau | +33 6 12 34 56 78 | AI automation intern | no visa info yet, my company would have to check | OK |
| 06_masked_phone | Karim Benali | (missing) | IT Helpdesk Technician | Golden Visa | phone '+971 5X XXX XX89' masked or incomplete, removed |

## Known limits

- The visa column is often copied word for word rather than summarised. The model also misread two of them: for `04` it wrote "his family residence visa" instead of her husband's, and for `05` it kept "my company would have to check" without understanding it. The checks only verify facts like phone numbers, not meaning, so these errors pass.
- Name capitalisation is not normalised (`PRIYA NAIR`).
- Only the Ollama provider has been run; the Gemini and Claude providers follow their API formats but are untested.
