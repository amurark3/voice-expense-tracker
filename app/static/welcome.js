// Like the language names, these words are needed before a language file can be loaded.
import { byId, el, icon } from './dom.js';
import { htmlLang, LANGUAGES } from './languages.js';

const greetings = {
  'en-IN': {
    title: 'Where could you save?',
    detail: 'I look at how you spend and find what you could keep for the things you want.',
    example: ['Where can I save?', 'Two orders a week', 'One order instead', 'More for a trip'],
    action: 'Get started', picker: 'Choose your language', confirm: 'Continue in English',
    hint: 'Select one, then continue. You can change it later.',
  },
  'hi-IN': {
    title: 'कहाँ बचत हो सकती है?',
    detail: 'मैं आपके खर्च देखकर बताऊँगा कि अपनी पसंद की चीज़ों के लिए कितना बचा सकते हैं।',
    example: ['मैं कहाँ बचा सकता हूँ?', 'हफ़्ते में दो ऑर्डर', 'सिर्फ़ एक ऑर्डर', 'सफ़र के लिए बचेंगे'],
    action: 'शुरू करें', picker: 'अपनी भाषा चुनें', confirm: 'हिन्दी में आगे बढ़ें',
    hint: 'एक भाषा चुनें और आगे बढ़ें। बाद में इसे बदल सकते हैं।',
  },
  'hi-Latn-IN': {
    title: 'Kahan bachat ho sakti hai?',
    detail: 'Main aapke kharche dekhkar bataunga ki apni pasand ki cheezon ke liye kitna bacha sakte hain.',
    example: ['Main kahan bachat karoon?', 'Hafte mein do orders', 'Sirf ek order', 'Trip ke liye bachenge'],
    action: 'Shuru karein', picker: 'Apni language chunein', confirm: 'Hinglish mein aage badhein',
    hint: 'Ek language chunein aur aage badhein. Baad mein badal sakte hain.',
  },
  'bn-IN': {
    title: 'কোথায় টাকা বাঁচবে?',
    detail: 'আপনার খরচ দেখে বলব, যা চান তার জন্য কতটা সরিয়ে রাখতে পারেন।',
    example: ['কী করে টাকা বাঁচাব?', 'সপ্তাহে দুবার খাবার আনালে', 'একবার আনালে', 'বেড়াতে যাওয়ার জন্য বাঁচবে'],
    action: 'শুরু করুন', picker: 'আপনার ভাষা বেছে নিন', confirm: 'বাংলায় এগিয়ে যান',
    hint: 'একটি ভাষা বেছে নিয়ে এগিয়ে যান। পরে বদলাতে পারবেন।',
  },
  'mr-IN': {
    title: 'कुठे बचत होईल?',
    detail: 'तुमचा खर्च पाहून हवी ती गोष्ट घेण्यासाठी किती बाजूला ठेवता येईल ते मी सांगेन.',
    example: ['पैसे कुठे वाचतील?', 'आठवड्यातून दोनदा मागवलं तर', 'एकदाच मागवलं तर', 'सहलीसाठी उरतील'],
    action: 'सुरू करा', picker: 'तुमची भाषा निवडा', confirm: 'मराठीत पुढे जा',
    hint: 'एक भाषा निवडा आणि पुढे जा. नंतर बदलू शकता.',
  },
  'te-IN': {
    title: 'ఎక్కడ ఆదా చేయొచ్చు?',
    detail: 'మీ ఖర్చులు చూసి మీకు కావాల్సిన వాటి కోసం ఎంత దాచుకోవచ్చో చెబుతాను.',
    example: ['డబ్బు ఎలా మిగులుతుంది?', 'వారానికి రెండుసార్లు తెప్పిస్తే', 'ఒక్కసారే తెప్పిస్తే', 'ప్రయాణానికి మిగిలేది'],
    action: 'ప్రారంభించండి', picker: 'మీ భాష ఎంచుకోండి', confirm: 'తెలుగులో కొనసాగించండి',
    hint: 'ఒక భాషను ఎంచుకుని కొనసాగించండి. తర్వాత మార్చుకోవచ్చు.',
  },
  'ta-IN': {
    title: 'எங்கே மிச்சம் பிடிக்கலாம்?',
    detail: 'உங்க செலவைப் பார்த்து, ஆசைப்பட்டதை வாங்க எவ்வளவு எடுத்து வைக்கலாம்னு சொல்றேன்.',
    example: ['எப்படி மிச்சம் பிடிக்கலாம்?', 'வாரத்தில் இருமுறை வாங்கினால்', 'ஒருமுறை மட்டும் வாங்கினால்', 'சுற்றுலாவுக்கு மிச்சம்'],
    action: 'தொடங்கலாம்', picker: 'உங்க மொழியைத் தேர்ந்தெடுங்க', confirm: 'தமிழில் தொடரவும்',
    hint: 'ஒரு மொழியைத் தேர்ந்தெடுத்து தொடருங்க. பிறகு மாற்றலாம்.',
  },
  'gu-IN': {
    title: 'ક્યાં બચત થઈ શકે?',
    detail: 'તમારા ખર્ચ જોઈને કહીશ કે મનગમતી વસ્તુ માટે કેટલા પૈસા અલગ રાખી શકો.',
    example: ['હું ક્યાં બચાવી શકું?', 'અઠવાડિયે બે વાર મંગાવો તો', 'એક જ વાર મંગાવો તો', 'પ્રવાસ માટે બચે'],
    action: 'શરૂ કરો', picker: 'તમારી ભાષા પસંદ કરો', confirm: 'ગુજરાતીમાં આગળ વધો',
    hint: 'એક ભાષા પસંદ કરીને આગળ વધો. પછી બદલી શકશો.',
  },
  'kn-IN': {
    title: 'ಎಲ್ಲಿ ಹಣ ಉಳಿಸಬಹುದು?',
    detail: 'ನಿಮ್ಮ ಖರ್ಚು ನೋಡಿ, ಆಸೆಪಟ್ಟದ್ದಕ್ಕೆ ಎಷ್ಟು ಹಣ ತೆಗೆದಿಡಬಹುದು ಅಂತ ಹೇಳುತ್ತೇನೆ.',
    example: ['ಹಣ ಉಳಿಸೋದು ಹೇಗೆ?', 'ವಾರಕ್ಕೆ ಎರಡು ಸಲ ತರಿಸಿದರೆ', 'ಒಂದೇ ಸಲ ತರಿಸಿದರೆ', 'ಪ್ರವಾಸಕ್ಕೆ ಉಳಿಯುವುದು'],
    action: 'ಶುರು ಮಾಡಿ', picker: 'ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ', confirm: 'ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸಿ',
    hint: 'ಒಂದು ಭಾಷೆ ಆರಿಸಿ ಮುಂದುವರಿಸಿ. ನಂತರ ಬದಲಾಯಿಸಬಹುದು.',
  },
  'ml-IN': {
    title: 'എവിടെ പണം ലാഭിക്കാം?',
    detail: 'നിങ്ങളുടെ ചെലവ് നോക്കി ഇഷ്ടമുള്ള കാര്യങ്ങൾക്ക് എത്ര മാറ്റിവയ്ക്കാമെന്ന് ഞാൻ പറയാം.',
    example: ['എങ്ങനെ പണം ലാഭിക്കാം?', 'ആഴ്ചയിൽ രണ്ടുതവണ വരുത്തിയാൽ', 'ഒരുതവണ മാത്രം വരുത്തിയാൽ', 'യാത്രയ്ക്ക് മിച്ചം'],
    action: 'തുടങ്ങാം', picker: 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ', confirm: 'മലയാളത്തിൽ തുടരുക',
    hint: 'ഒരു ഭാഷ തിരഞ്ഞെടുത്ത് തുടരുക. പിന്നീട് മാറ്റാം.',
  },
  'pa-IN': {
    title: 'ਕਿੱਥੇ ਬੱਚਤ ਹੋ ਸਕਦੀ ਹੈ?',
    detail: 'ਤੁਹਾਡੇ ਖ਼ਰਚੇ ਵੇਖ ਕੇ ਦੱਸਾਂਗਾ ਕਿ ਆਪਣੀ ਪਸੰਦ ਦੀ ਚੀਜ਼ ਲਈ ਕਿੰਨੇ ਪੈਸੇ ਰੱਖ ਸਕਦੇ ਹੋ।',
    example: ['ਪੈਸੇ ਕਿਵੇਂ ਬਚਾਵਾਂ?', 'ਹਫ਼ਤੇ ’ਚ ਦੋ ਵਾਰ ਮੰਗਵਾਉਣ ’ਤੇ', 'ਇੱਕੋ ਵਾਰ ਮੰਗਵਾਉਣ ’ਤੇ', 'ਘੁੰਮਣ ਲਈ ਬਚਣਗੇ'],
    action: 'ਸ਼ੁਰੂ ਕਰੋ', picker: 'ਆਪਣੀ ਭਾਸ਼ਾ ਚੁਣੋ', confirm: 'ਪੰਜਾਬੀ ਵਿੱਚ ਅੱਗੇ ਵਧੋ',
    hint: 'ਇੱਕ ਭਾਸ਼ਾ ਚੁਣ ਕੇ ਅੱਗੇ ਵਧੋ। ਬਾਅਦ ਵਿੱਚ ਬਦਲ ਸਕਦੇ ਹੋ।',
  },
  'od-IN': {
    title: 'କେଉଁଠି ଟଙ୍କା ବଞ୍ଚିବ?',
    detail: 'ଆପଣଙ୍କ ଖର୍ଚ୍ଚ ଦେଖି ମନପସନ୍ଦ ଜିନିଷ ପାଇଁ କେତେ ରଖିପାରିବେ ମୁଁ କହିବି।',
    example: ['ଟଙ୍କା କେମିତି ବଞ୍ଚାଇବି?', 'ସପ୍ତାହରେ ଦୁଇଥର ମଗାଇଲେ', 'ଥରେ ମଗାଇଲେ', 'ବୁଲିବା ପାଇଁ ବଞ୍ଚିବ'],
    action: 'ଆରମ୍ଭ କରନ୍ତୁ', picker: 'ନିଜ ଭାଷା ବାଛନ୍ତୁ', confirm: 'ଓଡ଼ିଆରେ ଆଗକୁ ବଢ଼ନ୍ତୁ',
    hint: 'ଗୋଟିଏ ଭାଷା ବାଛି ଆଗକୁ ବଢ଼ନ୍ତୁ। ପରେ ବଦଳାଇ ପାରିବେ।',
  },
};

// A browser preference is a suggestion. Plain Hindi (hi) means the Devanagari page, hi-Latn means Hinglish. Nothing is saved until the visitor confirms.
export function prepareWelcome(onConfirm) {
  const offered = new Map(LANGUAGES.filter(({ code }) => code !== 'hi-Latn-IN').map(({ code }) => [htmlLang(code).split('-')[0], code]));
  const match = (tag) => (tag.startsWith('hi-Latn') ? 'hi-Latn-IN' : offered.get(tag.split('-')[0]));
  const suggested = navigator.languages.map(match).find(Boolean) ?? 'en-IN';
  const { title, detail, action } = greetings[suggested];
  byId('picker').lang = htmlLang(suggested);
  byId('welcome-title').textContent = title;
  byId('welcome-detail').textContent = detail;
  greetings[suggested].example.forEach((word, i) => {
    byId('welcome-' + ['ask', 'usual', 'less', 'keep'][i]).textContent = word;
  });
  byId('welcome-action').textContent = action;

  const confirm = byId('confirm-language');
  const list = byId('picker-list');
  let selected = suggested;
  function preview(code) {
    selected = code;
    byId('picker-error').textContent = '';
    confirm.lang = htmlLang(code);
    for (const [id, word] of [['confirm-label', 'confirm'], ['picker-title', 'picker'], ['picker-hint', 'hint']]) {
      byId(id).lang = htmlLang(code);
      byId(id).textContent = greetings[code][word];
    }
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
