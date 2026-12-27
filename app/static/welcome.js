// Like the language names, these words are needed before a language file can be loaded.
import { byId, el, icon } from './dom.js';
import { htmlLang, LANGUAGES } from './languages.js';

const greetings = {
  'en-IN': {
    title: 'Save for what you really want.',
    detail: 'Say your goal and what you spend, in any of 11 languages. See what each purchase does to it.',
    action: 'Get started', picker: 'Choose your language', confirm: 'Continue in English',
    hint: 'Select one, then continue. You can change it later.',
  },
  'hi-IN': {
    title: 'जो चाहिए, उसके लिए पैसे जोड़ें।',
    detail: '11 में से किसी भी भाषा में अपना लक्ष्य और खर्च बोलें। खरीदने से पहले देखें कि लक्ष्य पर क्या असर पड़ेगा।',
    action: 'शुरू करें', picker: 'अपनी भाषा चुनें', confirm: 'हिन्दी में आगे बढ़ें',
    hint: 'एक भाषा चुनें और आगे बढ़ें। बाद में इसे बदल सकते हैं।',
  },
  'bn-IN': {
    title: 'যা চান, তার জন্য টাকা জমান।',
    detail: '১১টি ভাষার যেকোনো একটিতে লক্ষ্য আর খরচ বলুন। কেনার আগে দেখুন লক্ষ্যে কী প্রভাব পড়বে।',
    action: 'শুরু করুন', picker: 'আপনার ভাষা বেছে নিন', confirm: 'বাংলায় এগিয়ে যান',
    hint: 'একটি ভাষা বেছে নিয়ে এগিয়ে যান। পরে বদলাতে পারবেন।',
  },
  'mr-IN': {
    title: 'जे हवं आहे त्यासाठी पैसे साठवा.',
    detail: '११ पैकी कोणत्याही भाषेत ध्येय आणि खर्च सांगा. विकत घेण्याआधी ध्येयावर काय परिणाम होईल ते पाहा.',
    action: 'सुरू करा', picker: 'तुमची भाषा निवडा', confirm: 'मराठीत पुढे जा',
    hint: 'एक भाषा निवडा आणि पुढे जा. नंतर बदलू शकता.',
  },
  'te-IN': {
    title: 'మీకు కావాల్సిన దానికోసం డబ్బు దాచుకోండి.',
    detail: '11 భాషల్లో ఏదైనా ఒక భాషలో మీ లక్ష్యం, ఖర్చులు చెప్పండి. కొనే ముందు లక్ష్యంపై ప్రభావం ఎంతో చూడండి.',
    action: 'ప్రారంభించండి', picker: 'మీ భాష ఎంచుకోండి', confirm: 'తెలుగులో కొనసాగించండి',
    hint: 'ఒక భాషను ఎంచుకుని కొనసాగించండి. తర్వాత మార్చుకోవచ్చు.',
  },
  'ta-IN': {
    title: 'உங்களுக்கு வேண்டியதற்காகப் பணம் சேருங்க.',
    detail: '11 மொழிகளில் எதிலும் உங்க இலக்கையும் செலவையும் சொல்லுங்க. வாங்கும் முன் இலக்கு எப்படி மாறும்னு பாருங்க.',
    action: 'தொடங்கலாம்', picker: 'உங்க மொழியைத் தேர்ந்தெடுங்க', confirm: 'தமிழில் தொடரவும்',
    hint: 'ஒரு மொழியைத் தேர்ந்தெடுத்து தொடருங்க. பிறகு மாற்றலாம்.',
  },
  'gu-IN': {
    title: 'જે જોઈએ છે તેના માટે પૈસા બચાવો.',
    detail: '11માંથી કોઈ પણ ભાષામાં લક્ષ્ય અને ખર્ચ બોલો. ખરીદતા પહેલાં જુઓ કે લક્ષ્ય પર શું અસર થશે.',
    action: 'શરૂ કરો', picker: 'તમારી ભાષા પસંદ કરો', confirm: 'ગુજરાતીમાં આગળ વધો',
    hint: 'એક ભાષા પસંદ કરીને આગળ વધો. પછી બદલી શકશો.',
  },
  'kn-IN': {
    title: 'ನಿಮಗೆ ಬೇಕಾದದ್ದಕ್ಕೆ ಹಣ ಉಳಿಸಿ.',
    detail: '11 ಭಾಷೆಗಳಲ್ಲಿ ಯಾವುದರಲ್ಲಾದರೂ ಗುರಿ ಮತ್ತು ಖರ್ಚು ಹೇಳಿ. ಕೊಳ್ಳುವ ಮೊದಲು ಗುರಿಯ ಮೇಲೆ ಏನು ಪರಿಣಾಮ ಅಂತ ನೋಡಿ.',
    action: 'ಶುರು ಮಾಡಿ', picker: 'ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ', confirm: 'ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸಿ',
    hint: 'ಒಂದು ಭಾಷೆ ಆರಿಸಿ ಮುಂದುವರಿಸಿ. ನಂತರ ಬದಲಾಯಿಸಬಹುದು.',
  },
  'ml-IN': {
    title: 'ആഗ്രഹിക്കുന്നതിനായി പണം സ്വരൂപിക്കൂ.',
    detail: '11 ഭാഷകളിൽ ഏതിലും ലക്ഷ്യവും ചെലവും പറയാം. വാങ്ങുന്നതിന് മുമ്പ് ലക്ഷ്യത്തെ എങ്ങനെ ബാധിക്കുമെന്ന് കാണാം.',
    action: 'തുടങ്ങാം', picker: 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ', confirm: 'മലയാളത്തിൽ തുടരുക',
    hint: 'ഒരു ഭാഷ തിരഞ്ഞെടുത്ത് തുടരുക. പിന്നീട് മാറ്റാം.',
  },
  'pa-IN': {
    title: 'ਜੋ ਚਾਹੀਦਾ ਹੈ, ਉਸ ਲਈ ਪੈਸੇ ਜੋੜੋ।',
    detail: '11 ਵਿੱਚੋਂ ਕਿਸੇ ਵੀ ਭਾਸ਼ਾ ਵਿੱਚ ਟੀਚਾ ਤੇ ਖ਼ਰਚਾ ਬੋਲੋ। ਖ਼ਰੀਦਣ ਤੋਂ ਪਹਿਲਾਂ ਦੇਖੋ ਕਿ ਟੀਚੇ ’ਤੇ ਕੀ ਅਸਰ ਪਵੇਗਾ।',
    action: 'ਸ਼ੁਰੂ ਕਰੋ', picker: 'ਆਪਣੀ ਭਾਸ਼ਾ ਚੁਣੋ', confirm: 'ਪੰਜਾਬੀ ਵਿੱਚ ਅੱਗੇ ਵਧੋ',
    hint: 'ਇੱਕ ਭਾਸ਼ਾ ਚੁਣ ਕੇ ਅੱਗੇ ਵਧੋ। ਬਾਅਦ ਵਿੱਚ ਬਦਲ ਸਕਦੇ ਹੋ।',
  },
  'od-IN': {
    title: 'ଯାହା ଚାହାନ୍ତି, ତା ପାଇଁ ଟଙ୍କା ସଞ୍ଚୟ କରନ୍ତୁ।',
    detail: '୧୧ଟି ଭାଷାରୁ ଯେକୌଣସି ଭାଷାରେ ଲକ୍ଷ୍ୟ ଓ ଖର୍ଚ୍ଚ କୁହନ୍ତୁ। କିଣିବା ଆଗରୁ ଦେଖନ୍ତୁ ଲକ୍ଷ୍ୟ ଉପରେ କଣ ପ୍ରଭାବ ପଡ଼ିବ।',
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
