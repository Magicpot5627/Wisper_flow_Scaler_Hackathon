"""Every fixed sentence the app speaks, in the 5 languages.
NOTE: the Hindi, Telugu, Tamil and Malayalam text was written without a native speaker; have one check it."""
from datetime import date
from decimal import Decimal

import money

LANGS = ["en-IN", "hi-IN", "te-IN", "ta-IN", "ml-IN"]

T = {
    "rupees": {"en-IN": "rupees", "hi-IN": "रुपये", "te-IN": "రూపాయలు", "ta-IN": "ரூபாய்", "ml-IN": "രൂപ"},
    "you_paid": {
        "en-IN": "You paid {amount} for {what}{shop_part}",
        "hi-IN": "आपने {shop_part}{what} के लिए {amount} दिए",
        "te-IN": "మీరు {shop_part}{what} కోసం {amount} చెల్లించారు",
        "ta-IN": "நீங்கள் {shop_part}{what} செலவுக்காக {amount} செலுத்தினீர்கள்",
        "ml-IN": "നിങ്ങൾ {shop_part}{what} ചെലവിനായി {amount} നൽകി",
    },
    "they_paid": {
        "en-IN": "{person} paid {amount} for {what}{shop_part}",
        "hi-IN": "{person} ने {shop_part}{what} के लिए {amount} दिए",
        "te-IN": "{person} {shop_part}{what} కోసం {amount} చెల్లించారు",
        "ta-IN": "{person} {shop_part}{what} செலவுக்காக {amount} செலுத்தினார்",
        "ml-IN": "{person} {shop_part}{what} ചെലവിനായി {amount} നൽകി",
    },
    "shop_part": {"en-IN": " at {shop}", "hi-IN": "{shop} पर ", "te-IN": "{shop} లో ",
                  "ta-IN": "{shop} இல் ", "ml-IN": "{shop} ൽ "},
    "they_owe": {
        "en-IN": "{person} owes you {amount}",
        "hi-IN": "{person} को आपको {amount} देने हैं",
        "te-IN": "{person} మీకు {amount} ఇవ్వాలి",
        "ta-IN": "{person} உங்களுக்கு {amount} தர வேண்டும்",
        "ml-IN": "{person} നിങ്ങൾക്ക് {amount} തരാനുണ്ട്",
    },
    "you_owe": {
        "en-IN": "You owe {person} {amount}",
        "hi-IN": "आपको {person} को {amount} देने हैं",
        "te-IN": "మీరు {person} కి {amount} ఇవ్వాలి",
        "ta-IN": "நீங்கள் {person} க்கு {amount} தர வேண்டும்",
        "ml-IN": "നിങ്ങൾ {person} ന് {amount} കൊടുക്കാനുണ്ട്",
    },
    "shall_save": {"en-IN": "Shall I save it?", "hi-IN": "क्या मैं इसे सेव करूँ?", "te-IN": "దీన్ని సేవ్ చేయమంటారా?",
                   "ta-IN": "இதை சேமிக்கட்டுமா?", "ml-IN": "ഇത് സേവ് ചെയ്യട്ടെ?"},
    "settle_they": {
        "en-IN": "{person} paid you back {amount}",
        "hi-IN": "{person} ने आपको {amount} वापस दिए",
        "te-IN": "{person} మీకు {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "{person} உங்களுக்கு {amount} திருப்பிக் கொடுத்தார்",
        "ml-IN": "{person} നിങ്ങൾക്ക് {amount} തിരികെ തന്നു",
    },
    "settle_you": {
        "en-IN": "You paid {person} back {amount}",
        "hi-IN": "आपने {person} को {amount} वापस दिए",
        "te-IN": "మీరు {person} కి {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "நீங்கள் {person} க்கு {amount} திருப்பிக் கொடுத்தீர்கள்",
        "ml-IN": "നിങ്ങൾ {person} ന് {amount} തിരികെ കൊടുത്തു",
    },
    "settle_they_for": {
        "en-IN": "{person} paid you back {amount} for {what}",
        "hi-IN": "{person} ने आपको {what} के लिए {amount} वापस दिए",
        "te-IN": "{person} మీకు {what} కోసం {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "{person} உங்களுக்கு {what} க்காக {amount} திருப்பிக் கொடுத்தார்",
        "ml-IN": "{person} നിങ്ങൾക്ക് {what} എന്നതിനായി {amount} തിരികെ തന്നു",
    },
    "settle_you_for": {
        "en-IN": "You paid {person} back {amount} for {what}",
        "hi-IN": "आपने {person} को {what} के लिए {amount} वापस दिए",
        "te-IN": "మీరు {person} కి {what} కోసం {amount} తిరిగి ఇచ్చారు",
        "ta-IN": "நீங்கள் {person} க்கு {what} க்காக {amount} திருப்பிக் கொடுத்தீர்கள்",
        "ml-IN": "നിങ്ങൾ {person} ന് {what} എന്നതിനായി {amount} തിരികെ കൊടുത്തു",
    },
    "ask_amount": {"en-IN": "How much was it?", "hi-IN": "कितने पैसे थे?", "te-IN": "ఎంత అయింది?",
                   "ta-IN": "எவ்வளவு ஆனது?", "ml-IN": "എത്ര രൂപയായി?"},
    "ask_person": {"en-IN": "Who was it with?", "hi-IN": "किसके साथ?", "te-IN": "ఎవరితో?",
                   "ta-IN": "யாருடன்?", "ml-IN": "ആരുടെ കൂടെ?"},
    "ask_direction": {
        "en-IN": "Who paid? Say 'they paid me' or 'I paid them'.",
        "hi-IN": "किसने दिए? बोलिए 'उन्होंने मुझे दिए' या 'मैंने उन्हें दिए'।",
        "te-IN": "ఎవరు ఇచ్చారు? 'వాళ్ళు నాకు ఇచ్చారు' లేదా 'నేను వాళ్ళకి ఇచ్చాను' అని చెప్పండి.",
        "ta-IN": "யார் கொடுத்தார்? 'அவர் எனக்குக் கொடுத்தார்' அல்லது 'நான் அவருக்குக் கொடுத்தேன்' என்று சொல்லுங்கள்.",
        "ml-IN": "ആരാണ് കൊടുത്തത്? 'അവർ എനിക്ക് തന്നു' അല്ലെങ്കിൽ 'ഞാൻ അവർക്ക് കൊടുത്തു' എന്ന് പറയൂ.",
    },
    "big_check": {"en-IN": "That is {amount}. Is that right?", "hi-IN": "यह {amount} है। क्या यह सही है?",
                  "te-IN": "ఇది {amount}. సరైనదేనా?", "ta-IN": "இது {amount}. சரியா?",
                  "ml-IN": "ഇത് {amount} ആണ്. ശരിയാണോ?"},
    "not_heard": {
        "en-IN": "Sorry, I could not hear that. Please try again.",
        "hi-IN": "माफ़ कीजिए, मैं सुन नहीं पाया। फिर से बोलिए।",
        "te-IN": "క్షమించండి, నాకు వినపడలేదు. మళ్ళీ చెప్పండి.",
        "ta-IN": "மன்னிக்கவும், கேட்கவில்லை. மீண்டும் சொல்லுங்கள்.",
        "ml-IN": "ക്ഷമിക്കണം, കേട്ടില്ല. ഒന്നുകൂടി പറയൂ.",
    },
    "not_understood": {
        "en-IN": "Sorry, I did not understand. Please say it again.",
        "hi-IN": "माफ़ कीजिए, मैं समझ नहीं पाया। फिर से बोलिए।",
        "te-IN": "క్షమించండి, నాకు అర్థం కాలేదు. మళ్ళీ చెప్పండి.",
        "ta-IN": "மன்னிக்கவும், புரியவில்லை. மீண்டும் சொல்லுங்கள்.",
        "ml-IN": "ക്ഷമിക്കണം, മനസ്സിലായില്ല. ഒന്നുകൂടി പറയൂ.",
    },
    "which_person": {"en-IN": "Did you mean {a} or {b}?", "hi-IN": "आपका मतलब {a} है या {b}?",
                     "te-IN": "మీ ఉద్దేశం {a} నా లేక {b} నా?", "ta-IN": "நீங்கள் சொன்னது {a} ஆ அல்லது {b} ஆ?",
                     "ml-IN": "{a} ആണോ {b} ആണോ ഉദ്ദേശിച്ചത്?"},
    "month_spent": {"en-IN": "This month you spent {amount}.", "hi-IN": "इस महीने आपने {amount} खर्च किए।",
                    "te-IN": "ఈ నెల మీరు {amount} ఖర్చు చేశారు.", "ta-IN": "இந்த மாதம் நீங்கள் {amount} செலவு செய்தீர்கள்.",
                    "ml-IN": "ഈ മാസം നിങ്ങൾ {amount} ചെലവാക്കി."},
    "month_nothing": {"en-IN": "You have not spent anything this month.", "hi-IN": "इस महीने अभी तक कोई खर्च नहीं है।",
                      "te-IN": "ఈ నెల ఇంకా ఖర్చులు లేవు.", "ta-IN": "இந்த மாதம் இன்னும் செலவு இல்லை.",
                      "ml-IN": "ഈ മാസം ഇതുവരെ ചെലവുകളില്ല."},
    "reminder_intro": {"en-IN": "It is the {day}.", "hi-IN": "आज {day} तारीख है।", "te-IN": "ఈ రోజు {day} వ తేదీ.",
                       "ta-IN": "இன்று தேதி {day}.", "ml-IN": "ഇന്ന് {day} ആം തീയതിയാണ്."},
    "help": {
        "en-IN": "You can say: I paid 200 for milk. Or ask: How much did I spend this month?",
        "hi-IN": "आप बोल सकते हैं: मैंने दूध के लिए 200 दिए। या पूछिए: इस महीने मैंने कितना खर्च किया?",
        "te-IN": "మీరు ఇలా చెప్పవచ్చు: పాల కోసం 200 చెల్లించాను. లేదా అడగండి: ఈ నెల ఎంత ఖర్చు చేశాను?",
        "ta-IN": "நீங்கள் சொல்லலாம்: பாலுக்கு 200 கொடுத்தேன். அல்லது கேளுங்கள்: இந்த மாதம் எவ்வளவு செலவு செய்தேன்?",
        "ml-IN": "നിങ്ങൾക്ക് പറയാം: പാലിന് 200 കൊടുത്തു. അല്ലെങ്കിൽ ചോദിക്കാം: ഈ മാസം എത്ര ചെലവായി?",
    },
}

CATEGORY_WORDS = {
    "food": {"en-IN": "food", "hi-IN": "खाना", "te-IN": "ఆహారం", "ta-IN": "உணவு", "ml-IN": "ഭക്ഷണം"},
    "travel": {"en-IN": "travel", "hi-IN": "सफ़र", "te-IN": "ప్రయాణం", "ta-IN": "பயணம்", "ml-IN": "യാത്ര"},
    "bills": {"en-IN": "bills", "hi-IN": "बिल", "te-IN": "బిల్లులు", "ta-IN": "பில்கள்", "ml-IN": "ബില്ലുകൾ"},
    "health": {"en-IN": "health", "hi-IN": "दवा-इलाज", "te-IN": "ఆరోగ్యం", "ta-IN": "மருத்துவம்", "ml-IN": "ആരോഗ്യം"},
    "shopping": {"en-IN": "shopping", "hi-IN": "खरीदारी", "te-IN": "షాపింగ్", "ta-IN": "ஷாப்பிங்", "ml-IN": "ഷോപ്പിംഗ്"},
    "other": {"en-IN": "other things", "hi-IN": "दूसरी चीज़ें", "te-IN": "ఇతర ఖర్చులు", "ta-IN": "மற்றவை", "ml-IN": "മറ്റുള്ളവ"},
}


def t(key: str, lang: str, **kw) -> str:
    return T[key].get(lang, T[key]["en-IN"]).format(**kw)


def format_inr(amount) -> str:
    """Indian digit grouping without the ₹ sign: 100000 -> '1,00,000', 1250.5 -> '1,250.50'."""
    q = Decimal(amount).quantize(money.CENT)
    whole, frac = divmod(abs(q), 1)
    s = str(int(whole))
    if len(s) > 3:
        head, groups = s[:-3], [s[-3:]]
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + groups)
    if frac:
        s += f".{int(frac * 100):02d}"
    return ("-" if q < 0 else "") + s


def rupees(amount, lang: str) -> str:
    return f"{format_inr(amount)} {T['rupees'][lang]}"


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def category_word(category: str, lang: str) -> str:
    return CATEGORY_WORDS.get(category, CATEGORY_WORDS["other"])[lang]


def join_sentences(parts: list[str], lang: str) -> str:
    stop = "।" if lang == "hi-IN" else "."
    return " ".join(p if p.endswith(("?", ".", "।")) else p + stop for p in parts)


def confirm_text(d: dict, lang: str) -> str:
    amount = Decimal(d["amount"])
    person = d.get("person")
    if d.get("kind") == "settlement":
        key = ("settle_they" if d.get("direction") == "they_paid_me" else "settle_you") + ("_for" if d.get("item") else "")
        return join_sentences([t(key, lang, person=person, amount=rupees(amount, lang), what=d.get("item")), t("shall_save", lang)], lang)
    what = d.get("item") or category_word(d.get("category") or "other", lang)
    shop_part = t("shop_part", lang, shop=d["shop"]) if d.get("shop") else ""
    paid_by = d.get("paid_by") or "me"
    main = t("they_paid" if person and paid_by == "them" else "you_paid", lang,
             person=person, amount=rupees(amount, lang), what=what, shop_part=shop_part)
    parts = [main]
    if person:
        share = money.my_share(amount, True, paid_by, d.get("split") or "equal")
        if paid_by == "me":
            parts.append(t("they_owe", lang, person=person, amount=rupees(amount - share, lang)))
        else:
            parts.append(t("you_owe", lang, person=person, amount=rupees(share, lang)))
    parts.append(t("shall_save", lang))
    return join_sentences(parts, lang)


def big_check_text(d: dict, lang: str) -> str:
    return t("big_check", lang, amount=rupees(Decimal(d["amount"]), lang))


def ask_text(field: str, lang: str) -> str:
    return t(f"ask_{field}", lang)


def month_sentence(total: Decimal, lang: str) -> str:
    return t("month_spent", lang, amount=rupees(total, lang)) if total > 0 else t("month_nothing", lang)


def reminder(today: date, owed: list[dict], lang: str) -> str:
    day = ordinal(today.day) if lang == "en-IN" else str(today.day)
    top = sorted(owed, key=lambda b: b["balance"])[:3]  # biggest debt first
    return join_sentences([t("reminder_intro", lang, day=day)] +
                          [t("you_owe", lang, person=b["name"], amount=rupees(-b["balance"], lang)) for b in top], lang)


# Kannada: first draft by Gemini, reviewed by Claude; still needs a native speaker's check.
KN_T = {
    "rupees": "ರೂಪಾಯಿ",
    "you_paid": "ನೀವು {shop_part}{what} ಖರ್ಚಿಗೆ {amount} ಕೊಟ್ಟಿರಿ",
    "they_paid": "{person} {shop_part}{what} ಖರ್ಚಿಗೆ {amount} ಕೊಟ್ಟರು",
    "shop_part": "{shop} ನಲ್ಲಿ ",
    "they_owe": "{person} ನಿಮಗೆ {amount} ಕೊಡಬೇಕು",
    "you_owe": "ನೀವು {person} ಅವರಿಗೆ {amount} ಕೊಡಬೇಕು",
    "shall_save": "ಇದನ್ನು ಸೇವ್ ಮಾಡಲಾ?",
    "settle_they": "{person} ನಿಮಗೆ {amount} ವಾಪಸ್ ಕೊಟ್ಟರು",
    "settle_you": "ನೀವು {person} ಅವರಿಗೆ {amount} ವಾಪಸ್ ಕೊಟ್ಟಿರಿ",
    "settle_they_for": "{person} ನಿಮಗೆ {what} ಖರ್ಚಿಗೆ {amount} ವಾಪಸ್ ಕೊಟ್ಟರು",
    "settle_you_for": "ನೀವು {person} ಅವರಿಗೆ {what} ಖರ್ಚಿಗೆ {amount} ವಾಪಸ್ ಕೊಟ್ಟಿರಿ",
    "ask_amount": "ಎಷ್ಟು ರೂಪಾಯಿ ಆಯ್ತು?",
    "ask_person": "ಯಾರ ಜೊತೆ?",
    "ask_direction": "ಯಾರು ಕೊಟ್ಟಿದ್ದು? 'ಅವರು ನನಗೆ ಕೊಟ್ಟರು' ಅಥವಾ 'ನಾನು ಅವರಿಗೆ ಕೊಟ್ಟೆ' ಎಂದು ಹೇಳಿ.",
    "big_check": "ಇದು {amount}. ಸರಿಯಾಗಿದೆಯಾ?",
    "not_heard": "ಕ್ಷಮಿಸಿ, ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.",
    "not_understood": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ.",
    "which_person": "ನೀವು ಹೇಳಿದ್ದು {a} ಅವರಾ ಅಥವಾ {b} ಅವರಾ?",
    "month_spent": "ಈ ತಿಂಗಳು ನೀವು {amount} ಖರ್ಚು ಮಾಡಿದ್ದೀರಿ.",
    "month_nothing": "ಈ ತಿಂಗಳು ಯಾವುದೇ ಖರ್ಚು ಆಗಿಲ್ಲ.",
    "reminder_intro": "ಇಂದು {day} ನೇ ತಾರೀಕು.",
    "help": "ನೀವು ಹೀಗೆ ಹೇಳಬಹುದು: ಹಾಲಿಗೆ 200 ಕೊಟ್ಟೆ. ಅಥವಾ ಹೀಗೆ ಕೇಳಬಹುದು: ಈ ತಿಂಗಳು ಎಷ್ಟು ಖರ್ಚಾಯಿತು?"
}
KN_CATEGORY_WORDS = {
    "food": "ಆಹಾರ",
    "travel": "ಪ್ರಯಾಣ",
    "bills": "ಬಿಲ್‌ಗಳು",
    "health": "ಆರೋಗ್ಯ",
    "shopping": "ಶಾಪಿಂಗ್",
    "other": "ಇತರವು"
}
for _key, _text in KN_T.items():
    T[_key]["kn-IN"] = _text
for _key, _text in KN_CATEGORY_WORDS.items():
    CATEGORY_WORDS[_key]["kn-IN"] = _text
