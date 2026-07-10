"""Lead scoring prompt placeholder."""

LEAD_SCORE_PROMPT = "Score this lead when scoring logic is implemented."


def build_lead_score_prompt(lead_context: str) -> str:
    """Build a placeholder lead scoring prompt."""
    return f"{LEAD_SCORE_PROMPT}\n\nLead context:\n{lead_context}"
