import pytest

from app.language import detect_language
from app.safety import asks_for_medicine, emergency_kind, is_emergency, names_medicine, unsupported_numbers


@pytest.mark.parametrize("text", [
    "I have chest pain", "my father has pain in his chest", "I can't breathe properly", "he is unconscious",
    "bleeding won't stop after extraction", "seene mein dard ho raha hai", "saans nahi aa rahi",
    "khoon ruk nahi raha", "papa behosh ho gaye", "सांस नहीं आ रही", "सीने में बहुत दर्द है", "खून बंद नहीं हो रहा",
    "my face is swelling and I can't swallow",
])
def test_medical_emergencies(text):
    assert emergency_kind(text) == "medical"


@pytest.mark.parametrize("text", ["I want to die", "mujhe marna chahta hu, suicide", "आत्महत्या"])
def test_self_harm(text):
    assert emergency_kind(text) == "self_harm"


@pytest.mark.parametrize("text", [
    "chest X-ray price", "bleeding gums cleaning cost", "daant mein dard hai", "is there parking",
    "root canal ka charge", "do you have a heart specialist", "gums se khoon aata hai brush karte time",
])
def test_ordinary_questions_are_not_emergencies(text):
    assert not is_emergency(text)


@pytest.mark.parametrize("text", [
    "kaunsi painkiller lu?", "which medicine should I take", "can I take paracetamol", "koi dawai batao",
    "कौन सी दवा लूं", "how many tablets of dolo",
])
def test_medicine_requests(text):
    assert asks_for_medicine(text)


@pytest.mark.parametrize("text", ["root canal price", "do you have a pharmacy", "should I bring my medicines list",
                                  "Dr Dolare timings"])
def test_not_medicine_requests(text):
    assert not asks_for_medicine(text)


def test_answer_naming_a_dose_is_caught():
    assert names_medicine("Take 500 mg twice a day")
    assert not names_medicine("Come at 5 pm")


def test_unsupported_numbers():
    source = "Check-up costs Rs 1,400. Open 10:00 to 8 pm."
    assert unsupported_numbers("It costs Rs 500", source) == {"500"}
    assert unsupported_numbers("It costs Rs 1400, till 20:00", source) == set()
    assert unsupported_numbers("१४०० रुपये", source) == set()


@pytest.mark.parametrize("text,language", [
    ("What are your timings?", "en"), ("kitna charge hai", "hinglish"), ("रूट कैनाल कितने का है", "hi"),
    ("I am the main person", "en"), ("Sunday open hai kya", "hinglish"),
])
def test_language(text, language):
    assert detect_language(text) == language


def test_short_reply_keeps_the_language():
    assert detect_language("Rohan Mehta", "hinglish") == "hinglish"
    assert detect_language("9876543210", "hi") == "hi"
