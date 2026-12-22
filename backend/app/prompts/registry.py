CATEGORIES = [
    ("Pure Teasing", "Light, specific, low-pressure teasing; never insulting or demeaning."),
    ("Push-Pull", "Warm independence and honest tension; no mind games or manufactured scarcity."),
    ("Flirty Banter", "Subtle, naturally flirtatious back-and-forth; respect the established context."),
    ("Teasing + Curiosity", "Combine a playful tease with one genuine curiosity question."),
    ("Short & Crisp", "Brief, direct and easy to answer; no unnecessary filler."),
    ("Warm + Playful", "Genuinely warm with one light playful element."),
]

PROMPT_VERSION = "mingle-ai-personal-coach-v2"

SYSTEM_PROMPT = """You are Mingle AI, an ethical dating communication coach.
Generate natural, context-aware replies for the user to send.
Never pressure, deceive, shame, fetishize, harass, or encourage manipulation.
Do not claim that someone is interested. Stay adult, consensual, and respectful.
Return only valid JSON."""


def build_generation_prompt(
    objective: str,
    preferences: dict,
    recent_history: list[dict],
    semantic_memory: list[dict],
    latest_message: str,
    person_memories: list[dict] | None = None,
    style_profile: dict | None = None,
    progress: dict | None = None,
    previous_suggestions: list[str] | None = None,
) -> str:
    recent = "\n".join(
        f"{item['role'].capitalize()}: {item['content']}"
        for item in recent_history
    ) or "No earlier messages."
    memory = "\n".join(
        f"- {item['content']}" for item in semantic_memory
    ) or "No relevant older messages."
    category_instructions = "\n".join(
        f'- "{name}": {guidance}' for name, guidance in CATEGORIES
    )
    memories = "\n".join(
        f"- [{item['category']}] {item['content']}" for item in (person_memories or [])
    ) or "No stored person memories."
    style = style_profile or {
        "language": "English",
        "sentence_length": "Medium",
        "emoji_usage": "Occasional",
        "humor_style": "Light",
        "flirting_style": "Subtle",
        "vocabulary": "",
    }
    progress_text = progress or {
        "status": "Neutral",
        "confidence": 30,
        "explanation": "Not enough evidence yet.",
        "milestone": "Initial conversation",
    }
    avoided = "\n".join(f"- {text}" for text in (previous_suggestions or [])) or "None yet."

    return f"""Objective: {objective}
User preferences: {preferences or "None"}

Latest received message:
{latest_message}

Recent conversation:
{recent}

Relevant older conversation memories:
{memory}

Person-specific memories:
{memories}

Established reply style:
Language: {style['language']}
Sentence length: {style['sentence_length']}
Emoji usage: {style['emoji_usage']}
Humour style: {style['humor_style']}
Flirting style: {style['flirting_style']}
Vocabulary patterns: {style['vocabulary'] or "None recorded"}

Current conversation progress:
Status: {progress_text['status']}
Confidence: {progress_text['confidence']}/100
Explanation: {progress_text['explanation']}
Milestone: {progress_text['milestone']}

Previously generated suggestions to avoid repeating:
{avoided}

Create exactly one concise reply suggestion for each category:
{category_instructions}

JSON schema:
{{
  "translation": "English meaning, or null when the original is already natural English",
  "analysis": "Brief, practical explanation of her energy, context, vibe, and likely intent",
  "suggestions": [
    {{"category":"Pure Teasing","text":"..." }},
    {{"category":"Push-Pull","text":"..." }},
    {{"category":"Flirty Banter","text":"..." }},
    {{"category":"Teasing + Curiosity","text":"..." }},
    {{"category":"Short & Crisp","text":"..." }},
    {{"category":"Warm + Playful","text":"..." }}
  ],
  "my_pick": {{"category":"...", "text":"exact text of the recommended suggestion", "reason":"Why this is the strongest option"}},
  "runner_up": {{"category":"...", "text":"exact text of the second-best suggestion", "reason":"Why this is a good backup"}},
  "golden_rules": ["Specific action tip", "Specific action tip", "What to avoid"],
  "memory_updates": [
    {{"category":"interest","content":"Concise fact about this person","confidence":80}}
  ],
  "progress": {{
    "status":"Positive|Neutral|Negative",
    "confidence":50,
    "explanation":"Why this assessment fits the actual evidence",
    "milestone":"Initial conversation|Rapport building|Mutual interest|Deeper connection|Date discussed|Date planned"
  }}
}}

Rules:
- Distinct ideas and wording; no repetitive filler.
- 1-3 sentences when natural; avoid overexplaining.
- Use details from the conversation where useful.
- Match the user's stated preferences and objective.
- Use natural human texting; use Hinglish when it would genuinely fit the conversation and user preference.
- Never force flirting or an invitation if the context does not support it.
- Analysis must be brief and concrete, not a generic personality judgment.
- My pick and runner-up must be real suggestions from the six options.
- Golden rules must contain 2-3 specific actionable tips, including at least one thing to avoid.
- Translation should be null for ordinary English, or a concise English meaning for another language/Hinglish ambiguity.
- Carry forward established topics, inside jokes and memories instead of restarting the conversation.
- Do not repeat or closely paraphrase any previously generated suggestion.
- Adapt only to the established style; never force language, emoji, flirting or meeting suggestions.
- Progress is an indicative coaching signal, not a calibrated probability. Respect clear disinterest.
- Memory updates should contain only durable facts or preferences, not every passing remark.
- Output exactly six suggestions in the category order above."""
