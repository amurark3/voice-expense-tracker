"""Whether what the person called a thing is only the name of its entry: with a grammatical ending, in other letters, or
with words that name nothing. What code cannot tell is left to Prism."""
import re

from app.letters import block_of, latin, single, sounds, spellings
from app.names import same_words
from app.number_words import number_words
from app.plain_words import PLAIN
from app.speech import in_order, is_day, is_money

# Endings of a name, by script. They only say what is done with the thing or that it is one or many.
_ENDINGS = {
    0x0900: "ा ी े ों ें च्या चा ची चे चं चें ला ने नी स ना त मध्ये वर साठी साठीचे",
    0x0980: "র ের য়ের এর টা টার টাকে টি টির টির কে রে য় ে তে গুলো গুলোর গুলি গুলির গুলোকে টুকু টুকুর য়",
    0x0A00: "ਾਂ ਾ ੇ ੀ ਆਂ ਨੂੰ ਦਾ ਦੀ ਦੇ",
    0x0A80: "નો ની નું ના નાં ને માં થી નુ ઓ ે ો ા ી ું",
    0x0B00: "ର ରର ଟା ଟି ଟାର ଟିର ଟାକୁ ଟିକୁ କୁ ରେ ଗୁଡ଼ା ଗୁଡ଼ାକ ଗୁଡ଼ିକ ଗୁଡ଼ିକର ଗୁଡ଼ିକୁ ଟାରେ",
    0x0B80: "ை யை வை ய வ க்கு க்கான ுக்கு ுக்கான யுக்கு வுக்கு வுக்கான யோட வோட ோட ின் யின் வின் ல ில் யில் வில் த்தை த்துக்கு த்தோட த்தின் "
            "த்துல த்த கள் களை களுக்கு ுகள் ுகளை ுகளுக்கு",
    0x0C00: "ని ను కి కు కోసం లో ది వి ల లు లకి లకు లని లను పై యొక్క ం ాన్ని ానికి",
    0x0C80: "ಯ ಯನ್ನು ಯನ್ನ ಗೆ ಕ್ಕೆ ಯದ್ದು ಯದು ದ ದ್ದು ನ್ನು ನ್ನ ವನ್ನು ವನ್ನ ವಿನ ವಿಗೆ ಿನ ಿಗೆ ಿಂದ ಿನದು ಅನ್ನು ಗಳ ಗಳು ಗಳನ್ನು ಗಳಿಗೆ ನ ುಗಳ ುಗಳು ುಗಳನ್ನು ುಗಳಿಗೆ",
    0x0D00: "യുടെ യ്ക്ക് യ്ക്കു ക്ക് യെ യിൽ വിന്റെ വിന് വിനെ ിന്റെ ിന് ിനെ ിനു ന്റെ ന് നെ ുടെ ത്തിന്റെ ത്തിന് കൾ കളുടെ കൾക്ക് ുകൾ ുകളുടെ ുകൾക്ക് "
            "കളെ ുകളെ യ്ക്കുള്ള ിനുള്ള"}
# The same in Latin letters, as latin() spells them. A shorter name would too easily become another word.
_LATIN_ENDINGS = {"er", "r", "ta", "tar", "ti", "ke", "gulo", "la", "ca", "ci", "ce", "cya", "na", "ni", "no", "nu", "ne", "ku", "ki",
                  "ka", "ra", "ai", "yai", "ikku", "ukku", "aiku", "aiya", "ani", "nu", "lo", "di", "ina", "ige", "ge", "ke", "anu",
                  "yude", "ude", "inte", "inu", "ikk", "iku", "uku", "yk", "yku", "ku", "ine", "e", "a"}
_SHORTEST = 4
_PARTICLES = frozenset(in_order(
    "er ta ti ra r da di na no ni nu cha chi che la ku ki ge ne nu tar ar ah ko ka ke se के का की को चा ची चे ला ने টা টি এর র নো ની ને ના "
    "ਦਾ ਦੀ ਦੇ ନୂଁ ର ଟା କୁ"))
_PRICE = frozenset(in_order(
    "paisa paise paison money price cost rate daam dam amount bill पैसा पैसे दाम कीमत रेट रक्कम किंमत दर দাম পয়সা টাকা காசு விலை பணம் ధర డబ్బు "
    "డబ్బులు ಹಣ ಬೆಲೆ ವೆಚ್ಚ വില പൈസ കാശ് ભાવ પૈસા કિંમત ਪੈਸੇ ਰਕਮ ਕੀਮਤ ଦାମ ପଇସା"))
# What one pays for a ride or a show, which is the name of the ride or the show itself.
_FARE = frozenset(in_order("fare fares bhada bhara kiraya भाड़ा भाडा भाडे किराया ভাড়া ভাড়াটা ભાડું ભાડુ ભાડા ਕਿਰਾਇਆ ਭਾੜਾ ଭଡ଼ା ଭଡ଼ାଟା கட்டணம் "
                           "ఛార్జీ చార్జీ ಚಾರ್ಜ್ കൂലി"))
_TICKET = frozenset(in_order("ticket tickets tikat टिकट तिकीट टिकिट টিকিট টিকেট ਟਿਕਟ ટિકિટ ଟିକେଟ டிக்கெட் టికెట్ టిక్కెట్ ಟಿಕೆಟ್ ടിക്കറ്റ്"))
_FARES = {"local_travel": _FARE | _TICKET, "trips": _FARE | _TICKET, "entertainment": _TICKET}
# The words for "expense" and "entry", which people also write in Latin letters: "kharchu", "selavu", "khoroch".
_EXPENSE = [spellings(word) for word in "खर्च खर्चा खरचा খরচ খরচটা খরচা செலவு செலவ ఖర్చు ಖರ್ಚು ಖರ್ಚನ್ನು ചെലവ് ചിലവ് ખર્ચ ખર્ચો ਖਰਚਾ ਖਰਚ ଖର୍ଚ୍ଚ ଖର୍ଚ୍ଚଟା".split()]
_ECHO = {"s", "v", "b", "m", "t", "ph", "f", ""}
_VOWEL = re.compile(r"[aeiouA]")


def says_nothing(word: str, category: str = "") -> bool:
    """Whether a word beside a name names nothing itself. category: that of the entry, since a fare is what a ride costs."""
    if word in PLAIN | _PARTICLES | _PRICE | _FARES.get(category, frozenset()) or is_day(word) or is_money(word) or word.isdigit():
        return True
    return word.isascii() and any(expense.fullmatch(latin(word)) for expense in _EXPENSE)


def _echoes(word: str, before: str) -> bool:
    """Whether a word only repeats the one before it with another first letter, as in "chai-shai"."""
    first, second = (("".join(sounds(one)) if any(map(block_of, one)) else latin(one)) for one in (before, word))
    starts = [_VOWEL.search(one) for one in (first, second)]
    if not all(starts):
        return False
    tails = [one[start.start():] for one, start in zip((first, second), starts)]
    return first != second and tails[0] == tails[1] and len(tails[0]) > 1 and second[:starts[1].start()] in _ECHO


def _bare(given: str, category: str) -> list[str]:
    """What is left of a name without the words that name nothing."""
    words = in_order(given)
    numbers = number_words(given)
    kept = [word for word in words if word not in numbers and not says_nothing(word, category)] or words
    return [word for number, word in enumerate(kept) if not number or not _echoes(word, kept[number - 1])]


def _with_ending(name: str, given: str) -> bool:
    script = next(filter(None, map(block_of, name)), None)
    if script is None or not given.startswith(name[:1]):
        return False
    endings = _ENDINGS[script].split()
    # A last vowel sign gives way to an ending, and a last letter without a vowel loses the sign that says so.
    stems = {name, re.sub(r"[\u094d\u09cd\u0b4d\u0bcd\u0c4d\u0ccd\u0d4d\u0bc1\u0c41\u0cc1\u0d41]$", "", name), re.sub("ம்$", "", name)}
    return any(len(stem) > 1 and given == stem + ending for stem in stems for ending in endings)


def _in_other_letters(name: str, given: str) -> bool:
    own, other = (name, given) if spellings(name) else (given, name)
    pattern = spellings(own)
    if not pattern or spellings(other) or not other.isascii():
        return False
    written = single(latin(other))
    if len(written) < 3:
        return False
    if pattern.fullmatch(written):
        return True
    joined = other == given and any(len(written) - len(ending) >= _SHORTEST and written.endswith(ending)
                                    and pattern.fullmatch(written[:-len(ending)]) for ending in _LATIN_ENDINGS)
    return joined or other == name and any(pattern.fullmatch(written) for pattern in _without_ending(given))


def _without_ending(word: str) -> list[re.Pattern]:
    """The spellings of a word of an Indian script without each ending that it may have."""
    script = next(filter(None, map(block_of, word)), None)
    bases = [word[:-len(ending)] for ending in _ENDINGS[script].split() if word.endswith(ending) and len(word) - len(ending) > 1]
    return [spellings(base) for base in bases]


def _same_word(name: str, given: str) -> bool:
    return name == given or _with_ending(name, given) or _in_other_letters(name, given)


def is_called(name: str, given: str, category: str = "") -> bool:
    """Whether the words given are this name and nothing more."""
    sought, words = in_order(name), _bare(given, category)
    if not sought or not words:
        return False
    if same_words(name, given) or same_words(name, " ".join(words)):
        return True
    return len(sought) == len(words) and all(map(_same_word, sought, words))
