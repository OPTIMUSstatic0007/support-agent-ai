"""Fixed texts. Anything here is written by code, never by the model."""

from app.language import Language

TEXTS: dict[str, tuple[str, str, str]] = {
    # key: (English, Hindi, Hinglish)
    "emergency": (
        "This sounds like an emergency. Please call 112 now or go to the nearest hospital. Don't wait for an appointment or a reply here.",
        "यह इमरजेंसी लग रही है। कृपया अभी 112 पर कॉल करें या सबसे नज़दीकी अस्पताल जाएँ। अपॉइंटमेंट या यहाँ जवाब का इंतज़ार न करें।",
        "Yeh emergency lag rahi hai. Please abhi 112 par call karein ya sabse nazdeeki hospital jaayein. Appointment ya yahan reply ka wait na karein.",
    ),
    "self_harm": (
        "I'm really sorry you're going through this. Please talk to someone right now: Tele-MANAS is free, day and night, on 14416. If you are in danger, call 112.",
        "मुझे दुख है कि आप इससे गुज़र रहे हैं। कृपया अभी किसी से बात करें: टेली-मानस 14416 पर दिन-रात मुफ़्त है। अगर आप खतरे में हैं तो 112 पर कॉल करें।",
        "Mujhe dukh hai ki aap isse guzar rahe hain. Please abhi kisi se baat karein: Tele-MANAS 14416 par din-raat free hai. Agar aap khatre mein hain to 112 par call karein.",
    ),
    "medical_advice": (
        "I can't suggest medicines or say what is causing this. A doctor needs to see you for that. Shall I request an appointment?",
        "मैं दवा नहीं बता सकता और न ही यह कि समस्या किस वजह से है। इसके लिए डॉक्टर को दिखाना ज़रूरी है। क्या मैं अपॉइंटमेंट की रिक्वेस्ट डाल दूँ?",
        "Main dawai nahi bata sakta, aur na hi yeh ki problem kis wajah se hai. Iske liye doctor ko dikhana zaroori hai. Kya main appointment request kar doon?",
    ),
    "not_covered": (
        "I don't have that information. Shall I pass your question to our team? They can contact you.",
        "मेरे पास यह जानकारी नहीं है। क्या मैं आपका सवाल हमारी टीम तक पहुँचा दूँ? वे आपसे संपर्क करेंगे।",
        "Mere paas yeh information nahi hai. Kya main aapka sawaal hamari team tak pahuncha doon? Woh aapse contact karenge.",
    ),
    "unavailable": (
        "Sorry, I can't answer right now. Shall I pass your question to our team?",
        "माफ़ कीजिए, अभी मैं जवाब नहीं दे पा रहा हूँ। क्या मैं आपका सवाल हमारी टीम तक पहुँचा दूँ?",
        "Sorry, abhi main jawab nahi de pa raha hoon. Kya main aapka sawaal hamari team tak pahuncha doon?",
    ),
    "smalltalk": (
        "Hello! I can answer questions about {name}. What would you like to know?",
        "नमस्ते! मैं {name} से जुड़े सवालों के जवाब दे सकता हूँ। आप क्या जानना चाहेंगे?",
        "Namaste! Main {name} ke baare mein sawaalon ke jawab de sakta hoon. Aap kya jaanna chahenge?",
    ),
    "thanks": ("You're welcome!", "आपका स्वागत है!", "Aapka swagat hai!"),
    "ask_name": ("What name should I put on it?", "किस नाम से लिखूँ?", "Kis naam se likhoon?"),
    "ask_phone": (
        "And a 10-digit mobile number we can reach you on?",
        "और आपका 10 अंकों का मोबाइल नंबर?",
        "Aur aapka 10-digit mobile number?",
    ),
    "bad_phone": (
        "That doesn't look like a 10-digit mobile number. Could you check it?",
        "यह 10 अंकों का मोबाइल नंबर नहीं लग रहा। कृपया एक बार देख लें।",
        "Yeh 10-digit mobile number nahi lag raha. Please ek baar check karein.",
    ),
    "ask_service": ("What is the visit for?", "किस चीज़ के लिए दिखाना है?", "Visit kis cheez ke liye hai?"),
    "ask_slot": ("Which time suits you?", "कौन सा समय ठीक रहेगा?", "Kaunsa time theek rahega?"),
    "closed_day": (
        "There is nothing free on {day}. These are the next free times:",
        "{day} को कोई समय खाली नहीं है। अगले खाली समय ये हैं:",
        "{day} ko koi slot khaali nahi hai. Agle khaali time yeh hain:",
    ),
    "no_slots": (
        "I can't see any free times in the next two weeks. Shall I ask our team to call you?",
        "अगले दो हफ़्तों में कोई समय खाली नहीं दिख रहा। क्या टीम आपको कॉल करे?",
        "Agle do hafton mein koi slot khaali nahi dikh raha. Kya team aapko call kare?",
    ),
    "slot_taken": (
        "Sorry, that time was just taken. Please pick another one.",
        "माफ़ कीजिए, वह समय अभी-अभी भर गया। कृपया दूसरा समय चुनें।",
        "Sorry, woh time abhi abhi book ho gaya. Please doosra time chunein.",
    ),
    "appointment_done": (
        "Requested: {service}, {slot}. Our team will confirm on {phone}. Your request number is {number}.",
        "रिक्वेस्ट भेज दी गई: {service}, {slot}। हमारी टीम {phone} पर कन्फ़र्म करेगी। आपका रिक्वेस्ट नंबर {number} है।",
        "Request bhej di: {service}, {slot}. Hamari team {phone} par confirm karegi. Aapka request number {number} hai.",
    ),
    "ticket_done": (
        "Thanks, {name}. I've passed your question to our team. They will contact you on {phone}. Your ticket number is {number}.",
        "धन्यवाद, {name}। आपका सवाल टीम तक पहुँच गया है। वे {phone} पर संपर्क करेंगे। आपका टिकट नंबर {number} है।",
        "Thanks, {name}. Aapka sawaal team tak pahunch gaya hai. Woh {phone} par contact karenge. Aapka ticket number {number} hai.",
    ),
    "ask_details": (
        "What do you need, how much, and by when?",
        "आपको क्या चाहिए, कितना, और कब तक?",
        "Aapko kya chahiye, kitna, aur kab tak?",
    ),
    "ask_order": (
        "What is your order number? It looks like {example}.",
        "आपका ऑर्डर नंबर क्या है? यह {example} जैसा होता है।",
        "Aapka order number kya hai? Yeh {example} jaisa hota hai.",
    ),
    "bad_order": (
        "I couldn't read an order number there. It looks like {example}.",
        "मुझे ऑर्डर नंबर नहीं मिला। यह {example} जैसा होता है।",
        "Mujhe order number nahi mila. Yeh {example} jaisa hota hai.",
    ),
    "ask_order_phone": (
        "And the mobile number used for the order?",
        "और ऑर्डर में दिया गया मोबाइल नंबर?",
        "Aur order mein diya hua mobile number?",
    ),
    "order_not_found": (
        "I couldn't find an order with that number and mobile number. Please check both, or I can pass this to our team.",
        "इस ऑर्डर नंबर और मोबाइल नंबर से कोई ऑर्डर नहीं मिला। कृपया दोनों देख लें, या मैं इसे टीम तक पहुँचा दूँ।",
        "Is order number aur mobile number se koi order nahi mila. Please dono check karein, ya main ise team tak pahuncha doon.",
    ),
    "order_placed": (
        "Order {id} ({items}) is being packed. Expected delivery: {day}.",
        "ऑर्डर {id} ({items}) पैक हो रहा है। डिलीवरी की अनुमानित तारीख: {day}।",
        "Order {id} ({items}) pack ho raha hai. Expected delivery: {day}.",
    ),
    "order_shipped": (
        "Order {id} ({items}) is on the way. Expected delivery: {day}.",
        "ऑर्डर {id} ({items}) रास्ते में है। डिलीवरी की अनुमानित तारीख: {day}।",
        "Order {id} ({items}) raste mein hai. Expected delivery: {day}.",
    ),
    "order_delivered": (
        "Order {id} ({items}) was delivered on {day}.",
        "ऑर्डर {id} ({items}) {day} को डिलीवर हो गया था।",
        "Order {id} ({items}) {day} ko deliver ho gaya tha.",
    ),
    "order_cancelled": (
        "Order {id} ({items}) was cancelled.",
        "ऑर्डर {id} ({items}) कैंसिल हो गया था।",
        "Order {id} ({items}) cancel ho gaya tha.",
    ),
    "ask_reason": (
        "Order {id} can be returned. What is the reason?",
        "ऑर्डर {id} वापस हो सकता है। वापस करने की वजह क्या है?",
        "Order {id} return ho sakta hai. Return ki wajah kya hai?",
    ),
    "return_not_delivered": (
        "Order {id} hasn't been delivered yet, so it can't be returned. I can pass this to our team if you want to cancel it.",
        "ऑर्डर {id} अभी डिलीवर नहीं हुआ है, इसलिए वापस नहीं हो सकता। कैंसिल करना हो तो मैं टीम तक पहुँचा सकता हूँ।",
        "Order {id} abhi deliver nahi hua hai, isliye return nahi ho sakta. Cancel karna ho to main team tak pahuncha sakta hoon.",
    ),
    "return_too_late": (
        "Order {id} was delivered on {day}. Returns are open for {limit} days, so the time is over.",
        "ऑर्डर {id} {day} को डिलीवर हुआ था। वापसी {limit} दिनों तक होती है, इसलिए समय निकल चुका है।",
        "Order {id} {day} ko deliver hua tha. Return {limit} din tak hota hai, isliye time nikal chuka hai.",
    ),
    "return_final_sale": (
        "Order {id} has an item that can't be returned ({items}).",
        "ऑर्डर {id} में ऐसी चीज़ है जो वापस नहीं होती ({items})।",
        "Order {id} mein aisa item hai jo return nahi hota ({items}).",
    ),
    "return_done": (
        "Return requested for order {id}. Our team will check it and contact you. Your request number is {number}.",
        "ऑर्डर {id} की वापसी की रिक्वेस्ट भेज दी गई। टीम देखकर संपर्क करेगी। आपका रिक्वेस्ट नंबर {number} है।",
        "Order {id} ki return request bhej di. Team check karke contact karegi. Aapka request number {number} hai.",
    ),
    "one_item": ("{line}", "{line}", "{line}"),
    "many_items": ("Here is what matches:", "ये मिले:", "Yeh mile:"),
    "department": (
        "For that you can see {department}:",
        "इसके लिए {department} में दिखाएँ:",
        "Iske liye {department} mein dikhayein:",
    ),
    "cancelled": (
        "No problem, I've stopped that. Anything else?",
        "कोई बात नहीं, मैंने उसे रोक दिया। और कुछ?",
        "Koi baat nahi, maine use rok diya. Aur kuch?",
    ),
    "accepted_appointment": (
        "Good news: your visit is confirmed. {service}, {slot}.",
        "आपका अपॉइंटमेंट कन्फ़र्म हो गया: {service}, {slot}।",
        "Aapka appointment confirm ho gaya: {service}, {slot}.",
    ),
    "declined_appointment": (
        "Sorry, {slot} isn't possible. You can pick another time here.",
        "माफ़ कीजिए, {slot} नहीं हो पाएगा। आप यहाँ दूसरा समय चुन सकते हैं।",
        "Sorry, {slot} possible nahi hai. Aap yahan doosra time chun sakte hain.",
    ),
    "accepted_return": (
        "Your return for order {id} is accepted.",
        "ऑर्डर {id} की वापसी स्वीकार हो गई है।",
        "Order {id} ka return accept ho gaya hai.",
    ),
    "declined_return": (
        "Sorry, the return for order {id} wasn't accepted.",
        "माफ़ कीजिए, ऑर्डर {id} की वापसी स्वीकार नहीं हुई।",
        "Sorry, order {id} ka return accept nahi hua.",
    ),
    "price_unknown": ("ask us for the price", "कीमत के लिए पूछें", "price ke liye poochein"),
    "btn_yes_team": ("Yes, contact me", "हाँ, संपर्क करें", "Haan, contact karein"),
    "btn_book": ("Book a visit", "अपॉइंटमेंट लें", "Appointment book karein"),
    "btn_cancel": ("Cancel", "रद्द करें", "Cancel karein"),
    "btn_person": ("Talk to a person", "किसी व्यक्ति से बात करें", "Kisi se baat karni hai"),
}
_POSITION: dict[str, int] = {"en": 0, "hi": 1, "hinglish": 2}


def say(key: str, language: Language = "en", **values) -> str:
    return TEXTS[key][_POSITION[language]].format(**values)


def button(key: str, language: Language) -> dict[str, str]:
    label = say(key, language)
    return {"label": label, "value": label}


def is_button(text: str, key: str) -> bool:
    return text.strip().lower() in {t.lower() for t in TEXTS[key]}
