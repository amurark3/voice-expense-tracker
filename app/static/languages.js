// The languages offered, each named in its own script, with "My expenses" in it.
export const LANGUAGES = [
  { code: 'hi-IN', name: 'हिन्दी', title: 'मेरा खर्चा' },
  { code: 'bn-IN', name: 'বাংলা', title: 'আমার খরচ' },
  { code: 'ta-IN', name: 'தமிழ்', title: 'என் செலவு' },
  { code: 'te-IN', name: 'తెలుగు', title: 'నా ఖర్చులు' },
  { code: 'mr-IN', name: 'मराठी', title: 'माझा खर्च' },
  { code: 'gu-IN', name: 'ગુજરાતી', title: 'મારો ખર્ચ' },
  { code: 'kn-IN', name: 'ಕನ್ನಡ', title: 'ನನ್ನ ಖರ್ಚು' },
  { code: 'ml-IN', name: 'മലയാളം', title: 'എന്റെ ചെലവ്' },
  { code: 'pa-IN', name: 'ਪੰਜਾਬੀ', title: 'ਮੇਰਾ ਖਰਚਾ' },
  { code: 'od-IN', name: 'ଓଡ଼ିଆ', title: 'ମୋ ଖର୍ଚ୍ଚ' },
  { code: 'en-IN', name: 'English', title: 'My expenses' },
];

/** The standard code for Odia is "or", which browsers need to pick the right letters. */
export const htmlLang = (code) => (code === 'od-IN' ? 'or-IN' : code);
