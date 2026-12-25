// The languages offered, each named and explained in its own script, because nothing is loaded before one is chosen.
// trouble: what to say when the words of that language cannot be loaded.
export const LANGUAGES = [
  {
    code: 'hi-IN', name: 'हिन्दी', tagline: 'बोलिए, खर्चा लिख जाएगा',
    trouble: 'पेज नहीं खुल पाया। थोड़ी देर में फिर कोशिश करें।',
  },
  {
    code: 'en-IN', name: 'English', tagline: 'Say it, and it\'s written',
    trouble: 'This page didn\'t load. Please try again in a bit.',
  },
  {
    code: 'bn-IN', name: 'বাংলা', tagline: 'মুখে বলুন, লেখা হয়ে যাবে',
    trouble: 'পেজটা খুলল না। একটু পরে আবার চেষ্টা করুন।',
  },
  {
    code: 'mr-IN', name: 'मराठी', tagline: 'बोला, खर्च लिहिला जाईल',
    trouble: 'पेज उघडलं नाही. थोड्या वेळाने पुन्हा प्रयत्न करा.',
  },
  {
    code: 'te-IN', name: 'తెలుగు', tagline: 'చెప్పండి చాలు, రాసేస్తుంది',
    trouble: 'పేజీ తెరుచుకోలేదు. కాసేపాగి మళ్ళీ ప్రయత్నించండి.',
  },
  {
    code: 'ta-IN', name: 'தமிழ்', tagline: 'சொன்னா போதும், எழுதிடும்',
    trouble: 'பக்கம் திறக்கல. கொஞ்ச நேரம் கழிச்சு மறுபடி முயற்சி பண்ணுங்க.',
  },
  {
    code: 'gu-IN', name: 'ગુજરાતી', tagline: 'બોલો, ખર્ચ લખાઈ જશે',
    trouble: 'પેજ ખૂલ્યું નહીં. થોડી વાર પછી ફરી પ્રયત્ન કરો.',
  },
  {
    code: 'kn-IN', name: 'ಕನ್ನಡ', tagline: 'ಹೇಳಿದ್ರೆ ಸಾಕು, ಬರೆದುಕೊಳ್ಳುತ್ತೆ',
    trouble: 'ಪೇಜ್ ತೆರೆಯಲಿಲ್ಲ. ಸ್ವಲ್ಪ ಹೊತ್ತು ಬಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
  },
  {
    code: 'ml-IN', name: 'മലയാളം', tagline: 'പറഞ്ഞാൽ മതി, എഴുതിക്കോളും',
    trouble: 'പേജ് തുറന്നില്ല. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും ശ്രമിക്കൂ.',
  },
  {
    code: 'pa-IN', name: 'ਪੰਜਾਬੀ', tagline: 'ਬੋਲੋ, ਖਰਚਾ ਲਿਖਿਆ ਜਾਵੇਗਾ',
    trouble: 'ਪੇਜ ਨਹੀਂ ਖੁੱਲ੍ਹਿਆ। ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।',
  },
  {
    code: 'od-IN', name: 'ଓଡ଼ିଆ', tagline: 'କହିଦିଅନ୍ତୁ, ଲେଖା ହୋଇଯିବ',
    trouble: 'ପେଜ୍ ଖୋଲିଲା ନାହିଁ। ଟିକେ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।',
  },
];

/** The standard code for Odia is "or", which browsers need to pick the right letters. */
export const htmlLang = (code) => (code === 'od-IN' ? 'or-IN' : code);
