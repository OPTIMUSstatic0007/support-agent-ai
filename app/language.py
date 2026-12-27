import re
from typing import Literal

Language = Literal["en", "hi", "hinglish"]

HINGLISH = set(
    "hai hain ho hu hun hoon ka ke ki ko kya kyu kyun kab kaha kahan kaise kaisa kitna kitne kitni kaun kaunsa kaunsi "
    "konsa konsi nahi nahin nhi mein mera meri mere mujhe hum aap apka aapka tum chahiye chaiye karna karwana karwani "
    "karo karte karta krna sakta sakte sakti milega milegi milta milti bhi aur lekin abhi kal aaj parso subah shaam "
    "batao bataiye bata dard daant paisa paise lagega lagta wala wali accha theek thik haan namaste bhai kuch koi "
    "raha rahi rahe tha thi wapas mangwana bhejo dikhao dedo khana karwa hota hoti jaldi kharab chahte".split()
)
# Hindi words that are also English words don't count on their own.
WEAK = {"ho", "hum", "main", "the", "me", "se", "to", "ki", "ka"}


def detect_language(text: str, previous: Language | None = None) -> Language:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    words = re.findall(r"[a-z]+", text.lower())
    if any(w in HINGLISH and w not in WEAK for w in words):
        return "hinglish"
    # A name, number or "ok" says nothing about the language, so keep the one in use.
    if previous and len(words) <= 3:
        return previous
    return "en"
