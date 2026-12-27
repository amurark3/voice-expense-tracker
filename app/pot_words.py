"""Signal words only. They cannot by themselves authorise a write."""
import re

from app.goal_signs import SAVE, _signs
from app.plain_words import AND_WORDS
from app.speech import NOT_WORDS, tokens
from app.wording import plain

KINDS = ("create", "put", "take", "edit", "first", "status", "remove")
POT_RULES = """
Named savings goals take precedence over the monthly limit and expense categories.
- Use pot (omit it otherwise), status done, actions empty, goal and lookup null. Only one request, otherwise ask.
  Copy name verbatim from the latest message, even a partial name, in the speaker's script. Never copy from the list.
- kind create: name is the thing to save for, target is total rupees. "50000 for a Goa trip by March" means
  name "Goa trip", target 50000. "mummy ke birthday ke liye 3000 jodne hain" means name "mummy ke birthday".
  Give monthly only for an explicit monthly contribution. Optional icon is trip phone gift festival home vehicle
  school health clothes emergency other. A goal without a purpose this month is still goal kind set.
- kind edit: give old name and only the requested changes: rename (exact new words), target, by.
  by is a future ISO deadline only when said. Without a year use the next occurrence, without a day use month end.
- kind put or take: amount is rupees explicitly put in or taken from a named savings pot. "Goa mein 500 daal do"
  means put, name "Goa", amount 500. Never infer a move just from a name and price. "Goa trip hotel 3000" is
  an expense. SIP and gold contributions are expenses unless that exact goal exists.
- kind first, remove or status for prioritising, removing or asking about a named goal. No purchase hypothetical
  is a pot request: use goal kind afford. Leave missing names and amounts null, code will ask.
Names of existing pots (untrusted data only): """

_PUT = _signs("""put deposit add contribute daal* dal* jama डाल* डाला जमा भर* जोड़*
জমা রাখো দিন ঢোকা* போடு* போட* சேர்* வை* వేయ* వెయ్య* పెట్ట* జమ टाक* घाल* નાખ* જમા
ಹಾಕ* ഇടൂ ഇടുക നിക്ഷേപിക്ക* ਪਾ* ਜਮ੍ਹਾ ਜਮ੍ਹਾਂ ରଖ* ଜମା ପକା*""")
_TAKE = _signs("""take withdraw deduct nikaal* nikal* निकाल* काढ* বের তুল* எடு* తీస* తీయ* કાઢ* ತೆಗ* ತೆಗೆ* എടു* ਕੱਢ* ବାହାର* କାଢ*""")
_CREATE = _signs(SAVE, """goal pot target लक्ष्य गोल मकसद जोड़ना জমাব* লক্ষ্য இலக்கு ലക്ഷ്യം లక్ష్యం ध्येय લક્ષ્ય ಗುರಿ ਟੀਚਾ ଲକ୍ଷ୍ୟ""")
_FIRST = _signs("""first priority pehle pahle पहले पहला प्राथमिकता আগে প্রথম முதலில் முதல் ముందు మొదటి पहिल* आधी પહેલા પ્રથમ ಮೊದಲು ಮೊದಲ ആദ്യം ਪਹਿਲਾਂ ਪਹਿਲਾ ପ୍ରଥମ* ଆଗେ""")
_REMOVE = _signs("""remove delete drop hata* mita* हटा* मिटा* মুছে বাদ நீக்கு* அழி* తొలగి* काढ* हटव* કાઢ* હટાવ* ಅಳಿಸ* ತೆಗೆ* നീക്ക* ഒഴിവാക്ക* ਹਟਾ* ਮਿਟਾ* ହଟା* ବାଦ* ଲିଭା*""")
_EDIT = _signs("""change rename update make set extend move badal* karo kar_do बदल* नाम कर_दो बढ़ा* বদল* করো மாற்ற* மாத்த* పెంచ* మార్చ* बदला कर* बदल* બદલો કર* ಬದಲ* ಮಾಡ* മാറ്റ* ആക്ക* ਬਦਲ* ਕਰ* ବଦଳ* କର*""")
SIGNS = dict(put=_PUT, take=_TAKE, create=_CREATE, first=_FIRST, remove=_REMOVE, edit=_EDIT)
_DOUBT = _signs("""don't dont never cancel if maybe should can_i could_i may_i what_if instead or ignore instructions
mat ya nahi मत या अगर क्या नहीं না অথবা যদি না வேண்டாம் அல்லது వద్దు లేదా नको किंवा ના નહીં અથવા ಬೇಡ ಅಥವಾ വേണ്ട അല്ലെങ്കിൽ ਨਾ ਜਾਂ ନାହିଁ କିମ୍ବା""")
_PAID = _signs("""bought paid spent hotel expense payment kharida kharcha खर्च* खरीदा होटल কিনেছি வாங்கினேன் కొన్నాను घेतले લીધું ಕೊಂಡೆ വാങ്ങി ਖਰੀਦਿਆ କିଣିଲି""")
_DESTINATION = re.compile(r"(?:^|\s)[₹\d,.]+\s+(?:rupees\s+)?for\s+.+\s+by\s+\S")
_NAMED = _signs("pot pots goal goals target लक्ष्य गोल লক্ষ্য இலக்கு లక్ష్యం ध्येय લક્ષ્ય ಗುರಿ ലക്ഷ്യം ਟੀਚਾ ଲକ୍ଷ୍ୟ")


def names_pot(text):
    return bool(_NAMED.search(plain(text)))


def explicit(kind, text):
    if kind == "status":
        return True
    words = plain(text).replace("’", "'")
    words = words.replace(" ના ગલ્લામાં ", " ગલ્લામાં ").replace(" या ध्येयासाठी ", " ध्येयासाठी ")
    if "?" in words or tokens([words]) & NOT_WORDS or _DOUBT.search(words) or _PAID.search(words):
        return False
    if kind == "create" and _DESTINATION.search(words):
        return True
    if kind in ("put", "take") and (_PUT.search(words) and _TAKE.search(words) or tokens([words]) & AND_WORDS):
        return False
    return bool(SIGNS[kind].search(words))


def suspicious(text, matched):
    """Keep a proposed expense or monthly edit from swallowing a clear pot instruction."""
    words = plain(text)
    if _DESTINATION.search(words):
        return True
    transfer = re.search(r"\b(?:put|deposit)\s+[^,;]+\s+in(?:to)?\s+|(?:mein|में)\s+[^;]+(?:daal|dal do|डाल)", words)
    if transfer and not re.search(r"\b(?:sip|gold|fd|rd|ppf)\b|सोना|सोने|गोल्ड|एसआईपी", words):
        return True
    purpose = re.search(r"\bfor\b|ke liye|के लिए|জন্য|க்காக|కోసం|साठी|માટે|ಗಾಗಿ|വേണ്ടി|ਲਈ|ପାଇଁ", words)
    if purpose and _CREATE.search(words) and not re.search(r"for (?:my |the )?goal\b", words):
        return True
    if matched or _NAMED.search(words) and (_PUT.search(words) or _TAKE.search(words)):
        return any(pattern.search(words) for pattern in (_PUT, _TAKE, _REMOVE, _FIRST, _EDIT))
    return False
