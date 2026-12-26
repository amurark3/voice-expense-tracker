// Like the language names, these words are needed before a language file can be loaded.
import { byId, el, icon } from './dom.js';
import { htmlLang, LANGUAGES } from './languages.js';

const greetings = {
  'en-IN': {
    title: 'Track expenses by voice.', detail: 'Speak in any of 11 languages. Hear where your money went each week.',
    action: 'Get started', picker: 'Choose your language', confirm: 'Continue in English',
    hint: 'Select one, then continue. You can change it later.',
  },
  'hi-IN': {
    title: 'बोलकर खर्च लिखें।', detail: '11 में से किसी भी भाषा में बोलें। हर हफ़्ते सुनें कि पैसे कहाँ खर्च हुए।',
    action: 'शुरू करें', picker: 'अपनी भाषा चुनें', confirm: 'हिन्दी में आगे बढ़ें',
    hint: 'एक भाषा चुनें और आगे बढ़ें। बाद में इसे बदल सकते हैं।',
  },
  'bn-IN': {
    title: 'মুখে বলেই খরচ লিখুন।', detail: '১১টি ভাষার যেকোনো একটিতে বলুন। প্রতি সপ্তাহে শুনুন কোথায় কত খরচ হয়েছে।',
    action: 'শুরু করুন', picker: 'আপনার ভাষা বেছে নিন', confirm: 'বাংলায় এগিয়ে যান',
    hint: 'একটি ভাষা বেছে নিয়ে এগিয়ে যান। পরে বদলাতে পারবেন।',
  },
  'mr-IN': {
    title: 'बोलून खर्च नोंदवा.', detail: '११ पैकी कोणत्याही भाषेत बोला. दर आठवड्याला कुठे किती खर्च झाला ते ऐका.',
    action: 'सुरू करा', picker: 'तुमची भाषा निवडा', confirm: 'मराठीत पुढे जा',
    hint: 'एक भाषा निवडा आणि पुढे जा. नंतर बदलू शकता.',
  },
  'te-IN': {
    title: 'మాట్లాడి ఖర్చులు నమోదు చేయండి.', detail: '11 భాషల్లో ఏదైనా ఒక భాషలో చెప్పండి. ప్రతి వారం ఎక్కడ ఎంత ఖర్చయిందో వినండి.',
    action: 'ప్రారంభించండి', picker: 'మీ భాష ఎంచుకోండి', confirm: 'తెలుగులో కొనసాగించండి',
    hint: 'ఒక భాషను ఎంచుకుని కొనసాగించండి. తర్వాత మార్చుకోవచ్చు.',
  },
  'ta-IN': {
    title: 'பேசியே செலவுகளைப் பதிவு செய்யுங்க.', detail: '11 மொழிகளில் எதில் வேண்டுமானாலும் பேசுங்க. வாரம் தோறும் எதற்கு எவ்வளவு செலவானதுன்னு கேளுங்க.',
    action: 'தொடங்கலாம்', picker: 'உங்க மொழியைத் தேர்ந்தெடுங்க', confirm: 'தமிழில் தொடரவும்',
    hint: 'ஒரு மொழியைத் தேர்ந்தெடுத்து தொடருங்க. பிறகு மாற்றலாம்.',
  },
  'gu-IN': {
    title: 'બોલીને ખર્ચ નોંધો.', detail: '11માંથી કોઈ પણ ભાષામાં બોલો. દર અઠવાડિયે ક્યાં કેટલો ખર્ચ થયો તે સાંભળો.',
    action: 'શરૂ કરો', picker: 'તમારી ભાષા પસંદ કરો', confirm: 'ગુજરાતીમાં આગળ વધો',
    hint: 'એક ભાષા પસંદ કરીને આગળ વધો. પછી બદલી શકશો.',
  },
  'kn-IN': {
    title: 'ಮಾತಾಡಿ ಖರ್ಚು ದಾಖಲಿಸಿ.', detail: '11 ಭಾಷೆಗಳಲ್ಲಿ ಯಾವುದಾದರೂ ಒಂದರಲ್ಲಿ ಹೇಳಿ. ಪ್ರತಿ ವಾರ ಎಲ್ಲಿ ಎಷ್ಟು ಖರ್ಚಾಯಿತು ಅಂತ ಕೇಳಿ.',
    action: 'ಶುರು ಮಾಡಿ', picker: 'ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ', confirm: 'ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸಿ',
    hint: 'ಒಂದು ಭಾಷೆ ಆರಿಸಿ ಮುಂದುವರಿಸಿ. ನಂತರ ಬದಲಾಯಿಸಬಹುದು.',
  },
  'ml-IN': {
    title: 'പറഞ്ഞ് ചെലവ് രേഖപ്പെടുത്തൂ.', detail: '11 ഭാഷകളിൽ ഏതിലും സംസാരിക്കാം. ഓരോ ആഴ്ചയും എവിടെ എത്ര ചെലവായി എന്ന് കേൾക്കാം.',
    action: 'തുടങ്ങാം', picker: 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ', confirm: 'മലയാളത്തിൽ തുടരുക',
    hint: 'ഒരു ഭാഷ തിരഞ്ഞെടുത്ത് തുടരുക. പിന്നീട് മാറ്റാം.',
  },
  'pa-IN': {
    title: 'ਬੋਲ ਕੇ ਖ਼ਰਚਾ ਲਿਖੋ।', detail: '11 ਵਿੱਚੋਂ ਕਿਸੇ ਵੀ ਭਾਸ਼ਾ ਵਿੱਚ ਬੋਲੋ। ਹਰ ਹਫ਼ਤੇ ਸੁਣੋ ਕਿ ਕਿੱਥੇ ਕਿੰਨਾ ਖ਼ਰਚਾ ਹੋਇਆ।',
    action: 'ਸ਼ੁਰੂ ਕਰੋ', picker: 'ਆਪਣੀ ਭਾਸ਼ਾ ਚੁਣੋ', confirm: 'ਪੰਜਾਬੀ ਵਿੱਚ ਅੱਗੇ ਵਧੋ',
    hint: 'ਇੱਕ ਭਾਸ਼ਾ ਚੁਣ ਕੇ ਅੱਗੇ ਵਧੋ। ਬਾਅਦ ਵਿੱਚ ਬਦਲ ਸਕਦੇ ਹੋ।',
  },
  'od-IN': {
    title: 'କହିକି ଖର୍ଚ୍ଚ ଲେଖନ୍ତୁ।', detail: '୧୧ଟି ଭାଷାରୁ ଯେକୌଣସି ଭାଷାରେ କୁହନ୍ତୁ। ପ୍ରତି ସପ୍ତାହରେ କେଉଁଠି କେତେ ଖର୍ଚ୍ଚ ହେଲା ଶୁଣନ୍ତୁ।',
    action: 'ଆରମ୍ଭ କରନ୍ତୁ', picker: 'ନିଜ ଭାଷା ବାଛନ୍ତୁ', confirm: 'ଓଡ଼ିଆରେ ଆଗକୁ ବଢ଼ନ୍ତୁ',
    hint: 'ଗୋଟିଏ ଭାଷା ବାଛି ଆଗକୁ ବଢ଼ନ୍ତୁ। ପରେ ବଦଳାଇ ପାରିବେ।',
  },
};

// A browser preference is a suggestion. Nothing is saved until the visitor confirms.
export function prepareWelcome(onConfirm) {
  const offered = new Map(LANGUAGES.map(({ code }) => [htmlLang(code).split('-')[0], code]));
  const suggested = navigator.languages.map((tag) => offered.get(tag.split('-')[0])).find(Boolean) ?? 'en-IN';
  const { title, detail, action, picker, hint } = greetings[suggested];
  byId('picker').lang = htmlLang(suggested);
  byId('welcome-title').textContent = title;
  byId('welcome-detail').textContent = detail;
  byId('welcome-action').textContent = action;
  byId('picker-title').textContent = picker;
  byId('picker-hint').textContent = hint;

  const confirm = byId('confirm-language');
  const list = byId('picker-list');
  let selected = suggested;
  function preview(code) {
    selected = code;
    byId('picker-error').textContent = '';
    confirm.lang = htmlLang(code);
    byId('confirm-label').textContent = greetings[code].confirm;
  }

  const first = LANGUAGES.find(({ code }) => code === suggested);
  const choices = [first, ...LANGUAGES.filter((one) => one !== first)];
  list.replaceChildren(...choices.map(({ code, name }) => {
    const radio = el('input', { type: 'radio', name: 'language', value: code, checked: code === suggested });
    radio.addEventListener('change', () => preview(code));
    return el('label', { class: 'language', lang: htmlLang(code) }, radio, el('span', {}, name), icon('check'));
  }));
  preview(suggested);
  confirm.addEventListener('click', () => onConfirm(selected, confirm));
}
