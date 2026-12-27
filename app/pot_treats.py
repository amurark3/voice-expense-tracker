"""Whole merchant names only. A familiar brand in a longer description isn't enough."""
import re

from app.story import TREATS
from app.wording import plain

_SNACKS = set(plain("""
chai tea coffee samosa pizza burger chips popcorn chocolate pastry movie movies soda cake biscuit biscuits
चाय कॉफी समोसा पिज़्ज़ा फिल्म चहा सामोसा চা কফি সিঙ্গারা தேநீர் டீ காபி சமோசா టీ కాఫీ సమోసా ચા કોફી સમોસા
ಚಹಾ ಕಾಫಿ ಸಮೋಸಾ ചായ കാപ്പി സമോസ ਚਾਹ ਕੌਫੀ ਸਮੋਸਾ ଚା କଫି ସିଙ୍ଗଡ଼ା
""").split()) | {"ice cream", "cold coffee", "masala chai", "vada pav", "pani puri", "movie tickets"}

# Group statement spellings and spoken versions of the same shop, retaining the user's label for display.
_NAMES = """
swiggy स्विगी स्विग्गी स्विग्गि स्विगि সুইগি সুইগ্গি স্বিগি স্বিগ্গি ஸ்விக்கி ஸ்விகி ஸ்விக்கீ
swiggy స్విగ్గీ స్విగ్గి స్విగీ સ્વિગી સ્વિગ્ગી ಸ್ವಿಗ್ಗಿ ಸ್ವಿಗಿ സ്വിഗ്ഗി സ്വിഗി ਸਵਿਗੀ ਸਵਿੱਗੀ ਸ੍ਵਿਗੀ ସ୍ୱିଗି ସ୍ଵିଗି ସ୍ୱିଗ୍ଗି
zomato ज़ोमैटो जोमैटो जोमेटो ज़ोमेटो जोमॅटो झोमॅटो ज़ोमाटो जोमाटो জোম্যাটো জোমাটো জোমেটো ஸொமாட்டோ ஜொமேட்டோ ஜோமேட்டோ ஸோமாட்டோ சோமாட்டோ ஜொமாட்டோ ஜோமாட்டோ
zomato జొమాటో జొమాటొ జోమాటో జొమేటో ઝોમેટો ઝોમાટો જોમેટો જોમાટો ಜೊಮಾಟೊ ಜೊಮ್ಯಾಟೊ ಜೊಮಾಟೋ ಜೋಮಾಟೋ ಜೋಮ್ಯಾಟೋ സൊമാറ്റോ സോമാറ്റോ
zomato സൊമാട്ടോ സൊമാറ്റൊ സൊമേറ്റോ ਜ਼ੋਮੈਟੋ ਜੋਮੈਟੋ ਜ਼ੋਮਾਟੋ ਜੋਮਾਟੋ ଜୋମାଟୋ ଜୋମାଟ ଜୋମାଟୋ ଜୋମେଟୋ
cafe café कैफे कॅफे ক্যাফে கஃபே కేఫ్ કેફે ಕೆಫೆ കഫേ ਕੈਫੇ କੈਫ਼ੇ କାଫେ କାଫି
starbucks tata_starbucks starbucks_coffee स्टारबक्स স্টারবাকস ஸ்டார்பக்ஸ் స్టార్‌బక్స్ સ્ટારબક્સ ಸ್ಟಾರ್ಬಕ್ಸ್ സ്റ്റാർബക്സ് ਸਟਾਰਬਕਸ ଷ୍ଟାରବକ୍ସ
dominos डोमिनोज डोमिनोज़ ডমিনোজ ডোমিনোজ டொமினோஸ் డొమినోస్ ડોમિનોઝ ಡೊಮಿನೋಸ್ ഡൊമിനോസ് ਡੋਮਿਨੋਜ਼ ଡୋମିନୋସ
kfc केएफसी কেএফসি கேஎஃப்சி కేఎఫ్సీ કેએફસી ಕೆಎಫ್ಸಿ കെഎഫ്സി ਕੇਐਫਸੀ କେଏଫସି
chaayos chayos चायोस
eatsure eat_sure
faasos
foodpanda
behrouz
freshmenu
chai_point
mcdonalds
burger_king
pizza_hut
subway
barista
biryani_blues
box8
mojo_pizza
oven_story
theobroma
tim_hortons
costa_coffee
dunkin
blue_tokai blue_tokai_coffee blue_tokai_coffee_roasters
third_wave_coffee third_wave
cafe_coffee_day café_coffee_day ccd coffee_day कैफे_कॉफी_डे कॅफे_कॉफी_डे ক্যাফে_কফি_ডে கஃபே_காபி_டே కేఫ్_కాఫీ_డే
cafe_coffee_day કેફે_કોફી_ડે ಕೆಫೆ_ಕಾಫಿ_ಡೇ കഫേ_കോഫി_ഡേ ਕੈਫੇ_ਕੌਫੀ_ਡੇ କାଫେ_କଫି_ଡେ
food_delivery food_order online_food_delivery फूड_डिलीवरी फूड_डिलिव्हरी खाना_डिलीवरी ফুড_ডেলিভারি খাবার_ডেলিভারি
food_delivery ஃபுட்_டெலிவரி உணவு_டெலிவரி ఫుడ్_డెలివరీ ఫుడ్_డెలివరి ફૂડ_ડિલિવરી ફૂડ_ડિલીવરી
food_delivery ಫುಡ್_ಡೆಲಿವರಿ ഫുഡ്_ഡെലിവറി ਫੂਡ_ਡਿਲੀਵਰੀ ଫୁଡ୍_ଡେଲିଭରି ଫୁଡ୍_ଡେଲିଭରୀ
"""
_SHOPS = {}
for line in plain(_NAMES).splitlines():
    if line:
        shop, *aliases = line.split()
        for alias in [shop, *aliases]:
            _SHOPS[alias.replace("_", " ")] = shop

_SUFFIX = re.compile(r" (?:pvt ltd|private limited|limited|ltd|foods?|(?:online )?food delivery|delivery|"
                     r"(?:food )?orders?|lunch|dinner|breakfast)$")


def treat(entry):
    if entry.category not in TREATS:
        return None
    name = " ".join(plain(entry.item).split())
    if name in _SNACKS:
        return name
    name = name.replace("’", "").replace("'", "").replace(".", "")
    if name in _SHOPS:
        return _SHOPS[name]
    name = _SUFFIX.sub("", name)
    if name == "dominos pizza":
        return "dominos"
    return _SHOPS.get(name)
