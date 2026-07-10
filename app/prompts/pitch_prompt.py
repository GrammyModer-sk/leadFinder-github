"""Outreach pitch prompt placeholder."""

PITCH_PROMPT = "Generate an outreach pitch when message logic is implemented."


def build_pitch_prompt(lead_context: str) -> str:
    """Build a placeholder outreach prompt."""
    return f"{PITCH_PROMPT}\n\nLead context:\n{lead_context}"
