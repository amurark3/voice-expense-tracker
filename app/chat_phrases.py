"""Whole short phrases that lean on what was shown before, in every language. Nothing here is a fragment."""
import re

from app.wording import plain


def _set(text):
    return set(plain(" ".join(text.split("\n"))).split("|"))


WHY = _set("why|why so much|how come|is that a lot|kyun|kyon|itna kyun|itna kyon|क्यों|इतना क्यों|কেন|এত কেন|ஏன்|ஏன் இவ்வளவு|ఎందుకు|ఇంత ఎందుకు|का|"
           "एवढा का|કેમ|આટલો બધો કેમ|ಏಕೆ|ಇಷ್ಟೇಕೆ|എന്തിന്|എന്തുകൊണ്ട്|ഇത്രയും എന്താ|ਕਿਉਂ|ਇੰਨਾ ਕਿਉਂ|କାହିଁକି|ଏତେ କାହିଁକି")
MORE = _set("what else|anything else|aur kya|और क्या|আর কী|வேற என்ன|ఇంకేమైనా|आणखी काय|બીજું શું|ಇನ್ನೇನು|വേറെ എന്ത്|ਹੋਰ ਕੀ|ଆଉ କଣ")
STATUS = _set("how is it going|how's it going|kaisa chal raha hai|कैसा चल रहा है|কেমন চলছে|எப்படி போகுது|ఎలా సాగుతోంది|कसं चाललंय|"
              "કેવું ચાલે છે|ಹೇಗೆ ಸಾಗಿದೆ|എങ്ങനെ പോകുന്നു|ਕਿਵੇਂ ਚੱਲ ਰਿਹਾ ਹੈ|କେମିତି ଚାଲିଛି")
SKIP = _set("what if i skip two|do baar chhod doon to|do baar chhod dun to|दो बार छोड़ दूँ तो|দুবার বাদ দিলে|இரண்டு முறை தவிர்த்தால்|రెండుసార్లు మానేస్తే|"
            "दोनदा टाळलं तर|બે વાર ટાળું તો|ಎರಡು ಬಾರಿ ಬಿಟ್ಟರೆ|രണ്ടു തവണ ഒഴിവാക്കിയാൽ|ਦੋ ਵਾਰ ਛੱਡਾਂ ਤਾਂ|ଦୁଇ ଥର ଛାଡ଼ିଲେ")
HOW_LONG = _set("for how long|how long|kitne din|कितने दिन|কত দিন|எத்தனை நாள்|ఎన్ని రోజులు|किती दिवस|કેટલા દિવસ|ಎಷ್ಟು ದಿನ|"
                "എത്ര ദിവസം|ਕਿੰਨੇ ਦਿਨ|କେତେ ଦିନ")
REMOVE = _set("remove it|delete it|remove this one|ise hata do|ise delete kar do|इसे हटा दो|এটা মুছে দাও|அதை நீக்கு|దాన్ని తొలగించు|ते काढा|"
              "એ કાઢી નાખો|ಅದನ್ನು ತೆಗೆ|അത് നീക്കൂ|ਇਹ ਹਟਾਓ|ଏହା ହଟାଅ")
IT = _set("it|that|this one|the same|ise|isko|usko|इसे|उसे|इसको|उसको|এটা|ওটা|அதை|இதை|దాన్ని|దీన్ని|ते|हे|त्याला|એને|આને|"
          "ಅದನ್ನು|ಇದನ್ನು|അത്|ഇത്|ਇਹਨੂੰ|ਉਹਨੂੰ|ਇਸ ਨੂੰ|ਉਸ ਨੂੰ|ଏହାକୁ|ତାକୁ|ଏହା")
# Beside words that name nothing, this says that the newest entry is meant.
LAST = re.compile(plain(r"\b(?:last|latest|pich+l|aa?kh?i?ri)|पिछल|आख़?िर|अंतिम|शेवट|শেষ|கடைசி|చివరి|ఆఖరి|ಕೊನೆ|അവസാന|છેલ્લ|ਆਖ਼?ਰੀ|"
                        r"ਪਿਛਲ|ଶେଷ"))
TEA = plain("chai tea चाय चहा চা டீ தேநீர் టీ ચા ಚಹಾ ചായ ਚਾਹ ଚା").split()
# All that may stand beside the name in "and chai?", so that "chai today?" stays a question about spending.
BESIDE = set(plain("and what about how for on the aur ka ki par mein kya और का की पर में क्या আর এর ఇంకా మరి आणि अन चा वर અને નું પર ಮತ್ತೆ "
                   "ਤੇ ਦਾ ਉੱਤੇ ଆଉ ର").split())

MONEY = r"₹?\s*(\d{1,2}(?:,\d{2})*,\d{3}|\d+(?:\.\d{1,2})?)"
PUT = (r"(?:(?:put|add) #(?: more)? (?:in|into|to) (?:it|that|this one|the same)|(?:isme|ismein|usme|usmein) # (?:daal|dal) do|इसमें # डाल दो|उसमें # डाल दो|"
       r"এতে # রাখো|அதில் # போடு|అందులో # పెట్టు|त्यात # टाक|એમાં # નાખો|ಅದಕ್ಕೆ # ಹಾಕಿ|അതിൽ # ഇടൂ|ਉਸ ਵਿੱਚ # ਪਾ ਦਿਓ|"
       r"ସେଥିରେ # ରଖ)")
ALTERNATIVE = (r"(?:and (?:for )?#|what about #|aur # mein|और # में|আর # হলে|# என்றால்|# అయితే|आणि # ला|અને # માં|# ಆದರೆ|"
               r"# ആണെങ്കിൽ|ਤੇ # ਵਿੱਚ|ଆଉ # ହେଲେ)")
BY = re.compile(r"\b(?:by|before|until|till)\s|\btak\b|तक|পর্যন্ত|মধ্যে|க்குள்|నాటికి|లోపు|లోగా|पर्यंत|સુધી|ಒಳಗೆ|വരെ|ആകുമ്പോ|മുമ്പ്|ਤੱਕ|ਤਕ|ସୁଦ୍ଧା")
MONTHLY = re.compile(r"month|mahin|महीन|মাস|மாத|నెల|महिन|મહિન|ತಿಂಗಳ|മാസ|ਮਹੀਨ|ମାସ")
EDIT = (r"(?:actually )?make (?:the )?(.+?) (?:to )?#", r"(.+?) (?:का |को )?# कर दो", r"(.+?) (?:(?:ka|ko) )?# kar do",
        r"(.+?)র খরচ # করো", r"(.+?) செலவை # ஆக மாற்று", r"(.+?) ఖర్చు # చెయ్యి",
        r"(.+?)चा खर्च # करा", r"(.+?)નો ખર્ચ # કરો", r"(.+?) ಖರ್ಚು # ಮಾಡಿ",
        r"(.+?) ചെലവ് # ആക്കൂ", r"(.+?) ਦਾ ਖ਼ਰਚਾ # ਕਰੋ", r"(.+?) ଖର୍ଚ୍ଚ # କର")
_POINT = "|".join(map(re.escape, sorted(IT, key=len, reverse=True)))
EDIT_IT = tuple(f"({_POINT}) {rest}" for rest in (
    "# করো", "# ஆக மாற்று", "# (?:చెయ్యి|చేయి)", "# करा", "# (?:કરો|કરી દો)", "# ಮಾಡಿ", "# ആക്കൂ", "# (?:ਕਰੋ|ਕਰ ਦਿਓ)", "# କର"))

# "Make it two", for one to six. The number carries the ending of its language.
_LIMITS = (
    ("actually make it W|make it W|make that W", "one two three four five six"),
    ("ise W kar do|use W kar do|W kar do", "ek do teen char paanch chhah"),
    ("इसे W कर दो|उसे W कर दो|W कर दो", "एक दो तीन चार पाँच छह"),
    ("আসলে W করো|এটা W করো|W করো", "একটা দুটো তিনটে চারটে পাঁচটা ছটা"),
    ("அதை W மாற்று|W மாற்று", "ஒன்றாக இரண்டாக மூன்றாக நான்காக ஐந்தாக ஆறாக"),
    ("దాన్ని W మార్చు|W మార్చు", "ఒకటిగా రెండుగా మూడుగా నాలుగుగా ఐదుగా ఆరుగా"),
    ("ते W करा|W करा", "एक दोन तीन चार पाच सहा"),
    ("એને W કરી દો|W કરી દો", "એક બે ત્રણ ચાર પાંચ છ"),
    ("ಅದನ್ನು W ಮಾಡಿ|W ಮಾಡಿ", "ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು"),
    ("അത് W|W", "ഒന്നാക്കൂ രണ്ടാക്കൂ മൂന്നാക്കൂ നാലാക്കൂ അഞ്ചാക്കൂ ആറാക്കൂ"),
    ("ਇਹਨੂੰ W ਕਰ ਦਿਓ|W ਕਰ ਦਿਓ", "ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ"),
    ("ଏହାକୁ W କର|W କର", "ଗୋଟିଏ ଦୁଇଟା ତିନିଟା ଚାରିଟା ପାଞ୍ଚଟା ଛଅଟା"),
)
LIMITS = {plain(shape.replace("W", word)): n for shapes, numbers in _LIMITS
          for n, word in enumerate(numbers.split(), 1) for shape in shapes.split("|")}
