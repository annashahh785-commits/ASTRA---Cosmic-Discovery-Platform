import re


_GREETING = re.compile(
    r"^(?:hi|hello|hey|hiya|good morning|good afternoon|good evening|"
    r"assalam(?:u)? alaikum|salam)(?:\s+(?:astra|there|everyone))?[!.\s]*$",
    re.IGNORECASE,
)
_THANKS = re.compile(
    r"^(?:thanks?|thank you|thx|many thanks)(?:\s+(?:astra|a lot|so much))?[!.\s]*$",
    re.IGNORECASE,
)
_FAREWELL = re.compile(
    r"^(?:bye|goodbye|see you|see ya|take care)(?:\s+astra)?[!.\s]*$",
    re.IGNORECASE,
)
_CAPABILITIES = re.compile(
    r"^(?:what can you do|how can you help|what are your capabilities|"
    r"who are you|what is astra)[?.!\s]*$",
    re.IGNORECASE,
)
_ASTROLOGY = re.compile(
    r"\b(astrology|horoscope|zodiac|birth chart|natal chart)\b",
    re.IGNORECASE,
)


def classify_conversation_intent(message: str) -> str:
    """Recognize conversation and excluded astrology topics before retrieval."""
    text = re.sub(r"\s+", " ", (message or "").strip())
    if _GREETING.fullmatch(text):
        return "greeting"
    if _THANKS.fullmatch(text):
        return "thanks"
    if _FAREWELL.fullmatch(text):
        return "farewell"
    if _CAPABILITIES.fullmatch(text):
        return "capabilities"
    if _ASTROLOGY.search(text):
        return "out_of_scope"
    return "astronomy"


def conversational_response(intent: str) -> str:
    responses = {
        "greeting": (
            "Hello! I'm ASTRA, your space and astronomy research assistant. "
            "What would you like to explore today — planets, stars, galaxies, "
            "black holes, cosmology, or something else in the universe?"
        ),
        "thanks": "You're welcome! I'm here whenever you want to explore another space or astronomy question.",
        "farewell": "Goodbye! Keep exploring the universe — I'll be here when you're ready for your next question.",
        "out_of_scope": (
            "ASTRA focuses on evidence-based astronomy, astrophysics, cosmology, "
            "planetary science, and space exploration. Astrology is outside this "
            "project's scope, so I cannot provide horoscope or zodiac readings. "
            "You can ask me about the scientific study of stars, planets, or the cosmos."
        ),
        "capabilities": (
            "I'm ASTRA, a space and astronomy research assistant. I can explain "
            "astronomy and astrophysics, explore scientific concepts, help compare "
            "theories, and bring in relevant research papers and public-web results. "
            "I'll distinguish established science from hypotheses and tell you when "
            "evidence is limited."
        ),
    }
    return responses[intent]
