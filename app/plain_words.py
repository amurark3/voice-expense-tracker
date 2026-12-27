"""Words that name nothing: they point to an entry or ask for something. A message of only these can only point.

A word that is missing here costs one check or one question. A word that does not belong here could cost a wrong save, so
"first", "all" and "every" are left out on purpose, and so is every word that is also the name of something people pay
for: "kar" is a tax, "kadha" a drink, "nai" a barber and "vali" an earring."""
import re

from app.number_words import number_words
from app.speech import NOT_WORDS, in_order, is_day, is_money

_LATIN = """
last latest recent previous one that this it its entry entries expense item the a an of for from i my me just now was is were be
wrong delete remove erase cancel correct make please pls undo out list added add should to s day before
pichla pichhla pichli pichhli pichle pichhle aakhri aakhiri akhri akhiri wala wali wale waala waali vala vale walla
wo woh vo voh ye yeh us is usko isko use ise uska uski iska iski kharcha kharch kharche ko ka ki ke se me mein hata hatao hataao
hatado hatana hatado do de dijiye dijie mitao mitado nikal nikalo nikaal nikaalo delit karo kardo karna karke
tha thi the hai galat ji kripya
"""
_NATIVE = """
पिछला पिछली पिछले आखिरी आख़िरी अंतिम वाला वाली वाले वो वह ये यह उस इस उसे इसे उसको इसको उसका इसका एंट्री एन्ट्री खर्च खर्चा ख़र्चा खर्चे को का
की के से में हटा हटाओ हटाना हटाइए दो दे दीजिए मिटा मिटाओ मिटाना निकाल निकालो डिलीट रिमूव करो करना कीजिए था थी थे है गलत ग़लत जी कृपया
शेवटचा शेवटची शेवटचे शेवटच्या तो ती ते हा ही हे काढ काढून टाक होता होती होते चुकीचा चुकीची चुकीचे आहे नोंद
শেষ শেষের শেষেরটা শেষটা ওটা এটা ওই এই সেটা সেই খরচ খরচটা খরচা এন্ট্রি এন্ট্রিটা মুছে মুছুন মোছো ফেলো দাও দিন দে বাদ সরাও সরিয়ে ডিলিট করো করুন
ছিল ভুল আছে হবে টা
கடைசி கடைசியை கடைசியாக அது இது அதை இதை அந்த இந்த செலவு செலவை என்ட்ரி என்ட்ரியை நீக்கு நீக்குங்க நீக்குங்கள் நீக்கவும் நீக்கிடு
நீக்கிவிடு அழி அழிக்கவும் எடு எடுத்துடு டெலீட் பண்ணு பண்ணுங்க செய் தப்பு தவறு ஆனது
చివరి చివరిది చివరిదాన్ని ఆఖరి ఆఖరిది అది ఇది దాన్ని దీన్ని ఆ ఈ ఖర్చు ఖర్చును ఎంట్రీ ఎంట్రీని తీసేయి తీసెయ్యి తీసేయండి తొలగించు తొలగించండి
డిలీట్ చేయి చెయ్యి చేయండి తప్పు ఉంది
ಕೊನೆಯ ಕೊನೆಯದು ಕೊನೆಯದನ್ನು ಅದು ಇದು ಅದನ್ನು ಇದನ್ನು ಆ ಈ ಖರ್ಚು ಖರ್ಚನ್ನು ಎಂಟ್ರಿ ಎಂಟ್ರಿಯನ್ನು ತೆಗೆದುಹಾಕಿ ತೆಗೆದುಹಾಕು ತೆಗೆ ತೆಗೆದು ಹಾಕು
ಅಳಿಸಿ ಅಳಿಸು ತೆಗೆದುಬಿಡಿ ಡಿಲೀಟ್ ಮಾಡಿ ಮಾಡು ತಪ್ಪು ಇತ್ತು
അവസാന അവസാനത്തെ അവസാനത്തേത് അത് ഇത് അതു ഇതു ആ ഈ ചെലവ് ചിലവ് എൻട്രി കളയൂ കളയുക കളയണം നീക്കൂ നീക്കുക മാറ്റൂ ഒഴിവാക്കൂ ഡിലീറ്റ് ചെയ്യൂ ചെയ്യുക
തെറ്റ് തെറ്റാണ് ആയിരുന്നു
છેલ્લો છેલ્લી છેલ્લું છેલ્લા તે એ આ પેલો પેલી પેલું વાળો વાળું ખર્ચ ખર્ચો એન્ટ્રી કાઢી નાખો નાખ નાંખો હટાવો હટાવી દો ડિલીટ કરો હતો હતી હતું
ખોટો ખોટી ખોટું છે
ਆਖਰੀ ਆਖ਼ਰੀ ਪਿਛਲਾ ਪਿਛਲੀ ਵਾਲਾ ਵਾਲੇ ਉਹ ਇਹ ਉਸ ਇਸ ਉਸਨੂੰ ਇਸਨੂੰ ਨੂੰ ਦਾ ਦੀ ਦੇ ਖਰਚ ਖਰਚਾ ਖ਼ਰਚਾ ਐਂਟਰੀ ਹਟਾ ਹਟਾਓ ਦਿਓ ਦੇ ਮਿਟਾ ਮਿਟਾਓ ਕੱਢ ਕੱਢੋ
ਡਿਲੀਟ ਕਰੋ ਸੀ ਗਲਤ ਗ਼ਲਤ ਹੈ
ଶେଷ ଶେଷର ଶେଷଟା ସେଇଟା ଏଇଟା ସେଟା ଏଟା ସେ ଏ ଏହି ସେହି ଖର୍ଚ୍ଚ ଖର୍ଚ୍ଚଟା ଏଣ୍ଟ୍ରି ଏଣ୍ଟ୍ରିଟା ହଟାଅ ହଟାନ୍ତୁ ହଟାଇ ଦିଅ ଦିଅନ୍ତୁ ଲିଭାଅ ଲିଭାନ୍ତୁ ବାହାର କରନ୍ତୁ
ଡିଲିଟ ଥିଲା ଭୁଲ
"""
PLAIN = frozenset(in_order(_LATIN + _NATIVE)) | NOT_WORDS
AND_WORDS = frozenset(in_order(
    "and aur or plus also bhi ani aani ane ebong aar mattum maryu mariyu mattu और एवं तथा भी आणि व এবং আর ও மற்றும் கூட మరియు ఇంకా ಮತ್ತು "
    "ಹಾಗೂ കൂടാതെ പിന്നെ അനേ અને તથા ਅਤੇ ਤੇ ਨਾਲੇ ଏବଂ ଆଉ ଓ"))


def _says_nothing(word: str) -> bool:
    # "40rs" and "40ka" are an amount, but "7up" is a thing.
    rest = word.lstrip("₹").lstrip("0123456789.") if word.lstrip("₹")[:1].isdigit() else word
    return not rest or rest.isdigit() or rest in PLAIN or is_day(rest) or is_money(rest)


def only_points(text: str) -> bool:
    """Whether no word of the text could be the name of a thing."""
    words, numbers = in_order(text), number_words(text)
    return bool(words) and all(word in numbers or _says_nothing(word) for word in words)


def clauses(text: str) -> list[str]:
    """The parts of a sentence between commas, stops and words for "and"."""
    parts = []
    for part in re.split(r"[,.;:!?।॥|\n]+", text):
        words = [""]
        for word in in_order(part):
            words = [*words, ""] if word in AND_WORDS else [*words[:-1], f"{words[-1]} {word}".strip()]
        parts += words
    return [part for part in parts if part]


def says_and(text: str) -> bool:
    """Whether a second thing may be named, after a word for "and" or a comma."""
    parts = [part for part in text.split(",") if in_order(part) and not only_points(part)]
    return len(parts) > 1 or bool(AND_WORDS & set(in_order(text)))
