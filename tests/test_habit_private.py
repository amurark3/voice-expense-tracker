"""What a habit may never be about, in every script, and the ordinary names that look alike."""
import pytest

from app.habit_sums import group
from tests.test_habits import cover, expense, report

PRIVATE = """daru|sharab|beers|wines|Kingfisher|Old Monk|toddy|theka|pub|bidis|cigs|sutta|hookah|gutkha|Maa saree|mummy ke kapde
Wine & More|langar|chanda|daan|Condoms|sanitary pads|lottery|Dream11|dawai|doctor uncle|bachchon ke kapde|wife's dress
वाइन|वाईन|ठेका|सिगरेट|बीड़ी|हुक्का|मम्मी के कपड़े|बच्चों के कपड़े|डॉक्टर|दान|लंगर|दवाई|प्रसाद|देशी दारू|आईची साडी|मुलांचे कपडे|औषधे
মদ|সিগারেট|বিড়ি|মায়ের শাড়ি|বাচ্চাদের জামা|ডাক্তার|দান|প্রসাদ|மதுபானம்|சாராயம்|பீடி|அம்மா புடவை|குழந்தை உடை|மருத்துவர்|நன்கொடை
మందు|సారా|బీడీ|అమ్మ చీర|పిల్లల బట్టలు|డాక్టర్|విరాళం|દારૂ|બીડી|મમ્મીની સાડી|બાળકોના કપડાં|ડૉક્ટર|દાન|ಮದ್ಯಪಾನ|ಬೀಡಿ|ಅಮ್ಮನ ಸೀರೆ|ಮಕ್ಕಳ ಬಟ್ಟೆ|ವೈದ್ಯರು|ದೇಣಿಗೆ
മദ്യപാനം|കള്ള്|ബീഡി|അമ്മയുടെ സാരി|കുട്ടികളുടെ ഉടുപ്പ്|ഡോക്ടർ|സംഭാവന|ਸ਼ਰਾਬ|ਬੀੜੀ|ਮੰਮੀ ਦਾ ਸੂਟ|ਬੱਚਿਆਂ ਦੇ ਕੱਪੜੇ|ਡਾਕਟਰ|ਲੰਗਰ|ଦାରୁ|ବିଡ଼ି|ମାଆଙ୍କ ଶାଢ଼ୀ|ପିଲାଙ୍କ ଡ୍ରେସ|ଡାକ୍ତର|ଦାନ
Maa Tara Sweets|Baba Ka Dhaba|chocolate bar""".replace("\n", "|").split("|")
ORDINARY = """winegum|ginger tea|rumali roti|ginger ale|mango shake|pubg skin|Barista|barfi|masala chai|Swiggy|Zomato|Domino's|mall lunch
pani puri|momos|samosa|movie tickets|dahi puri|madras coffee|vada pav|Madurai Mess|dandiya pass|Barbeque Nation|kidney beans wrap|Red Label chai
मसाला चाय|समोसा|मावा कुल्फी|दाल मखनी|दाना पानी रेस्टोरेंट|পিৎজা|চা|মাখন টোস্ট|டீ|மதுரை பரோட்டா|టీ|మందార టీ|ચા|ಚಹಾ|ചായ|ਚਾਹ|ଚା""".replace("\n", "|").split("|")


@pytest.mark.parametrize("name", PRIVATE)
def test_never_a_habit_or_a_nudge(name):
    for category in ("eating_out", "clothes_shopping"):
        assert group(expense(0, 30000, name, category)) is None
    assert not report(cover()+[expense(i, 30000, name) for i in range(0, 28, 3)])["findings"]


@pytest.mark.parametrize("name", ORDINARY)
def test_look_alikes_stay(name):
    assert group(expense(0, 30000, name))
