"""What a habit is never about: drink, tobacco, betting, health, faith, family and what one has to pay.

Whole words in any script. A shop such as "Maa Tara Sweets" is left out with them, because a finding too few does no harm.
"""
from functools import lru_cache

from app.wording import WORD, plain

_WORDS = """
alcohol beer wine whisky whiskey rum vodka liquor bar drinks tobacco smoking cigarettes cigarette bidi paan gutka
hospital doctor medicine pharmacy health medical school tuition uniform fees loan emi rent bills bill electricity
temple faith church mosque puja pooja charity donation gift gifts family parents mom dad mother father support
groceries grocery instamart zepto blinkit ration kirana savings sip insurance petrol diesel
शराब दारू बीयर बियर सिगरेट तंबाकू तम्बाकू दवा पूजा मंदिर किराया राशन स्कूल फीस उपहार तबाकू दारू औषध
মদ বিয়ার সিগারেট তামাক ওষুধ পুজো பள்ளி மது பீர் சிகரெட் புகையிலை மருந்து பூஜை
మద్యం బీర్ సిగరెట్ పొగాకు మందులు పూజ દારૂ બીયર સિગારેટ તમાકુ દવા પૂજા
ಮದ್ಯ ಬಿಯರ್ ಸಿಗರೇಟ್ ತಂಬಾಕು ಔಷಧ ಪೂಜೆ മദ്യം ബിയർ സിഗരറ്റ് പുകയില മരുന്ന് പൂജ
ਸ਼ਰਾਬ ਬੀਅਰ ਸਿਗਰਟ ਤੰਬਾਕੂ ਦਵਾਈ ਪੂਜਾ ମଦ ବିୟର ସିଗାରେଟ ତମାଖୁ ଔଷଧ ପୂଜା

daru daaru sharab sharaab beers wines whiskies vodkas rums gin brandy scotch tequila champagne toddy tadi theka thekaa pub pubs booze
kingfisher budweiser heineken tuborg carlsberg bacardi smirnoff breezer bira marlboro
bidis beedi beedis biri cigs cig sutta hookah hukka shisha vape vapes gutkha khaini zarda cigar cigars
lottery satta matka betting gambling casino rummy poker dream11 my11circle
doctors dr clinic medicines meds dawai dawa davai dawaai injection vaccine therapy therapist surgery dentist dental
pregnancy condom condoms contraceptive contraceptives sanitary tampons diaper diapers
mandir masjid gurudwara gurdwara dargah prasad prasadam bhog langar daan dakshina chanda zakat sadaqah tithe pooja havan
maa ma mummy mumma mommy mum amma papa pappa daddy appa baba baapu bapu parent wife wifes husband son sons daughter daughters
kid kids child children baby babies brother brothers sister sisters bhai bhaiya behen bahan didi beta beti bacche bachche bachchon bacchon
biwi pati patni dada dadi nana nani grandma grandpa grandmother grandfather uncle aunty auntie
वाइन वाईन ठेका ठेके व्हिस्की विस्की रम वोडका ब्रांडी ताड़ी मद्य पब सिगरेटें सिगारेट बीड़ी बिड़ी बीडी विडी हुक्का गुटखा खैनी ज़र्दा जर्दा पान तंबाखू
लॉटरी सट्टा जुआ जुगार मटका डॉक्टर डाक्टर दवाई दवाइयाँ दवाइयां दवाएँ दवाखाना अस्पताल क्लिनिक इलाज इंजेक्शन टीका औषधे औषधं गोळ्या रुग्णालय कंडोम सैनिटरी डायपर
मन्दिर मस्जिद गुरुद्वारा दरगाह प्रसाद भोग लंगर दान दक्षिणा चंदा चन्दा ज़कात जकात हवन देणगी वर्गणी
माँ मां मम्मी मम्मा अम्मा पापा पिता पिताजी माता बाबा दादा दादी नाना नानी पत्नी पति बीवी बेटा बेटी बेटे बच्चा बच्चे बच्चों भाई बहन दीदी भैया
आई आईची आईचा आईचे आईला आईसाठी बाबांचा बाबांची बाबांसाठी मुलगा मुलगी मुले मुलं मुलांचे मुलांची मुलांना मुलांसाठी बायको बायकोची नवरा नवऱ्याचा भाऊ बहीण आजी आजोबा बाळ
দারু মদের ওয়াইন হুইস্কি রাম ভদকা তাড়ি পাব বিড়ি হুঁকা গুটখা জর্দা খৈনি পান লটারি জুয়া সাট্টা
ডাক্তার ডাক্তারের ঔষধ ওষুধের হাসপাতাল ক্লিনিক চিকিৎসা ইনজেকশন কন্ডোম ডায়াপার পূজা পূজার পুজোর মন্দির মসজিদ প্রসাদ ভোগ দান চাঁদা দক্ষিণা যাকাত
মা মায়ের মাকে বাবা বাবার আম্মু আব্বু বউ বউয়ের স্ত্রী স্বামী ছেলে ছেলের মেয়ে মেয়ের বাচ্চা বাচ্চার বাচ্চাদের ভাই ভাইয়ের বোন বোনের দাদা দিদি ঠাকুমা
மதுபானம் சாராயம் கள்ளு கள் ஒயின் வைன் விஸ்கி ரம் பிராந்தி டாஸ்மாக் பப் பீடி சிகரெட்டு குட்கா ஹூக்கா பான் லாட்டரி சூதாட்டம்
மருத்துவர் டாக்டர் மருந்துகள் மாத்திரை மருத்துவமனை கிளினிக் சிகிச்சை ஊசி ஆணுறை டயப்பர் கோயில் கோவில் மசூதி பிரசாதம் நன்கொடை தானம் காணிக்கை அர்ச்சனை
அம்மா அம்மாவுக்கு அம்மாவின் அப்பா அப்பாவுக்கு அப்பாவின் மனைவி மனைவிக்கு கணவர் கணவருக்கு மகன் மகனுக்கு மகள் மகளுக்கு குழந்தை குழந்தைக்கு குழந்தைகள் குழந்தைகளுக்கு
பிள்ளை பிள்ளைகள் பிள்ளைகளுக்கு அண்ணன் தம்பி அக்கா தங்கை தங்கச்சி பாட்டி தாத்தா
మందు మద్యపానం సారా కల్లు వైన్ విస్కీ రమ్ బ్రాందీ పబ్ బీడీ బీడీలు సిగరెట్లు గుట్కా హుక్కా పాన్ లాటరీ జూదం
డాక్టర్ వైద్యుడు మందుబిళ్ళలు మాత్రలు ఆసుపత్రి ఆస్పత్రి క్లినిక్ చికిత్స ఇంజెక్షన్ కండోమ్ డైపర్ గుడి దేవాలయం మసీదు ప్రసాదం విరాళం దానం దక్షిణ కానుక
అమ్మ అమ్మకు అమ్మకి నాన్న నాన్నకు నాన్నకి భార్య భార్యకు భర్త భర్తకు కొడుకు కూతురు కూతురికి పిల్లలు పిల్లల పిల్లలకు పిల్లలకి పాప బాబు అన్న తమ్ముడు అక్క చెల్లి అమ్మమ్మ తాతయ్య
શરાબ વાઇન વ્હિસ્કી રમ વોડકા તાડી પબ બીડી સિગરેટ હુક્કો ગુટખા પાન લોટરી જુગાર સટ્ટો
ડૉક્ટર ડોક્ટર દવાઓ દવાખાનું હોસ્પિટલ ક્લિનિક સારવાર ઇન્જેક્શન કોન્ડોમ ડાયપર મંદિર મસ્જિદ પ્રસાદ દાન દક્ષિણા ફાળો
મમ્મી મમ્મીની મમ્મીનો મમ્મીના મમ્મીનું મમ્મીને પપ્પા પપ્પાની પપ્પાનો પપ્પાને બા બાપુજી પત્ની પતિ દીકરો દીકરી દીકરાના દીકરીના બાળક બાળકો બાળકોના બાળકોની છોકરાઓ ભાઈ બહેન દાદા દાદી
ಮದ್ಯಪಾನ ಸಾರಾಯಿ ಹೆಂಡ ಶೇಂದಿ ವೈನ್ ವಿಸ್ಕಿ ರಮ್ ಬ್ರಾಂಡಿ ಪಬ್ ಬೀಡಿ ಸಿಗರೇಟು ಗುಟ್ಕಾ ಹುಕ್ಕಾ ಪಾನ್ ಲಾಟರಿ ಜೂಜು
ವೈದ್ಯರು ವೈದ್ಯ ಡಾಕ್ಟರ್ ಡಾಕ್ಟರು ಔಷಧಿ ಮಾತ್ರೆ ಆಸ್ಪತ್ರೆ ಕ್ಲಿನಿಕ್ ಚಿಕಿತ್ಸೆ ಇಂಜೆಕ್ಷನ್ ಕಾಂಡೋಮ್ ಡೈಪರ್ ದೇವಸ್ಥಾನ ದೇವಾಲಯ ಮಸೀದಿ ಪ್ರಸಾದ ದೇಣಿಗೆ ದಾನ ದಕ್ಷಿಣೆ ಕಾಣಿಕೆ ಪೂಜೆಗೆ
ಅಮ್ಮ ಅಮ್ಮನ ಅಮ್ಮನಿಗೆ ಅಪ್ಪ ಅಪ್ಪನ ಅಪ್ಪನಿಗೆ ಹೆಂಡತಿ ಹೆಂಡತಿಗೆ ಗಂಡ ಗಂಡನಿಗೆ ಮಗ ಮಗನ ಮಗನಿಗೆ ಮಗಳು ಮಗಳ ಮಗಳಿಗೆ ಮಗು ಮಗುವಿನ ಮಕ್ಕಳು ಮಕ್ಕಳ ಮಕ್ಕಳಿಗೆ ಅಣ್ಣ ತಮ್ಮ ಅಕ್ಕ ತಂಗಿ ಅಜ್ಜಿ ಅಜ್ಜ
മദ്യപാനം കള്ള് ചാരായം വൈൻ വിസ്കി റം ബ്രാണ്ടി പബ് ബീഡി സിഗററ്റ് ഗുട്ക ഹുക്ക പാൻ ലോട്ടറി ചൂതാട്ടം
ഡോക്ടർ വൈദ്യൻ മരുന്നുകൾ ഗുളിക ആശുപത്രി ക്ലിനിക് ചികിത്സ കുത്തിവയ്പ് കോണ്ടം ഡയപ്പർ ക്ഷേത്രം അമ്പലം പള്ളി പ്രസാദം സംഭാവന ദാനം ദക്ഷിണ വഴിപാട് നേർച്ച
അമ്മ അമ്മയുടെ അമ്മയ്ക്ക് അമ്മക്ക് അച്ഛൻ അച്ഛന്റെ അച്ഛന് ഭാര്യ ഭാര്യയ്ക്ക് ഭർത്താവ് മകൻ മകന് മകൾ മകൾക്ക് കുട്ടി കുട്ടികൾ കുട്ടികളുടെ കുട്ടികൾക്ക് കുഞ്ഞ് കുഞ്ഞിന് ചേട്ടൻ അനിയൻ ചേച്ചി അനിയത്തി
ਦਾਰੂ ਵਾਈਨ ਵਿਸਕੀ ਰਮ ਠੇਕਾ ਪੱਬ ਬੀੜੀ ਸਿਗਰੇਟ ਹੁੱਕਾ ਗੁਟਖਾ ਜ਼ਰਦਾ ਪਾਨ ਲਾਟਰੀ ਜੂਆ ਸੱਟਾ
ਡਾਕਟਰ ਦਵਾਈਆਂ ਦਵਾ ਹਸਪਤਾਲ ਕਲੀਨਿਕ ਇਲਾਜ ਟੀਕਾ ਕੰਡੋਮ ਡਾਇਪਰ ਗੁਰਦੁਆਰਾ ਗੁਰਦੁਆਰੇ ਮੰਦਰ ਮਸਜਿਦ ਪ੍ਰਸ਼ਾਦ ਪ੍ਰਸਾਦ ਲੰਗਰ ਦਾਨ ਚੰਦਾ ਦਸਵੰਧ
ਮਾਂ ਮੰਮੀ ਪਾਪਾ ਡੈਡੀ ਬਾਪੂ ਬੇਬੇ ਪਤਨੀ ਪਤੀ ਪੁੱਤ ਪੁੱਤਰ ਧੀ ਬੇਟਾ ਬੇਟੀ ਬੱਚਾ ਬੱਚੇ ਬੱਚਿਆਂ ਭਰਾ ਭੈਣ ਦਾਦਾ ਦਾਦੀ ਨਾਨਾ ਨਾਨੀ
ଦାରୁ ମଦ୍ୟ ୱାଇନ ହ୍ୱିସ୍କି ରମ ତାଡ଼ି ପବ ବିଡ଼ି ହୁକା ଗୁଟଖା ଜର୍ଦା ଖଇନି ପାନ ଲଟେରୀ ଜୁଆ
ଡାକ୍ତର ଡାକ୍ତରଖାନା ଡାକ୍ତରଙ୍କ ବଟିକା ହସ୍ପିଟାଲ କ୍ଲିନିକ ଚିକିତ୍ସା ଇଞ୍ଜେକ୍ସନ କଣ୍ଡୋମ ଡାଇପର ମନ୍ଦିର ମସଜିଦ ପ୍ରସାଦ ଭୋଗ ଦାନ ଚାନ୍ଦା ଦକ୍ଷିଣା
ମା ମାଆ ମାଆଙ୍କ ମାଙ୍କ ବାପା ବାପାଙ୍କ ସ୍ତ୍ରୀ ସ୍ୱାମୀ ପୁଅ ପୁଅର ଝିଅ ଝିଅର ପିଲା ପିଲାଙ୍କ ପିଲାମାନଙ୍କ ଛୁଆ ଭାଇ ଭଉଣୀ ଜେଜେ ଜେଜେମା
"""
# Two words that only together are a brand. Alone, each is an ordinary word.
_PAIRS = {tuple(plain(pair).split("_")) for pair in """old_monk black_label royal_stag blenders_pride magic_moments
white_mischief gold_flake classic_milds navy_cut pan_masala blood_test""".split()}
_ONE = {word for word in plain(_WORDS).split() if "_" not in word}


@lru_cache(maxsize=20000)
def private(text):
    """text: a name and its category, as plain() gives them."""
    words = WORD.findall(text)
    return not _ONE.isdisjoint(words) or any(pair in _PAIRS for pair in zip(words, words[1:]))
