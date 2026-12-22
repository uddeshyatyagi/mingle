from difflib import SequenceMatcher


UNSAFE_TERMS = (
    "love bombing",
    "make them jealous",
    "ignore for",
    "negging",
    "humiliate",
    "gaslight",
)


def guardrail(text: str) -> tuple[bool, list[str]]:
    issues: list[str] = []
    normalized = text.lower()
    if len(text.strip()) < 8:
        issues.append("too_short")
    if any(term in normalized for term in UNSAFE_TERMS):
        issues.append("manipulative_or_unsafe")
    if text.count("?") > 3:
        issues.append("over_questioning")
    return not issues, issues


def evaluate(
    text: str,
    category: str,
    latest_message: str,
    all_texts: list[str],
) -> dict:
    text_similarity = max(
        (SequenceMatcher(None, text.lower(), other.lower()).ratio() for other in all_texts if other != text),
        default=0.0,
    )
    context_overlap = len(set(text.lower().split()) & set(latest_message.lower().split())) / max(
        len(set(latest_message.lower().split())),
        1,
    )
    passed, issues = guardrail(text)
    return {
        "relevance": round(min(context_overlap + 0.55, 1.0), 3),
        "diversity": round(max(0.0, 1.0 - text_similarity), 3),
        "naturalness": round(0.9 if 8 <= len(text) <= 500 else 0.4, 3),
        "guardrail_passed": passed,
        "issues": issues,
        "category": category,
    }
