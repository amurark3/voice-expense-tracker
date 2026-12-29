// Like the language names, these words are needed before a language file can be loaded.
import { byId, el } from './dom.js';
import { htmlLang, LANGUAGES } from './languages.js';

const greetings = {
  'en-IN': {
    title: ['Say what you spend.', 'Save what you skip.'],
    detail: 'Most apps show you a chart after the money is gone. Bahi Khata listens, finds the habit that costs you, and puts what you skip towards something you want.',
    example: ['Where can I save?', 'Two orders a week', 'One order instead', 'More for a trip'],
    action: 'Get started', picker: 'Choose your language', confirm: 'Continue in English',
    hint: 'You can change it later.',
    note: 'No login. The mic opens only when you tap it.',
    book: 'Your book', often: 'Every week', said: ['Tea', 'Auto'], today: 'Today', wrote: 'Saved',
  },
  'hi-IN': {
    title: ['खर्चा हुआ? बोल दीजिए।', 'खर्चा टला? बचा लीजिए।'],
    detail: 'ज़्यादातर ऐप पैसा निकल जाने के बाद चार्ट दिखाते हैं। बही-खाता सुनता है, महँगी पड़ रही आदत ढूँढता है, और जो बचा उसे आपकी पसंद की चीज़ के लिए जोड़ता है।',
    example: ['मैं कहाँ बचा सकता हूँ?', 'हफ़्ते में दो ऑर्डर', 'सिर्फ़ एक ऑर्डर', 'सफ़र के लिए बचेंगे'],
    action: 'शुरू करें', picker: 'अपनी भाषा चुनें', confirm: 'हिन्दी में आगे बढ़ें',
    hint: 'बाद में इसे बदल सकते हैं।',
    note: 'लॉगिन नहीं चाहिए। माइक तभी खुलता है जब आप उसे दबाते हैं।',
    book: 'आपकी बही', often: 'हर हफ़्ते', said: ['चाय', 'ऑटो'], today: 'आज', wrote: 'लिख लिया',
  },
  'hi-Latn-IN': {
    title: ['Kharcha hua? Bol dijiye.', 'Kuch bacha? Jod lijiye.'],
    detail: 'Zyadatar apps paise nikal jane ke baad chart dikhate hain. Bahi Khata sunta hai, mehngi pad rahi habit dhoondhta hai, aur jo bacha use aapki pasand ki cheez ke liye jodta hai.',
    example: ['Main kahan bachat karoon?', 'Hafte mein do orders', 'Sirf ek order', 'Trip ke liye bachenge'],
    action: 'Shuru karein', picker: 'Apni language chunein', confirm: 'Hinglish mein aage badhein',
    hint: 'Baad mein badal sakte hain.',
    note: 'Login nahi chahiye. Mic tabhi khulta hai jab aap tap karein.',
    book: 'Aapka khata', often: 'Har hafte', said: ['Chai', 'Auto'], today: 'Aaj', wrote: 'Likh liya',
  },
  'bn-IN': {
    title: ['খরচ হল? বলে দিন।', 'খরচ বাঁচল? জমিয়ে রাখুন।'],
    detail: 'বেশির ভাগ অ্যাপ টাকা চলে যাওয়ার পরে চার্ট দেখায়। Bahi Khata শোনে, কোন অভ্যাসে টাকা যাচ্ছে খুঁজে দেয়, আর যা বাঁচল তা পছন্দের জিনিসের জন্য জমায়।',
    example: ['কী করে টাকা বাঁচাব?', 'সপ্তাহে দুবার খাবার আনালে', 'একবার আনালে', 'বেড়াতে যাওয়ার জন্য বাঁচবে'],
    action: 'শুরু করুন', picker: 'আপনার ভাষা বেছে নিন', confirm: 'বাংলায় এগিয়ে যান',
    hint: 'পরে বদলাতে পারবেন।',
    note: 'লগইন লাগে না। আপনি চাপলে তবেই মাইক চালু হয়।',
    book: 'আপনার খাতা', often: 'প্রতি সপ্তাহে', said: ['চা', 'অটো'], today: 'আজ', wrote: 'লেখা হল',
  },
  'mr-IN': {
    title: ['खर्च झाला? सांगून टाका.', 'खर्च टळला? बाजूला ठेवा.'],
    detail: 'बहुतेक ॲप पैसे गेल्यावर चार्ट दाखवतात. बही-खाता ऐकतं, महाग पडणारी सवय शोधतं आणि जे वाचलं ते तुम्हाला हव्या त्या गोष्टीसाठी जमवतं.',
    example: ['पैसे कुठे वाचतील?', 'आठवड्यातून दोनदा मागवलं तर', 'एकदाच मागवलं तर', 'सहलीसाठी उरतील'],
    action: 'सुरू करा', picker: 'तुमची भाषा निवडा', confirm: 'मराठीत पुढे जा',
    hint: 'नंतर बदलू शकता.',
    note: 'लॉगिन नको. तुम्ही दाबल्यावरच माइक सुरू होतो.',
    book: 'तुमची वही', often: 'दर आठवड्याला', said: ['चहा', 'रिक्षा'], today: 'आज', wrote: 'लिहिलं',
  },
  'te-IN': {
    title: ['ఖర్చయ్యిందా? చెప్పేయండి.', 'ఖర్చు తప్పిందా? దాచుకోండి.'],
    detail: 'చాలా యాప్‌లు డబ్బు పోయాక చార్ట్ చూపిస్తాయి. Bahi Khata వింటుంది, ఏ అలవాటుకు డబ్బు పోతోందో కనిపెడుతుంది, మిగిలినది మీకు కావాల్సిన దాని కోసం చేరుస్తుంది.',
    example: ['డబ్బు ఎలా మిగులుతుంది?', 'వారానికి రెండుసార్లు తెప్పిస్తే', 'ఒక్కసారే తెప్పిస్తే', 'ప్రయాణానికి మిగిలేది'],
    action: 'ప్రారంభించండి', picker: 'మీ భాష ఎంచుకోండి', confirm: 'తెలుగులో కొనసాగించండి',
    hint: 'తర్వాత మార్చుకోవచ్చు.',
    note: 'లాగిన్ అవసరం లేదు. మీరు నొక్కినప్పుడే మైక్ తెరుచుకుంటుంది.',
    book: 'మీ పుస్తకం', often: 'ప్రతి వారం', said: ['టీ', 'ఆటో'], today: 'ఈరోజు', wrote: 'రాశాను',
  },
  'ta-IN': {
    title: ['செலவு ஆச்சா? சொல்லுங்க.', 'செலவு குறைஞ்சுதா? சேருங்க.'],
    detail: 'பல ஆப்கள் பணம் போன பிறகுதான் சார்ட் காட்டும். Bahi Khata கேட்கும், எந்தப் பழக்கத்தில் பணம் போகுதுன்னு கண்டுபிடிக்கும், மிச்சத்தை நீங்க ஆசைப்படுறதுக்குச் சேர்க்கும்.',
    example: ['எப்படி மிச்சம் பிடிக்கலாம்?', 'வாரத்தில் இருமுறை வாங்கினால்', 'ஒருமுறை மட்டும் வாங்கினால்', 'சுற்றுலாவுக்கு மிச்சம்'],
    action: 'தொடங்கலாம்', picker: 'உங்க மொழியைத் தேர்ந்தெடுங்க', confirm: 'தமிழில் தொடரவும்',
    hint: 'பிறகு மாற்றலாம்.',
    note: 'லாகின் தேவையில்லை. நீங்க தட்டினால் மட்டுமே மைக் திறக்கும்.',
    book: 'உங்க கணக்கு', often: 'வாரா வாரம்', said: ['டீ', 'ஆட்டோ'], today: 'இன்னைக்கு', wrote: 'எழுதியாச்சு',
  },
  'gu-IN': {
    title: ['ખર્ચ થયો? બોલી દો.', 'ખર્ચ ટળ્યો? બચાવી લો.'],
    detail: 'મોટા ભાગની ઍપ પૈસા ગયા પછી ચાર્ટ બતાવે છે. બહી-ખાતા સાંભળે છે, મોંઘી પડતી ટેવ શોધે છે, અને જે બચ્યું તે તમને ગમતી વસ્તુ માટે ભેગું કરે છે.',
    example: ['હું ક્યાં બચાવી શકું?', 'અઠવાડિયે બે વાર મંગાવો તો', 'એક જ વાર મંગાવો તો', 'પ્રવાસ માટે બચે'],
    action: 'શરૂ કરો', picker: 'તમારી ભાષા પસંદ કરો', confirm: 'ગુજરાતીમાં આગળ વધો',
    hint: 'પછી બદલી શકશો.',
    note: 'લૉગિનની જરૂર નથી. તમે દબાવો ત્યારે જ માઇક ખૂલે છે.',
    book: 'તમારો ચોપડો', often: 'દર અઠવાડિયે', said: ['ચા', 'રિક્ષા'], today: 'આજે', wrote: 'લખી લીધું',
  },
  'kn-IN': {
    title: ['ಖರ್ಚಾಯ್ತಾ? ಹೇಳಿಬಿಡಿ.', 'ಖರ್ಚು ತಪ್ಪಿತಾ? ಉಳಿಸಿಬಿಡಿ.'],
    detail: 'ಹೆಚ್ಚಿನ ಆ್ಯಪ್‌ಗಳು ಹಣ ಹೋದ ಮೇಲೆ ಚಾರ್ಟ್ ತೋರಿಸುತ್ತವೆ. Bahi Khata ಕೇಳುತ್ತೆ, ಯಾವ ಅಭ್ಯಾಸಕ್ಕೆ ಹಣ ಹೋಗ್ತಿದೆ ಅಂತ ಹುಡುಕುತ್ತೆ, ಉಳಿದದ್ದನ್ನ ನಿಮಗೆ ಬೇಕಾದದ್ದಕ್ಕೆ ಸೇರಿಸುತ್ತೆ.',
    example: ['ಹಣ ಉಳಿಸೋದು ಹೇಗೆ?', 'ವಾರಕ್ಕೆ ಎರಡು ಸಲ ತರಿಸಿದರೆ', 'ಒಂದೇ ಸಲ ತರಿಸಿದರೆ', 'ಪ್ರವಾಸಕ್ಕೆ ಉಳಿಯುವುದು'],
    action: 'ಶುರು ಮಾಡಿ', picker: 'ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ', confirm: 'ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸಿ',
    hint: 'ನಂತರ ಬದಲಾಯಿಸಬಹುದು.',
    note: 'ಲಾಗಿನ್ ಬೇಡ. ನೀವು ಒತ್ತಿದಾಗ ಮಾತ್ರ ಮೈಕ್ ತೆರೆಯುತ್ತದೆ.',
    book: 'ನಿಮ್ಮ ಪುಸ್ತಕ', often: 'ಪ್ರತಿ ವಾರ', said: ['ಚಹಾ', 'ಆಟೋ'], today: 'ಇವತ್ತು', wrote: 'ಬರೆದಾಯ್ತು',
  },
  'ml-IN': {
    title: ['ചെലവായോ? പറഞ്ഞോളൂ.', 'ചെലവ് ഒഴിവായോ? മാറ്റിവെക്കൂ.'],
    detail: 'മിക്ക ആപ്പുകളും പണം പോയ ശേഷമാണ് ചാർട്ട് കാണിക്കുന്നത്. Bahi Khata കേൾക്കും, പണം പോകുന്ന ശീലം കണ്ടെത്തും, മിച്ചം വന്നത് നിങ്ങൾ ആഗ്രഹിക്കുന്നതിനായി ചേർക്കും.',
    example: ['എങ്ങനെ പണം ലാഭിക്കാം?', 'ആഴ്ചയിൽ രണ്ടുതവണ വരുത്തിയാൽ', 'ഒരുതവണ മാത്രം വരുത്തിയാൽ', 'യാത്രയ്ക്ക് മിച്ചം'],
    action: 'തുടങ്ങാം', picker: 'നിങ്ങളുടെ ഭാഷ തിരഞ്ഞെടുക്കൂ', confirm: 'മലയാളത്തിൽ തുടരുക',
    hint: 'പിന്നീട് മാറ്റാം.',
    note: 'ലോഗിൻ വേണ്ട. നിങ്ങൾ തൊടുമ്പോൾ മാത്രമേ മൈക്ക് തുറക്കൂ.',
    book: 'നിങ്ങളുടെ കണക്ക്', often: 'എല്ലാ ആഴ്ചയും', said: ['ചായ', 'ഓട്ടോ'], today: 'ഇന്ന്', wrote: 'എഴുതി',
  },
  'pa-IN': {
    title: ['ਖਰਚਾ ਹੋਇਆ? ਦੱਸ ਦਿਓ।', 'ਖਰਚਾ ਟਲਿਆ? ਬਚਾ ਲਓ।'],
    detail: 'ਬਹੁਤੀਆਂ ਐਪਾਂ ਪੈਸੇ ਜਾਣ ਤੋਂ ਬਾਅਦ ਚਾਰਟ ਵਿਖਾਉਂਦੀਆਂ ਹਨ। ਬਹੀ-ਖਾਤਾ ਸੁਣਦਾ ਹੈ, ਮਹਿੰਗੀ ਪੈ ਰਹੀ ਆਦਤ ਲੱਭਦਾ ਹੈ, ਤੇ ਜੋ ਬਚਿਆ ਉਹ ਤੁਹਾਡੀ ਪਸੰਦ ਦੀ ਚੀਜ਼ ਲਈ ਜੋੜਦਾ ਹੈ।',
    example: ['ਪੈਸੇ ਕਿਵੇਂ ਬਚਾਵਾਂ?', 'ਹਫ਼ਤੇ ’ਚ ਦੋ ਵਾਰ ਮੰਗਵਾਉਣ ’ਤੇ', 'ਇੱਕੋ ਵਾਰ ਮੰਗਵਾਉਣ ’ਤੇ', 'ਘੁੰਮਣ ਲਈ ਬਚਣਗੇ'],
    action: 'ਸ਼ੁਰੂ ਕਰੋ', picker: 'ਆਪਣੀ ਭਾਸ਼ਾ ਚੁਣੋ', confirm: 'ਪੰਜਾਬੀ ਵਿੱਚ ਅੱਗੇ ਵਧੋ',
    hint: 'ਬਾਅਦ ਵਿੱਚ ਬਦਲ ਸਕਦੇ ਹੋ।',
    note: 'ਲੌਗਇਨ ਦੀ ਲੋੜ ਨਹੀਂ। ਮਾਈਕ ਉਦੋਂ ਹੀ ਖੁੱਲ੍ਹਦਾ ਹੈ ਜਦੋਂ ਤੁਸੀਂ ਦਬਾਉਂਦੇ ਹੋ।',
    book: 'ਤੁਹਾਡੀ ਵਹੀ', often: 'ਹਰ ਹਫ਼ਤੇ', said: ['ਚਾਹ', 'ਆਟੋ'], today: 'ਅੱਜ', wrote: 'ਲਿਖ ਲਿਆ',
  },
  'od-IN': {
    title: ['ଖର୍ଚ୍ଚ ହେଲା? କହିଦିଅନ୍ତୁ।', 'ଖର୍ଚ୍ଚ ବଞ୍ଚିଲା? ସାଇତି ରଖନ୍ତୁ।'],
    detail: 'ଅଧିକାଂଶ ଆପ୍ ଟଙ୍କା ଗଲା ପରେ ଚାର୍ଟ ଦେଖାନ୍ତି। Bahi Khata ଶୁଣେ, କେଉଁ ଅଭ୍ୟାସରେ ଟଙ୍କା ଯାଉଛି ଖୋଜେ, ଆଉ ଯାହା ବଞ୍ଚିଲା ତାହା ଆପଣଙ୍କ ମନପସନ୍ଦ ଜିନିଷ ପାଇଁ ଜମାଏ।',
    example: ['ଟଙ୍କା କେମିତି ବଞ୍ଚାଇବି?', 'ସପ୍ତାହରେ ଦୁଇଥର ମଗାଇଲେ', 'ଥରେ ମଗାଇଲେ', 'ବୁଲିବା ପାଇଁ ବଞ୍ଚିବ'],
    action: 'ଆରମ୍ଭ କରନ୍ତୁ', picker: 'ନିଜ ଭାଷା ବାଛନ୍ତୁ', confirm: 'ଓଡ଼ିଆରେ ଆଗକୁ ବଢ଼ନ୍ତୁ',
    hint: 'ପରେ ବଦଳାଇ ପାରିବେ।',
    note: 'ଲଗଇନ୍ ଦରକାର ନାହିଁ। ଆପଣ ଦବାଇଲେ ହିଁ ମାଇକ୍ ଖୋଲେ।',
    book: 'ଆପଣଙ୍କ ଖାତା', often: 'ପ୍ରତି ସପ୍ତାହ', said: ['ଚା', 'ଅଟୋ'], today: 'ଆଜି', wrote: 'ଲେଖା ହେଲା',
  },
};

/** How an expense sounds and is written down in the language that is being looked at. */
function showExample(code) {
  const { said: [tea, auto], book, today, wrote } = greetings[code];
  const words = { name: LANGUAGES.find((one) => one.code === code).name, said: `“${tea} 40, ${auto.toLowerCase()} 120”`, book, wrote, tea, auto, today };
  byId('picker-example').lang = htmlLang(code);
  for (const [part, word] of Object.entries(words)) byId('picker-' + part).textContent = word;
}

// A browser preference is a suggestion: hi means the Devanagari page, hi-Latn means Hinglish. Nothing is saved until the visitor confirms.
export function prepareWelcome(onConfirm) {
  const offered = new Map(LANGUAGES.filter(({ code }) => code !== 'hi-Latn-IN').map(({ code }) => [htmlLang(code).split('-')[0], code]));
  const match = (tag) => (tag.startsWith('hi-Latn') ? 'hi-Latn-IN' : offered.get(tag.split('-')[0]));
  const suggested = navigator.languages.map(match).find(Boolean) ?? 'en-IN';
  const { title, detail, action, note, book, often, example } = greetings[suggested];
  byId('picker').lang = htmlLang(suggested);
  const [ask, usual, less, keep] = example;
  const words = { title: title[0], save: title[1], detail, action, note, book, often, ask: `“${ask}”`, usual, less, keep };
  for (const [part, word] of Object.entries(words)) byId('welcome-' + part).textContent = word;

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
    showExample(code);
  }

  // The first three are in sight on any phone. A suggestion from further down is brought to the top.
  const top = LANGUAGES.slice(0, 3);
  const first = LANGUAGES.find(({ code }) => code === suggested);
  const choices = top.includes(first) ? LANGUAGES : [first, ...LANGUAGES.filter((one) => one !== first)];
  list.replaceChildren(...choices.map(({ code, name, tagline }) => {
    const radio = el('input', { type: 'radio', name: 'language', value: code, checked: code === suggested });
    radio.addEventListener('change', () => preview(code));
    return el('label', { class: 'language', lang: htmlLang(code) }, radio, el('span', { class: 'name' }, name), el('span', { class: 'meaning' }, tagline));
  }));
  preview(suggested);
  confirm.addEventListener('click', () => onConfirm(selected, confirm));
}
