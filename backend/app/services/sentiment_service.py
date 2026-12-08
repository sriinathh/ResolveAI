from enum import Enum

class Sentiment(str, Enum):
    positive="Positive"
    neutral="Neutral"
    negative="Negative"
    frustrated="Frustrated"

SERIOUS_FRUSTRATION_TERMS=("furious","extremely frustrated","unacceptable","this is ridiculous","worst support","angry","report you","legal action")

def is_seriously_frustrated(text: str) -> bool:
    lowered=text.casefold()
    return any(term in lowered for term in SERIOUS_FRUSTRATION_TERMS)
