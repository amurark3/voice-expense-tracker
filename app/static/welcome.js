// Like the language names, these words are needed before a language file can be loaded.
import { byId } from './dom.js';
import { htmlLang, LANGUAGES } from './languages.js';

const greetings = {
  'en-IN': ['Track expenses by voice.', 'Speak in any of 11 languages. Hear where your money went each week.',
    'Get started', 'Choose your language'],
  'hi-IN': ['बोलकर खर्च लिखें।', '11 में से किसी भी भाषा में बोलें। हर हफ़्ते सुनें कि पैसे कहाँ खर्च हुए।',
    'शुरू करें', 'अपनी भाषा चुनें'],
  'bn-IN': ['মুখে বলেই খরচ লিখুন।', '১১টি ভাষার যেকোনো একটিতে বলুন। প্রতি সপ্তাহে শুনুন কোথায় কত খরচ হয়েছে।',
    'শুরু করুন', 'আপনার ভাষা বেছে নিন'],
  'mr-IN': ['बोलून खर्च नोंदवा.', '११ पैकी कोणत्याही भाषेत बोला. दर आठवड्याला कुठे किती खर्च झाला ते ऐका.',
    'सुरू करा', 'तुमची भाषा निवडा'],
  'te-IN': ['మాట్లాడి ఖర్చులు నమోదు చేయండి.', '11 భాషల్లో ఏదైనా ఒక భాషలో చెప్పండి. ప్రతి వారం ఎక్కడ ఎంత ఖర్చయిందో వినండి.',
    'ప్రారంభించండి', 'మీ భాష ఎంచుకోండి'],
  'ta-IN': ['பேசியே செலவுகளைப் பதிவு செய்யுங்க.', '11 மொழிகளில் எதில் வேண்டுமானாலும் பேசுங்க. வாரம் தோறும் எதற்கு எவ்வளவு செலவானதுன்னு கேளுங்க.',
    'தொடங்கலாம்', 'உங்க மொழியைத் தேர்ந்தெடுங்க'],
  'gu-IN': ['બોલીને ખર્ચ નોંધો.', '11માંથી કોઈ પણ ભાષામાં બોલો. દર અઠવાડિયે ક્યાં કેટલો ખર્ચ થયો તે સાંભળો.',
    'શરૂ કરો', 'તમારી ભાષા પસંદ કરો'],
  'kn-IN': ['ಮಾತಾಡಿ ಖರ್ಚು ದಾಖಲಿಸಿ.', '11 ಭಾಷೆಗಳಲ್ಲಿ ಯಾವುದಾದರೂ ಒಂದರಲ್ಲಿ ಹೇಳಿ. ಪ್ರತಿ ವಾರ ಎಲ್ಲಿ ಎಷ್ಟು ಖರ್ಚಾಯಿತು ಅಂತ ಕೇಳಿ.',
    'ಶುರು ಮಾಡಿ', 'ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ'],
  'ml-IN': ['പറഞ്ഞ് ചെലവ് രേഖപ്പെടുത്തൂ.', '11 ഭാഷകളിൽ ഏതിലും സംസാരിക്കാം. ഓരോ ആഴ്ചയും എവിടെ എത്ര ചെലവായി എന്ന് കേൾക്കാം.',
    'തുടങ്ങാം', 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ'],
  'pa-IN': ['ਬੋਲ ਕੇ ਖ਼ਰਚਾ ਲਿਖੋ।', '11 ਵਿੱਚੋਂ ਕਿਸੇ ਵੀ ਭਾਸ਼ਾ ਵਿੱਚ ਬੋਲੋ। ਹਰ ਹਫ਼ਤੇ ਸੁਣੋ ਕਿ ਕਿੱਥੇ ਕਿੰਨਾ ਖ਼ਰਚਾ ਹੋਇਆ।',
    'ਸ਼ੁਰੂ ਕਰੋ', 'ਆਪਣੀ ਭਾਸ਼ਾ ਚੁਣੋ'],
  'od-IN': ['କହିକି ଖର୍ଚ୍ଚ ଲେଖନ୍ତୁ।', '୧୧ଟି ଭାଷାରୁ ଯେକୌଣସି ଭାଷାରେ କୁହନ୍ତୁ। ପ୍ରତି ସପ୍ତାହରେ କେଉଁଠି କେତେ ଖର୍ଚ୍ଚ ହେଲା ଶୁଣନ୍ତୁ।',
    'ଆରମ୍ଭ କରନ୍ତୁ', 'ନିଜ ଭାଷା ବାଛନ୍ତୁ'],
};

// A hint for this page only. Never set the book's language from the browser.
export function prepareWelcome() {
  const offered = new Map(LANGUAGES.map(({ code }) => [htmlLang(code).split('-')[0], code]));
  const code = navigator.languages.map((tag) => offered.get(tag.split('-')[0])).find(Boolean) ?? 'en-IN';
  const [title, detail, action, picker] = greetings[code];
  byId('picker').lang = htmlLang(code);
  byId('welcome-title').textContent = title;
  byId('welcome-detail').textContent = detail;
  byId('welcome-action').textContent = action;
  byId('picker-title').textContent = picker;
}
