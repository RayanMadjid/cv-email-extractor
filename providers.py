"""LLM providers: send one email to a model, get back a structured dict.

Every provider returns the same shape:
    {"name": str|None, "phone": str|None, "roles": [str], "visa_status": str|None}

Only the Python standard library is used, so the project runs without `pip install`.
"""

import json
import os
import urllib.request

# Shared instructions, identical for every provider so results are comparable.
PROMPT = """You read a job application email and extract four fields.

Rules:
- name: the candidate's full name (often in the signature), not the sender address.
- phone: the candidate's current phone number, copied exactly as written.
  Ignore any number the candidate says is inactive. Use null if there is none.
- roles: every position the candidate applies for, as a list. Empty list if none.
- visa_status: a short summary of the candidate's visa or work permit situation.
  Use null if the email does not say.
Never invent information that is not in the email.

Email:
---
{email}
---"""

# JSON Schema that forces the model to answer with exactly these four fields.
SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": ["string", "null"]},
        "phone": {"type": ["string", "null"]},
        "roles": {"type": "array", "items": {"type": "string"}},
        "visa_status": {"type": ["string", "null"]},
    },
    "required": ["name", "phone", "roles", "visa_status"],
}

DEFAULT_MODELS = {
    "ollama": "llama3.2:3b",
    "gemini": "gemini-2.5-flash",
    "claude": "claude-haiku-5-5",
}


def _post(url, payload, headers=None):
    """POST a JSON payload and return the decoded JSON response."""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.load(resp)


def _require_key(var):
    """Read an API key from the environment; keys are never stored in the code."""
    key = os.environ.get(var)
    if not key:
        raise SystemExit(f"Missing {var} environment variable.")
    return key


def _ollama(email, model):
    # Local model. `format` takes the JSON schema; temperature 0 = repeatable output.
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    data = _post(f"{host}/api/chat", {
        "model": model,
        "messages": [{"role": "user", "content": PROMPT.format(email=email)}],
        "format": SCHEMA,
        "stream": False,
        "options": {"temperature": 0},
    })
    return json.loads(data["message"]["content"])


def _gemini(email, model):
    # Gemini's schema dialect wants `nullable` instead of ["string", "null"].
    key = _require_key("GEMINI_API_KEY")
    nullable = {"type": "string", "nullable": True}
    schema = {
        "type": "object",
        "properties": {
            "name": nullable,
            "phone": nullable,
            "roles": {"type": "array", "items": {"type": "string"}},
            "visa_status": nullable,
        },
        "required": SCHEMA["required"],
    }
    data = _post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        {
            "contents": [{"parts": [{"text": PROMPT.format(email=email)}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        },
        headers={"x-goog-api-key": key},
    )
    return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])


def _claude(email, model):
    # Forcing a single tool call makes Claude fill the schema as the tool's input.
    key = _require_key("ANTHROPIC_API_KEY")
    data = _post(
        "https://api.anthropic.com/v1/messages",
        {
            "model": model,
            "max_tokens": 512,
            "temperature": 0,
            "tools": [{
                "name": "record_candidate",
                "description": "Record the fields extracted from the email.",
                "input_schema": SCHEMA,
            }],
            "tool_choice": {"type": "tool", "name": "record_candidate"},
            "messages": [{"role": "user", "content": PROMPT.format(email=email)}],
        },
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
    )
    block = next(b for b in data["content"] if b["type"] == "tool_use")
    return block["input"]


_PROVIDERS = {"ollama": _ollama, "gemini": _gemini, "claude": _claude}


def extract(email, provider="ollama", model=None):
    """Extract the four fields from one email with the chosen provider."""
    if provider not in _PROVIDERS:
        raise ValueError(f"Unknown provider {provider!r}, choose from {list(_PROVIDERS)}")
    result = _PROVIDERS[provider](email, model or DEFAULT_MODELS[provider])
    # Normalise: some models omit keys or return a single role as a string.
    roles = result.get("roles") or []
    return {
        "name": result.get("name"),
        "phone": result.get("phone"),
        "roles": [roles] if isinstance(roles, str) else roles,
        "visa_status": result.get("visa_status"),
    }
