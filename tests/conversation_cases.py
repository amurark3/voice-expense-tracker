"""The owner's conversation. Only independent utterances need scripted model proposals."""
from datetime import datetime, timedelta

from app.goal_talk import current_purchase
from app.history import history
from app.recording import handle
from app.rules import INDIA, Action
from tests.fakes import FakeSarvam, done, looking, wish
NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)

TALKS = {
"en": """swiggy 350, chai 40, auto 120|how much on food today?|and on auto?|what about yesterday?|why so much?|make the swiggy 300|60,000 for a new phone|how much is that a month if I want it by June?|put 500 in it|can I buy shoes for 2000?|and for 1000?|where can I save?|why?|and chai?|ok, I'll try it|how is it going?|actually make it two|thanks""",
"hi": """स्विगी 350, चाय 40, ऑटो 120|आज खाने पर कितना खर्च हुआ?|और ऑटो पर?|कल का?|इतना क्यों?|स्विगी का 300 कर दो|नए फोन के लिए 60,000|जून तक चाहिए तो हर महीने कितना बचाऊँ?|इसमें 500 डाल दो|2000 के जूते खरीद सकता हूँ?|और 1000 में?|मैं कहाँ बचत कर सकता हूँ?|क्यों?|और चाय?|मैं कोशिश करूँगा|कैसा चल रहा है?|इसे दो कर दो|धन्यवाद""",
"bn": """সুইগি 350, চা 40, অটো 120|আজ খাওয়ায় কত গেল?|আর অটোয়?|গতকাল?|এত কেন?|সুইগির খরচ 300 করো|নতুন ফোনের জন্য 60,000|জুনের মধ্যে চাইলে মাসে কত জমাব?|এতে 500 রাখো|2000 দিয়ে জুতো কিনতে পারি?|আর 1000 হলে?|কীভাবে আরও টাকা বাঁচাব?|কেন?|আর চা?|চেষ্টা করব|কেমন চলছে?|আসলে দুটো করো|ধন্যবাদ""",
"ta": """ஸ்விகி 350, டீ 40, ஆட்டோ 120|இன்று சாப்பாட்டுக்கு எவ்வளவு செலவு?|ஆட்டோவுக்கு?|நேற்று?|ஏன் இவ்வளவு?|ஸ்விகி செலவை 300 ஆக மாற்று|புதிய போனுக்கு 60,000|ஜூன் மாதத்துக்குள் வாங்க மாதம் எவ்வளவு சேமிக்கணும்?|அதில் 500 போடு|2000 ரூபாய்க்கு காலணி வாங்கலாமா?|1000 என்றால்?|எப்படி இன்னும் சேமிக்கலாம்?|ஏன்?|டீக்கு?|முயற்சி செய்கிறேன்|எப்படி போகுது?|இரண்டாக மாற்று|நன்றி""",
"te": """స్విగ్గీ 350, టీ 40, ఆటో 120|ఈరోజు భోజనానికి ఎంత ఖర్చయింది?|మరి ఆటోకి?|నిన్న?|ఇంత ఎందుకు?|స్విగ్గీ ఖర్చు 300 చెయ్యి|కొత్త ఫోన్ కోసం 60,000|జూన్ నాటికి కావాలంటే నెలకు ఎంత దాచాలి?|అందులో 500 పెట్టు|2000కి బూట్లు కొనొచ్చా?|1000 అయితే?|ఇంకా ఎలా ఆదా చేయాలి?|ఎందుకు?|మరి టీ?|ప్రయత్నిస్తాను|ఎలా సాగుతోంది?|రెండుగా మార్చు|ధన్యవాదాలు""",
"mr": """स्विगी 350, चहा 40, रिक्षा 120|आज खाण्यावर किती खर्च झाला?|आणि रिक्षावर?|कालचा?|एवढा का?|स्विगीचा खर्च 300 करा|नवीन फोनसाठी 60,000|जूनपर्यंत हवा तर महिन्याला किती साठवू?|त्यात 500 टाक|2000 चे बूट घेऊ का?|आणि 1000 ला?|मी कुठे पैसे वाचवू शकतो?|का?|आणि चहा?|मी प्रयत्न करेन|कसं चाललंय?|दोन करा|धन्यवाद""",
"gu": """સ્વિગી 350, ચા 40, રિક્ષા 120|આજે જમવામાં કેટલા ગયા?|અને રિક્ષામાં?|ગઈકાલે?|આટલો બધો કેમ?|સ્વિગીનો ખર્ચ 300 કરો|નવા ફોન માટે 60,000|જૂન સુધીમાં જોઈએ તો મહિને કેટલા બચાવું?|એમાં 500 નાખો|2000 ના બૂટ લઉં?|અને 1000 માં?|હું ક્યાં બચત કરી શકું?|કેમ?|અને ચા?|હું પ્રયત્ન કરીશ|કેવું ચાલે છે?|બે કરી દો|આભાર""",
"kn": """ಸ್ವಿಗ್ಗಿ 350, ಚಹಾ 40, ಆಟೋ 120|ಇಂದು ಊಟಕ್ಕೆಷ್ಟು ಖರ್ಚು?|ಮತ್ತೆ ಆಟೋಗೆ?|ನಿನ್ನೆ?|ಇಷ್ಟೇಕೆ?|ಸ್ವಿಗ್ಗಿ ಖರ್ಚು 300 ಮಾಡಿ|ಹೊಸ ಫೋನಿಗಾಗಿ 60,000|ಜೂನ್ ಒಳಗೆ ಬೇಕಾದರೆ ತಿಂಗಳಿಗೆಷ್ಟು ಉಳಿಸಬೇಕು?|ಅದಕ್ಕೆ 500 ಹಾಕಿ|2000ಕ್ಕೆ ಶೂ ಕೊಳ್ಳಬಹುದಾ?|1000 ಆದರೆ?|ಇನ್ನಷ್ಟು ಹಣ ಹೇಗೆ ಉಳಿಸಲಿ?|ಏಕೆ?|ಮತ್ತೆ ಚಹಾ?|ಪ್ರಯತ್ನಿಸುತ್ತೇನೆ|ಹೇಗೆ ಸಾಗಿದೆ?|ಎರಡು ಮಾಡಿ|ಧನ್ಯವಾದಗಳು""",
"ml": """സ്വിഗ്ഗി 350, ചായ 40, ഓട്ടോ 120|ഇന്ന് ഭക്ഷണത്തിന് എത്രയായി?|ഓട്ടോയ്ക്കോ?|ഇന്നലെ?|ഇത്രയും എന്താ?|സ്വിഗ്ഗി ചെലവ് 300 ആക്കൂ|പുതിയ ഫോണിന് വേണ്ടി 60,000|ജൂൺ ആകുമ്പോൾ വേണമെങ്കിൽ മാസം എത്ര മാറ്റിവെക്കണം?|അതിൽ 500 ഇടൂ|2000 രൂപയ്ക്ക് ഷൂ വാങ്ങാമോ?|1000 ആണെങ്കിൽ?|എങ്ങനെ കൂടുതൽ പണം ലാഭിക്കാം?|എന്തുകൊണ്ട്?|ചായയോ?|ശ്രമിക്കാം|എങ്ങനെ പോകുന്നു?|രണ്ടാക്കൂ|നന്ദി""",
"pa": """ਸਵਿਗੀ 350, ਚਾਹ 40, ਆਟੋ 120|ਅੱਜ ਖਾਣੇ ਉੱਤੇ ਕਿੰਨੇ ਲੱਗੇ?|ਤੇ ਆਟੋ ਉੱਤੇ?|ਕੱਲ੍ਹ?|ਇੰਨਾ ਕਿਉਂ?|ਸਵਿਗੀ ਦਾ ਖ਼ਰਚਾ 300 ਕਰੋ|ਨਵੇਂ ਫੋਨ ਲਈ 60,000|ਜੂਨ ਤੱਕ ਲੈਣਾ ਹੋਵੇ ਤਾਂ ਹਰ ਮਹੀਨੇ ਕਿੰਨੇ ਬਚਾਵਾਂ?|ਉਸ ਵਿੱਚ 500 ਪਾ ਦਿਓ|2000 ਦੇ ਬੂਟ ਲੈ ਲਵਾਂ?|ਤੇ 1000 ਵਿੱਚ?|ਮੈਂ ਕਿੱਥੇ ਬੱਚਤ ਕਰ ਸਕਦਾ ਹਾਂ?|ਕਿਉਂ?|ਤੇ ਚਾਹ?|ਮੈਂ ਕੋਸ਼ਿਸ਼ ਕਰਾਂਗਾ|ਕਿਵੇਂ ਚੱਲ ਰਿਹਾ ਹੈ?|ਦੋ ਕਰ ਦਿਓ|ਧੰਨਵਾਦ""",
"od": """ସ୍ୱିଗି 350, ଚା 40, ଅଟୋ 120|ଆଜି ଖାଇବାରେ କେତେ ଗଲା?|ଆଉ ଅଟୋରେ?|ଗତକାଲି?|ଏତେ କାହିଁକି?|ସ୍ୱିଗି ଖର୍ଚ୍ଚ 300 କର|ନୂଆ ଫୋନ ପାଇଁ 60,000|ଜୁନ ସୁଦ୍ଧା ଦରକାର ହେଲେ ମାସକୁ କେତେ ରଖିବି?|ସେଥିରେ 500 ରଖ|2000 ରେ ଜୋତା କିଣିବି କି?|ଆଉ 1000 ହେଲେ?|ମୁଁ କେଉଁଠି ସଞ୍ଚୟ କରିପାରିବି?|କାହିଁକି?|ଆଉ ଚା?|ମୁଁ ଚେଷ୍ଟା କରିବି|କେମିତି ଚାଲିଛି?|ଦୁଇଟା କର|ଧନ୍ୟବାଦ""",
}

DAY = NOW.date()
SHOES = "shoes जूते জুতো காலணி బూట్లు बूट બૂટ ಶೂ ഷൂ ਬੂਟ ଜୋତା".split()


def prepare(store, lang, monthly=False):
    owner = store.create_visitor(lang+"-IN")[1]
    names = [piece.split()[0] for piece in TALKS[lang].split("|")[0].split(",")]
    kinds = ["eating_out", "chai_snacks", "local_travel"]
    entries = [Action("add", None, name, price*100, kind, DAY-timedelta(n))
               for name, price, kind in zip(names, [310, 40, 100], kinds)
               for n in range(1, 25 if price != 100 else 6)]
    if monthly:
        from app.goals import GoalChange
        store.apply(owner, [], "monthly", GoalChange(DAY, 100000, 1000000))
    store.apply(owner, entries, "seed")
    adds = [dict(type="add", item=name, amount=price, category=kind)
            for name, price, kind in zip(names, [350, 40, 120], kinds)]
    def look(i, age=0):
        day = str(DAY-timedelta(age))
        return done(lookup=looking(day, day, category=kinds[i]))
    return owner, {0: done(*adds), 1: look(0), 2: look(2), 3: look(2, 1),
                   6: wish("set", saving=60000), 9: wish("afford", price=2000, item=SHOES[list(TALKS).index(lang)])}


def contract(store, lang, monthly=False, service=None):
    owner, replies = prepare(store, lang, monthly)
    for i, text in enumerate(TALKS[lang].split("|")):
        fake = FakeSarvam(replies=[replies[i]]*2 if i in replies else [], names={})
        with current_purchase():
            result = handle(store, service or fake, owner, text, lang+"-IN", str(i), NOW+timedelta(seconds=i))
        turn = history(store, owner, DAY, None)["turns"][0]
        yield i, text, result, turn, store.pots(owner, DAY)


def correct(i, r, t, pots):
    if i == 0:
        return [c.after.amount_paise for c in r.changes] == [35000, 4000, 12000]
    if i in (1, 2, 3):
        return t.get("spent", {}).get("total") == {1: 350, 2: 120, 3: 100}[i]
    if i == 4:
        return "100" in (r.answer or "")
    if i == 5:
        return len(r.changes) == 1 and r.changes[0].before.amount_paise == 35000 and r.changes[0].after.amount_paise == 30000
    if i == 6:
        return len(pots) == 1 and pots[0].target == 6000000 and not pots[0].due
    if i == 7:
        return bool(r.question and "30" in r.question and r.answer and "₹" in r.answer and not pots[0].due)
    if i == 8:
        return bool(pots and pots[0].saved == 50000 and not pots[0].due)
    if i in (9, 10):
        return t.get("purchase", {}).get("price") == (2000 if i == 9 else 1000)
    if i in (11, 12, 13):
        return bool(r.habit and r.habit["total"] == (1000 if i == 13 else 7740))
    if i in (14, 15, 16):
        return bool(r.attempt and r.attempt["state"] == "running" and r.attempt["limit"] == (2 if i == 16 else 6))
    return r.kind == "answered" and bool(r.answer)
