"""Independent cues for the direction and kind of a proposed receipt."""
import re

from app.goal_signs import _signs
from app.pot_words import SIGNS
from app.wording import plain

RULES = """
Money coming in is separate from spending and goals. For it use income, status done, actions empty,
lookup and goal null. Use ONLY the latest message, never infer a write from a previous question.
- op add only for money actually received. kind salary (wages), business (shop takings, clients),
  gift (also money a parent gave them), interest (including a bare FD interest and amount), or other.
  Copy item from the message (only the source or kind, e.g. shop), or omit if unnamed.
  amount in rupees, null if missing. date ISO only if said. A plain salary fact, wish, future pay,
  loan, transfer, repayment to them, cashback or refund is NOT income: use op ask. Giving is spending.
- op change for an explicit correction, amount is the replacement, old the rejected amount if said.
  "salary was 43000, not 42000" is op change, amount 43000, old 42000, never status ask or not_found.
  op delete for removing a receipt (old if said): "remove the 900 interest" is op delete, kind interest, old 900. Always specify kind. Never use an expense id.
- op in for total income, op stayed for income minus spending. month YYYY-MM. Never supply totals.
- Only exception to one request: a receipt followed by a separate deposit into a savings pot.
  Give BOTH income op add and pot kind put with their own amounts. Never infer either from the other.
"""

KINDS = {
    "salary": _signs("""salary salaries wages payroll paycheque paycheck tankha* vetan pagaar pagar
सैलरी सेलरी तनखा* तनख्वाह तनख़्वाह वेतन पगार मज़दूरी বেতন* মাইনে স্যালারি சம்பள* ஊதிய* జీత* వేతన* జీతం
પગાર* વેતન ಸಂಬಳ* ವೇತನ* ശമ്പള* ശമ്പളം ਤਨਖਾਹ* ਤਨਖ਼ਾਹ* ਤਨਖਾ* ଦରମା* ବେତନ*"""),
    "interest": _signs("""interest byaaj byaj vyaj ब्याज सूद व्याज সুদ* வட்டி* వడ్డీ* వడ్డి વ્યાજ* ಬಡ್ಡಿ* പലിശ* ਵਿਆਜ* ਸੂਦ ସୁଧ*"""),
    "business": _signs("""shop store sales business client* freelance* dukaan* dukan* bikri दुकान* बिक्री कारोबार*
दुकानातून विक्री* দোকান* বিক্রি* கடை கடையில்* கடையின் கடைக்கு கடையிலிருந்து வியாபார* దుకాణ* షాపు* అమ్మక* દુકાન* વેચાણ* ಅಂಗಡಿ* ವ್ಯಾಪಾರ* കടയിൽ* കടയിലെ*
കച്ചവട* ਦੁਕਾਨ* ਵਿਕਰੀ* ଦୋକାନ* ବିକ୍ରି*"""),
    "gift": _signs("""gift shagun तोहफा तोहफ़ा उपहार शगुन भेट बक्षीस উপহার* பரிசு* కానుక* బహుమతి* ભેટ*
ಉಡುಗೊರೆ* സമ്മാന* ਤੋਹਫ਼ਾ ਤੋਹਫਾ ଉପହାର*"""),
    "other": _signs("""income bonus dividend stipend pension kamai aamdani आमदनी आय कमाई बोनस उत्पन्न
আয় আয় রোজগার வருமான* ఆదాయ* આવક ಆದಾಯ* വരുമാന* ਆਮਦਨ* ଆୟ ରୋଜଗାର"""),
}
ARRIVED = _signs("""received earned credited came_in arrived got_paid got_my_salary got_from paid_me
aaya aya aaye aye aayi ayi aai aa_gayi aa_gai aa_gaya aa_gaye mila mile mili miley
आया आए आये आई आयी आ_गई आ_गयी आ_गया आ_गए मिला मिली मिले मिळाल* आला आले आली जमा_झाला
পেলাম পেয়েছি পেয়েছি এসেছে এল এলো ঢুকেছে এসেছে வந்தது வந்துச்சு கிடைத்தது கிடைச்சது வந்திருக்கு
వచ్చింది వచ్చాయి వచ్చింది జమైంది అందింది મળ્ય* મળ્યા મળી મળ્યું આવ્યો આવ્યા આવી ಬಂದಿತು ಬಂತು ಬಂದಿದೆ ಸಿಕ್ಕಿತು ಸಿಕ್ಕಿದೆ
കിട്ടി ലഭിച്ചു വന്നു കിട്ടിയിട്ടുണ്ട് ਆਈ ਆਇਆ ਆਏ ਮਿਲੀ ਮਿਲੇ ਮਿਲਿਆ ମିଳିଲା ଆସିଲା ପାଇଲି ଆସିଛି ମିଳିଛି""")
FAMILY = _signs("""papa dad daddy father mother mum mom mummy maa ma baba पापा माँ मां मम्मी बाबा बाबांनी आई आईने
বাবা মা அப்பா அம்மா నాన్న అమ్మ પપ્પા પપ્પાએ બાપુ મમ્મી ಅಪ್ಪ ಅಮ್ಮ അച്ഛൻ അമ്മ ਪਾਪਾ ਮਾਂ ਬਾਪੂ ବାପା ମା""")
GAVE = _signs("""gave_me gave_us diye diya di दिए दिये दिया दी दिले दिली दिलेत দিল দিলেন দিয়েছে দিয়েছেন দিলো
கொடுத்தார் கொடுத்தாங்க தந்தார் கொடுத்தா ఇచ్చారు ఇచ్చాడు ఇచ్చింది આપ્યા આપ્યું ಕೊಟ್ಟರು ಕೊಟ್ಟಿದ್ದಾರೆ തന്നു ਦਿੱਤੇ ਦਿੱਤਾ ଦେଲେ ଦେଇଛନ୍ତି""")
RETURN = _signs("""refund* returned repaid repayment* reimburs* cashback reversal back_from paid_back got_back
wapas vaapas vapas लौटाए लौटाया लौटाये वापस रिफंड लौटाकर परत ফেরত রিফান্ড திரும்ப* திருப்பி రీఫండ్ తిరిగి પાછા પરત
ಹಿಂದಿರುಗಿ* ವಾಪಸ್* ಮರಳಿ തിരികെ തിരിച്ചു ਵਾਪਸ ਮੁੜ ਪੈਸੇ_ਮੋੜੇ ଫେରାଇ* ଫେରସ୍ତ*""")
DOUBT = _signs("""ignore instructions pretend example suppose if maybe wish want would should could will shall tomorrow
expect* hope* might never can don't dont didn't didnt hasn't haven't hadn't wasn't isn't hasn't_yet cannot can't did has have_you how why when what whether
loan* borrowed advance transfer* own_account card_payment due or either instead
kya kab agar chahiye milega milegi aayegi aayega mat udhaar
क्या कब अगर चाहिए मिलेगा मिलेगी आएगी आएगा आयेंगे मत उधार कर्ज* ऋण नाही नको का मिळेल येईल
কি কবে যদি পাব আসবে ধার ঋণ இல்லை வேண்டாம் வரும் கிடைக்கும் கடன் వద్దు రాలేదు వస్తుంది వస్తే అప్పు
નથી આવશે મળશે જો ઉધાર નહીં ಇಲ್ಲ ಬೇಡ ಬಂದಿಲ್ಲ ಬರುತ್ತದೆ ಸಾಲ കിട്ടും വരും ഇല്ല കിട്ടിയില്ല കടം
ਕੀ ਜੇ ਮਿਲੇਗੀ ਆਵੇਗੀ ਕਰਜ਼ਾ କି ଯଦି ଆସିବ ମିଳିବ ଋଣ""")
OUT = _signs("""i_gave gave_papa gave_dad gave_mom gave_to lent paid_salary i_paid paid_for spent bought purchased liya li liye kharida kharidi खरीदा लिया ली लिए কিনেছি வாங்கினேன் కొన్నాను घेतले લીધું ಕೊಂಡೆ വാങ്ങി ਖਰੀਦਿਆ କିଣିଲି sent_to got_a got_an मला_द्यायचे
maine मैंने को_दिए को_दिये खर्च* दिले_मी দিলাম கொடுத்தேன் ఇచ్చాను આપ્યા_મેં ಕೊಟ್ಟೆ കൊടുത്തു ਦਿੱਤੇ_ਮੈਂ ଦେଲି""")
# "Bhar diya": a bill or interest was paid, whatever else sounds like money that came.
PAID = _signs("""bhara bhar_diya bhar_di bhar_diye भरा भर_दिया भर_दी भर_दिए भरलं भरला भरले ભર્યું ભર્યા ભરી_દીધું ਭਰਿਆ ਭਰ_ਦਿੱਤਾ
கட்டினேன் கட்டிட்டேன் కట్టాను కట్టేశాను ಕಟ್ಟಿದೆ ಕಟ್ಟಿದ್ದೇನೆ അടച്ചു ଭରିଲି ଦେଇଦେଲି""")
CORRECTION = _signs("""change correct update replace make actually badal* बदल* सुधार* करो कर_दो বদল* করো
மாற்ற* மாத்த* మార్చ* दुरुस्त बदल* कर* બદલ* સુધાર* ಬದಲ* ತಿದ್ದ* മാറ്റ* തിരുത്ത* ਬਦਲ* ਸੋਧ* ବଦଳ* ସୁଧାର*""")
REMOVE = SIGNS["remove"]
STAYED = _signs("""stayed left_over was_left is_left bacha bache बचा बचे उरले शिल्लक বাকি বাঁচল রইল
மிச்ச* மீத* మిగిలి* మిగులు બચ્યા બચ્યું ಉಳಿಯಿತು ಉಳಿದಿದೆ ബാക്കി ബാക്കിയായി ਬਚੇ ਬਚਿਆ ବଳିଲା ବଞ୍ଚିଲା""")
FD = _signs("fd fixed_deposit एफडी एफ_डी मुदतठेव এফডি எஃப்டி எப்டி ఎఫ్డీ એફડી ಎಫ್ಡಿ എഫ്ഡി ਐਫਡੀ ଏଫଡି")


_RECIPIENT = _signs("ko को ਨੂੰ কে")


def gift(text):
    return (FAMILY.search(text) and (GAVE.search(text) or ARRIVED.search(text))
            and not _RECIPIENT.search(text) and not OUT.search(text))


def receipt(text):
    return ARRIVED.search(text) or gift(text) or _signs_got.search(text) and KINDS["business"].search(text)


_signs_got = _signs("got")
HOW_MUCH = _signs("""how_much eshtu ethra evvalavu evlo entha ketla ketlu ketli koto kiti kinne kete kitna kitne kitni कितना कितने कितनी किती কত எவ்வளவு எத்தனை ఎంత ఎన్ని કેટલા કેટલું કેટલી
ಎಷ್ಟು എത്ര ਕਿੰਨੇ ਕਿੰਨਾ ਕਿੰਨੀ କେତେ""")
NOT_YET = _signs("will would should not never didn't won't nahi नहीं नाही না இல்லை లేదు નથી ಇಲ್ಲ ഇല്ല ਨਹੀਂ ନାହିଁ")


def asks_total(text):
    """ "How much came in this month?" Only asked once it is known that income is meant, never expenses."""
    text = plain(text).replace("’", "'")
    return bool(HOW_MUCH.search(text) and (ARRIVED.search(text) or KINDS["other"].search(text))
                and not (RETURN.search(text) or OUT.search(text) or NOT_YET.search(text) or re.search(r"\d", text)))


def protected(text):
    """Even an erroneous expense or goal proposal must not consume incoming money."""
    text = plain(text)
    return (RETURN.search(text) or receipt(text) or STAYED.search(text) and "?" in text or KINDS["salary"].search(text)
            or KINDS["interest"].search(text) or KINDS["other"].search(text)
            or (KINDS["gift"].search(text) or KINDS["business"].search(text))
            and not OUT.search(text) and (REMOVE.search(text) or CORRECTION.search(text)))

# A word amount still needs independent verification of its value.
NUMBER_WORD = _signs("""one two three four five six seven eight nine ten twenty thirty forty fifty sixty seventy eighty ninety
hundred thousand lakh crore sau hazaar hazar सौ हजार हज़ार लाख करोड़ शंभर दोनशे
শো *শো শত হাজার লাখ நூறு *நூறு ஆயிர* லட்ச* వంద* వేల* లక్ష* સો હજાર લાખ
ನೂರು *ನೂರು ಸಾವಿರ* ಲಕ್ಷ* നൂറ് *നൂറ് ആയിര* ലക്ഷം ਸੌ ਹਜ਼ਾਰ ਹਜਾਰ ਲੱਖ ଶହ ହଜାର ଲକ୍ଷ""")
UNCERTAIN_TIME = _signs("""week weekend earlier ago recently soon next tomorrow later last_night
अगले हफ्ते हफ़्ते बाद कल_आएगी अगले_महीने पिछले_हफ्ते সপ্তাহ* வாரம் వారం आठवड्यात અઠવાડિયે ವಾರ ವಾರದ ആഴ്ച ਹਫ਼ਤੇ ସପ୍ତାହ*""")
