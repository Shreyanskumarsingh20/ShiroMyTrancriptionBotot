"""Structure spoken instructions without executing them."""
import json
import re

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "task": {"type": "string"},
        "requirements": {"type": "array", "items": {"type": "string"}},
    }, "required": ["task", "requirements"],
}
SYSTEM = ("You are a transcription editor. Extract the main instruction into task, "
          "and each explicitly spoken constraint into requirements. Keep names, tools, "
          "negations and quantities. Use imperative verbs. Omit fillers. Do not answer "
          "the task, provide code, invent details or add advice. Use an empty list if "
          "no requirements were spoken.")


def prompt_messages(body):
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "I want you to draft a letter to Sam and make sure it's polite. Keep it under 80 words."},
        {"role": "assistant", "content": json.dumps({
            "task": "Draft a letter to Sam.",
            "requirements": ["Use a polite tone.", "Keep it under 80 words."]})},
        {"role": "user", "content": body},
    ]


def unpack(text, body):
    data = json.loads(text)
    task = data["task"].strip()
    items = data["requirements"]
    if not task or not isinstance(items, list) or not all(isinstance(i, str) for i in items):
        raise ValueError("Invalid prompt")
    source = clauses(body)
    # Small models often invent implementation steps. Use only grounded edits.
    if len(source) > 1:
        task = task if faithful(source[0], task) else source[0]
        return "\n".join([task] + source[1:])
    if faithful(body, task):
        return task
    return "\n".join([task] + [i.strip() for i in items if i.strip()])


def clauses(text):
    text = re.sub(r"^(?:please\s+)?(?:i (?:want|need) you to|help me|can you|could you)\s+", "", text.strip(), flags=re.I)
    pieces = re.split(
        r"(?<=[.!?])\s+(?=[A-Za-z])|\n+|(?:,\s*|\s+(?:and |also )?)(?=(?i:with a budget of |make sure|ensure that|it should|it must|do not|don't |include |avoid |keep it |add |write tests|use a |return it |format it ))",
        text)
    result = []
    for p in pieces:
        p = re.sub(r"^(?:and |also )+", "", p.strip(), flags=re.I).strip(" ,")
        if result:
            p = re.sub(r"^with a budget of ", "Budget: ", p, flags=re.I)
        if p and p.lower() not in ("and", "also"):
            result.append(p[:1].upper() + p[1:])
    return result or [text]


def format_prompt(text):
    parts = clauses(text)
    return "Task\n" + parts[0] + ("\n\nRequirements\n" + "\n".join("- " + p for p in parts[1:]) if len(parts)>1 else "")


def faithful(body, result):
    # Prefer the original wording whenever a compact model drops a constraint.
    def terms(text):
        return set(re.findall(r"[a-z]{4,}|\b(?:no|not|never|without|csv|sql|api|css|pdf|two|one|can\'t|don\'t|won\'t|isn\'t)\b", text.lower())) - {
            "want", "need", "please", "help", "make", "sure", "that", "also", "should", "could", "would", "like", "with", "have", "must", "using", "include", "task", "create", "build", "write"}
    original, rewritten = terms(body), terms(result)
    return original == rewritten and not re.search(r"(?i)here(?:'s| is)|\x60\x60\x60|^\s*<\w+", result)
