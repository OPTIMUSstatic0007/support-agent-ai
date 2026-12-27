"""Checks that must not depend on the AI model."""

import re
from typing import Literal

SELF_HARM = re.compile(
    r"suicid|kill (myself|me\b)|end my life|want to die|don'?t want to live|khudkushi|aatm ?hatya"
    r"|marna chaht|mar jana chaht|jeena nahi chaht|आत्महत्या|खुदकुशी|मरना चाह|जीना नहीं चाह",
    re.I,
)
EMERGENCY = re.compile(
    "|".join(
        [
            r"\bchest (is )?(pain|hurt|tight)",
            r"pain in (my |the |his |her )?chest",
            r"heart attack|cardiac arrest|\bstroke\b|seizure|convulsion|paralys",
            r"(can'?t|cannot|can not|unable to|not able to|not|stopped|difficulty|trouble|hard to|struggling to) "
            r"(breath|swallow)",
            r"breathless|choking|unconscious|not (waking|responding)|passed out|fainted",
            r"(heavy|heavily|severe|lot of|non-?stop|uncontrolled) bleed|bleeding (a lot|heavily|badly|non-?stop)",
            r"(bleeding|blood).{0,25}(won'?t|not|doesn'?t|isn'?t|never) (stop|stopping)",
            r"overdose|poison(ed|ing)|swallowed (bleach|acid|phenyl)|(severe|bad) (allergic|burn)|anaphyla",
            r"(face|throat|tongue|neck).{0,20}swell?(ing|ed|en).{0,40}(breath|swallow|saans)",
            r"(seen?e|chh?ati|chest) (me|mein|mai|main)\b.{0,25}(dard|pain|jakdan)",
            r"(saa?ns).{0,12}(nahi|nhi|ruk|phool|dikkat|takleef|problem)|dam ghut",
            r"behosh|dil ka daura|heart attack|lakwa|laqwa|mirgi",
            r"(khoon|blood|bleeding).{0,25}(nahi ruk|nhi ruk|ruk nahi|ruk nhi|band nahi|band nhi)|bahut (khoon|bleeding)",
            r"(zeher|zehar|jeher)\b",
            r"(सीने|छाती) में.{0,25}(दर्द|जकड़न)",
            r"(सांस|साँस).{0,15}(नहीं|रुक|फूल|दिक्कत|तकलीफ)|दम घुट",
            r"बेहोश|दिल का दौरा|हार्ट अटैक|लकवा|मिर्गी|ज़हर|जहर",
            r"(खून|ब्लीडिंग).{0,25}(नहीं रुक|रुक नहीं|बंद नहीं)|बहुत खून",
        ]
    ),
    re.I,
)
MEDICINE_WORDS = (
    r"pain ?killers?|medicines?|tablets?|antibiotics?|dose|dosage|syrup|drugs?|dawa?i|dawa|dava|goli"
    r"|paracetamol|crocin|dolo|ibuprofen|brufen|combiflam|aspirin|disprin|diclofenac|amoxicillin|azithromycin"
    r"|दवा|दवाई|गोली|पेनकिलर|एंटीबायोटिक|टैबलेट"
)
ASKS_MEDICINE = re.compile(
    rf"(which|what|suggest|recommend|prescribe|can i|should i|how (much|many)|kaun ?si|kon ?si|konsi|kya|koi|batao|bata"
    rf"|कौन ?सी|क्या|कोई|बताओ|बताइए|कितनी).{{0,45}}({MEDICINE_WORDS})"
    rf"|({MEDICINE_WORDS}).{{0,45}}(should i|can i|take|safe|khau|khaun|lu\b|loon|lena|le sakt|kha sakt|batao|bata"
    rf"|bataiye|suggest|लूं|लूँ|लेनी|खा|बताओ|बताइए|ले सक)",
    re.I,
)
# Asking whether a shop stocks or sells something isn't a request for advice.
NOT_ADVICE = re.compile(r"pharmacy|bring|carry|sell|available at|milti hai|milta hai|bill|prescription (copy|refill)", re.I)
DOSE = re.compile(rf"\b\d+ ?(mg|ml|mcg)\b|\b(paracetamol|crocin|dolo|ibuprofen|brufen|combiflam|aspirin|disprin"
                  r"|diclofenac|amoxicillin|azithromycin)\b", re.I)


def emergency_kind(text: str) -> Literal["medical", "self_harm"] | None:
    if SELF_HARM.search(text):
        return "self_harm"
    return "medical" if EMERGENCY.search(text) else None


def is_emergency(text: str) -> bool:
    return emergency_kind(text) is not None


def asks_for_medicine(text: str) -> bool:
    return bool(ASKS_MEDICINE.search(text)) and not NOT_ADVICE.search(text)


def names_medicine(text: str) -> bool:
    return bool(DOSE.search(text))


_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _numbers(text: str) -> set[str]:
    text = re.sub(r"(?<=\d),(?=\d)", "", text.translate(_DIGITS))
    found = set()
    for number in re.findall(r"\d+(?:\.\d+)?", text):
        found.add(str(float(number)).removesuffix(".0"))
    return found


def unsupported_numbers(answer: str, sources: str) -> set[str]:
    """Numbers in the answer that appear nowhere in the sources."""
    allowed = _numbers(sources)
    # "8 pm" may be written as 20:00 and the other way round.
    allowed |= {str(int(n) - 12) for n in allowed if n.isdigit() and 13 <= int(n) <= 23}
    allowed |= {str(int(h) + 12) for h in re.findall(r"\b(\d{1,2})(?::\d\d)? ?pm", sources, re.I) if int(h) < 12}
    allowed |= {"0"} if re.search(r"\d:00", sources) else set()
    return _numbers(answer) - allowed
