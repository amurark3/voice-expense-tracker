"""Words that show that a savings goal, or a purchase not made yet, may be meant.

They only decide when a reply is checked, so a missing word leaves it to the model. Each entry is a whole word or
phrase: _ stands for a space, # for a number, and * for any ending, or beginning when it comes first.
"""
import re

from app.wording import plain

_LETTER = r"""[^\s,.!?।॥|;:'"()/-]"""

SAVE = """
to_save save bachana bachane bachani bachaunga bachaungi bachaun put_aside set_aside keep_aside put_#_aside set_#_aside
keep_# want_to_keep rakhne_hain rakhne_hai rakhna_hai rakhna_chah* jama_karne jama_karna jodne_hain jodne_hai jodna_hai
बचाना बचाने बचानी बचाऊँगा बचाऊंगा बचाऊँगी बचाऊंगी बचाऊँ बचाऊं बचा_सक* रखने_हैं रखने_है रखना_है रखना_चाह* जमा_करने जमा_करना
जोड़ने_हैं जोड़ने_है जोड़ना_है अलग_रखने अलग_रखना
জমাতে জমাব জমাবো বাঁচাতে বাঁচাব বাঁচাবো রাখতে_চাই রাখতে_হবে রাখব রাখবো সঞ্চয়_করতে সঞ্চয়_করব*
சேமிக்க* சேர்க்கணும் சேர்க்கணுமா சேர்த்து_வைக்க* எடுத்து_வைக்க* தனியா_வைக்க* மிச்சப்படுத்த* மிச்சம்_பிடிக்க*
దాచాలి దాచాలను* దాచుకోవాలి దాచుకుంటా* ఆదా_చేయ* ఆదా_చెయ్య* పొదుపు_చేయ* పొదుపు_చెయ్య* వెనకేయ* వెనకెయ్య* పక్కన_పెట్టాలి మిగల్చాలి మిగిల్చాలి
वाचवाय* वाचवेन वाचवू साठवाय* साठवेन ठेवायच* जमवाय* बचत_कराय*
બચાવવા બચાવવું બચાવવી બચાવવાના બચાવીશ ભેગા_કરવા* રાખવા_છે રાખવું_છે રાખવાના_છે બાજુ_પર_રાખવા* બચત_કરવી
ಉಳಿಸಬೇಕ* ಉಳಿಸ್ತೀನಿ ಉಳಿಸೋ* ಉಳಿತಾಯ_ಮಾಡಬೇಕ* ಉಳಿತಾಯ_ಮಾಡೋ* ಎತ್ತಿಡಬೇಕ* ಇಡಬೇಕು ಕೂಡಿಡಬೇಕ*
മാറ്റിവെക്ക* മാറ്റി_വെക്ക* മാറ്റിവയ്ക്ക* സമ്പാദിക്ക* ലാഭിക്ക* മിച്ചം_വെക്ക* മിച്ചം_പിടിക്ക*
ਬਚਾਉਣੇ ਬਚਾਉਣਾ ਬਚਾਉਣੀ ਬਚਾਵਾਂ* ਰੱਖਣੇ_ਹਨ ਰੱਖਣੇ_ਨੇ ਰੱਖਣਾ_ਹੈ ਜੋੜਨੇ_ਹਨ ਜੋੜਨੇ_ਨੇ ਜਮ੍ਹਾ_ਕਰਨੇ ਜਮ੍ਹਾਂ_ਕਰਨੇ ਬੱਚਤ_ਕਰਨੀ
ସଞ୍ଚୟ_କରିବ* ସଞ୍ଚିବି ବଞ୍ଚାଇବ* ରଖିବି ରଖିବାକୁ ଜମାଇବ* ଜମା_କରିବ*
"""
BUY = """
afford
want_to_buy planning_to_buy thinking_of_buying ok_to_buy okay_to_buy ok_to_spend okay_to_spend too_much_for le_sakt*
kharid_sakt* kharch_kar_sakt* le_lun le_lu le_loon kharidun kharidu kharid_lun kharid_lu lena_chah* kharidna_chah* lene_hain
lene_hai lena_hai leni_hai kharidne_hain kharidne_hai kharidna_hai kharidni_hai theek_rahega theek_rahenge
लूँ लूं ले_सक* खरीद_सक* ख़रीद_सक* खर्च_कर_सक* ले_लूँ ले_लूं खरीदूँ खरीदूं खरीद_लूँ खरीद_लूं लेना_चाह* खरीदना_चाह* लेने_हैं लेने_है लेना_है लेनी_है
लेनी_हैं खरीदने_हैं खरीदने_है खरीदना_है खरीदनी_है
কিনতে_পার* কিনতে_চাই কিনব কিনবো নিতে_পারি নিতে_চাই নেব নেবো কেনা_যাবে কেনা_যায় খরচ_করতে_পার* খরচ_করব
வாங்கலாமா வாங்கணும் வாங்கணுமா வாங்கட்டுமா வாங்க_முடியுமா செலவு_பண்ணலாமா செலவு_செய்யலாமா செலவழிக்கலாமா
కొనొచ్చా కొనచ్చా కొనవచ్చా కొనుక్కోవచ్చా కొనుక్కోవాలి కొనాలి కొనాలను* కొనగలనా తీసుకోవచ్చా తీసుకోవాలి తీసుకోవాలా కొనాలా తీసుకోనా కొననా ఖర్చు_పెట్టొచ్చా ఖర్చు_పెట్టవచ్చా
ఖర్చు_చేయొచ్చా ఖర్చు_చేయవచ్చా
घेऊ_शक* घेऊ_का घेता_येईल* घेता_येतील* घ्यायच* खर्च_करू_शक* खर्च_करू_का परवड*
લઈ_શક* ખરીદી_શક* ખર્ચી_શક* ખર્ચ_કરી_શક* લઉં ખરીદું લેવા_છે લેવું_છે લેવી_છે લેવો_છે ખરીદવા_છે ખરીદવું_છે ખરીદવી_છે પોસાય પોસાશે
ತಗೋಬಹುದ* ತಗೊಬಹುದ* ತಗೋಬೋದ* ತೆಗೆದುಕೊಳ್ಳಬಹುದ* ಕೊಳ್ಳಬಹುದ* ಖರೀದಿಸಬಹುದ* ಖರ್ಚು_ಮಾಡಬಹುದ* ತಗೋಬೇಕ* ತಗೊಳ್ಳಬೇಕ* ಕೊಳ್ಳಬೇಕ* ತಗೊಳ್ಳಲಾ ತಗೊಳ್ಳಲೇ ತಗೊಳ್ಲಾ ಕೊಳ್ಳಲಾ
വാങ്ങാമോ വാങ്ങിക്കാമോ വാങ്ങാൻ_പറ്റുമോ വാങ്ങണം വാങ്ങണോ വാങ്ങട്ടെ ചെലവാക്കാമോ ചെലവഴിക്കാമോ
ਲੈ_ਸਕ* ਖਰੀਦ_ਸਕ* ਖਰਚ_ਸਕ* ਖਰਚ_ਕਰ_ਸਕ* ਲੈ_ਲਵਾਂ ਖਰੀਦਾਂ ਖਰੀਦ_ਲਵਾਂ ਲੈਣੇ_ਹਨ ਲੈਣੇ_ਨੇ ਲੈਣਾ_ਹੈ ਲੈਣੀ_ਹੈ ਖਰੀਦਣੇ_ਹਨ ਖਰੀਦਣਾ_ਹੈ
କିଣିପାରିବ* କିଣି_ପାରିବ* କିଣିବି କିଣିବାକୁ ନେଇପାରିବ* ନେଇ_ପାରିବ* ନେବି ଖର୍ଚ୍ଚ_କରିପାରିବ* ଖର୍ଚ୍ଚ_କରି_ପାରିବ*
"""
# "Can" alone may also ask us to change an entry, or tell something else, so by itself it only calls for a check.
CAN = """
can_i can_we could_i could_we may_i should_i should_we sakta sakte sakti sakenge
सकता सकते सकती सकूँ सकूं सकेंगे পারি পারব পারবো முடியுமா *லாமா *ొచ్చా *వచ్చా *గలనా *గలమా शकतो शकते शकेन शकू
શકું શકાય શકીએ *ಬಹುದಾ *ಬಹುದೇ *ಬೋದಾ *ാമോ പറ്റുമോ കഴിയുമോ ਸਕਦਾ ਸਕਦੇ ਸਕਦੀ ਸਕਾਂ *ପାରିବି *ପାରିବୁ ପାରେ_କି
"""
BOX = """
gullak gulak piggy_bank piggybank undiyal kudukka golak bugni
गुल्लक* गल्ला गल्ल्या* ভাঁড় ভাঁড়ে* ভাঁড়টা உண்டியல* డిబ్బీ* కిడ్డీ_బ్యాంక్* ગલ્લો ગલ્લા* ಹುಂಡಿ* കുടുക്ക* ਗੋਲਕ* ਬੁਗਨੀ* ପଇସା_ଡବା*
"""
GOAL = """
goal saving savings bachat बचत* সঞ্চয়* சேமிப்ப* పొదుపు* બચત* ಉಳಿತಾಯ* സമ്പാദ്യ* ਬੱਚਤ* ସଞ୍ଚୟ*
"""
# Said alone in answer to our question.
NEVER_MIND = """
never_mind nevermind no nope leave_it forget_it cancel not_now no_need rehne_do rahne_do rehne_dijiye rehne_de rehne_dein chhod_do chhodo chodo jaane_do
nahi nahin abhi_nahi
रहने_दो रहने_दीजिए रहने_दें छोड़ो छोड़िए छोड़_दो जाने_दो नहीं अभी_नहीं থাক না বাদ_দিন বাদ_দাও এখন_না এখন_থাক
வேண்டாம் வேணாம் விடுங்க விடு இல்ல இப்ப_வேண்டாம் వద్దు వదిలేయండి వదిలేయ్ లేదు ఇప్పుడు_వద్దు राहू_द्या राहू_दे नको सोडा जाऊ_द्या नाही
રહેવા_દો છોડો જવા_દો ના નહીં હમણાં_નહીં ಬೇಡ ಬಿಡಿ ಬಿಡು ಇಲ್ಲ ಈಗ_ಬೇಡ വേണ്ട വിട്ടേക്ക് ഇപ്പോൾ_വേണ്ട ഇല്ല
ਰਹਿਣ_ਦਿਓ ਰਹਿਣ_ਦੋ ਛੱਡੋ ਨਹੀਂ ਜਾਣ_ਦਿਓ ଥାଉ ଛାଡ଼ନ୍ତୁ ଛାଡ଼ ନାହିଁ ନା ଦରକାର_ନାହିଁ
"""
# Said alone after asking about a purchase: nothing is to be written, and nothing in the list is wrong.
NOT_BOUGHT = """
i_didn't_buy_it i_didnt_buy_it i_did_not_buy_it didn't_buy_it i_didn't_buy_them i_am_not_buying_it i'm_not_buying_it not_buying_it
i_won't_buy_it maine_nahi_liya maine_nahi_kharida nahi_liya nahi_kharida nahi_lunga nahi_lungi
मैंने_नहीं_लिया मैंने_नहीं_खरीदा नहीं_लिया नहीं_लिए नहीं_खरीदा नहीं_खरीदे नहीं_लूँगा नहीं_लूंगा नहीं_लूँगी नहीं_लूंगी
আমি_কিনিনি কিনিনি নিইনি কিনব_না நான்_வாங்கல வாங்கல நான்_வாங்கலை வாங்கலை நான்_வாங்கவில்லை నేను_కొనలేదు కొనలేదు తీసుకోలేదు
मी_घेतलं_नाही घेतलं_नाही विकत_घेतलं_नाही घेतले_नाहीत મેં_નથી_લીધું નથી_લીધું નથી_ખરીદ્યું ನಾನು_ತಗೊಂಡಿಲ್ಲ ತಗೊಂಡಿಲ್ಲ ಕೊಂಡಿಲ್ಲ
ഞാൻ_വാങ്ങിയില്ല വാങ്ങിയില്ല ਮੈਂ_ਨਹੀਂ_ਲਿਆ ਨਹੀਂ_ਲਿਆ ਨਹੀਂ_ਖਰੀਦਿਆ ମୁଁ_କିଣିନି କିଣିନି ନେଇନି
"""


def _pattern(entry: str) -> str:
    """At least one letter comes before an ending: "వచ్చా" alone means "I came"."""
    ending = entry.startswith("*")
    inside = re.escape(entry.strip("*")).replace("_", r"\s+").replace(r"\#", r"[\d,.]+")
    return ((f"{_LETTER}+" if ending else "") + inside + (f"{_LETTER}*" if entry.endswith("*") else ""))


def _signs(*lists: str) -> re.Pattern:
    entries = "|".join(_pattern(entry) for listed in lists for entry in plain(listed).split())
    return re.compile(f"(?<!{_LETTER})(?:{entries})(?!{_LETTER})")


_ASK_BUY = re.compile(r"\b(?:can|could|may|should|shall|might)\s+(?:i|we)\s+(?:buy|get|take|spend|order|pay)\b")
_WISH, _MAY_WISH = _signs(SAVE, BUY), _signs(SAVE, BUY, CAN)
_BOX, _GOAL = _signs(BOX), _signs(BOX, GOAL)
_NEVER_MIND, _NOT_BOUGHT = _signs(NEVER_MIND), _signs(NEVER_MIND, NOT_BOUGHT)


def wishes(text: str) -> bool:
    """Whether they plainly want to save, or ask about or plan a purchase."""
    return bool(_WISH.search(plain(text)) or _ASK_BUY.search(plain(text)))


def may_wish(text: str) -> bool:
    return bool(_MAY_WISH.search(plain(text)) or _ASK_BUY.search(plain(text)))


def names_a_goal(text: str) -> bool:
    return bool(_GOAL.search(plain(text)))


def names_a_box(text: str) -> bool:
    """Whether it has a word for the gullak itself, which one can also buy."""
    return bool(_BOX.search(plain(text)))


def _alone(signs: re.Pattern, text: str) -> bool:
    return bool(signs.fullmatch(" ".join(plain(text).replace("’", "'").strip(" .,!।?").split())))


def never_mind(text: str) -> bool:
    return _alone(_NEVER_MIND, text)


def was_not_bought(text: str) -> bool:
    return _alone(_NOT_BOUGHT, text)


def wish_start(text: str) -> int | None:
    """Where a wish starts in normalized text, including an English modal before the verb."""
    return min((m.start() for pattern in (_WISH, _ASK_BUY) if (m := pattern.search(text))), default=None)
