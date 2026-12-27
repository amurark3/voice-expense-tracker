"""Labels that people have already seen stay understood as spoken answers when the wording changes."""
import pytest

from app.habit_words import purpose

OLD = {
    "trip": "घूमने जाना|ફરવા જવું|ਘੁੰਮਣ ਜਾਣਾ|বেড়াতে যাওয়া|ବୁଲିବାକୁ ଯିବା",
    "emergency": "अचानक ज़रूरत के लिए|अचानक अडचण आल्यास|અચાનક જરૂર પડે ત્યારે|ਅਚਾਨਕ ਲੋੜ ਲਈ|ହଠାତ୍ ଦରକାର ପାଇଁ|ತುರ್ತು ಅಗತ್ಯಕ್ಕೆ",
}


@pytest.mark.parametrize("icon,label", [(icon, name) for icon, names in OLD.items() for name in names.split("|")])
def test_earlier_labels_still_name_a_goal(icon, label):
    assert purpose(label + " 20000") == dict(name=label, target=2000000, icon=icon)
