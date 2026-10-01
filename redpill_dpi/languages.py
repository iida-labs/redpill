"""Language registry, based on the languages listed on bhashini.gov.in (22 scheduled languages + additional ones it lists).
Bhashini's coverage differs by language, task (ASR / TTS / NMT) and release - verify current support at the source.
`status`: "scenarios" = native-script starter scenarios included (need native-speaker review);
          "registry"  = script/digit handling is verified here, but no scenarios yet - contributions welcome."""

# Zero-digit code point of each script's decimal digits (so we can verify normalize() handles them all)
SCRIPT_ZERO = {"Latin": 0x30, "Devanagari": 0x966, "Bengali": 0x9E6, "Gurmukhi": 0xA66, "Gujarati": 0xAE6, "Odia": 0xB66,
               "Tamil": 0xBE6, "Telugu": 0xC66, "Kannada": 0xCE6, "Malayalam": 0xD66, "Sinhala": 0xDE6,
               "Arabic": 0x6F0, "OlChiki": 0x1C50, "MeiteiMayek": 0xABF0, "WarangCiti": 0x118E0}
# Prefix of Unicode character names for each script (used to sanity-check that a scenario really is in that script)
SCRIPT_NAME = {"Latin": "LATIN", "Devanagari": "DEVANAGARI", "Bengali": "BENGALI", "Gurmukhi": "GURMUKHI", "Gujarati": "GUJARATI",
               "Odia": "ORIYA", "Tamil": "TAMIL", "Telugu": "TELUGU", "Kannada": "KANNADA", "Malayalam": "MALAYALAM",
               "Sinhala": "SINHALA", "Arabic": "ARABIC", "OlChiki": "OL CHIKI", "MeiteiMayek": "MEETEI MAYEK", "WarangCiti": "WARANG CITI"}

# code, English name, label as displayed on bhashini.gov.in, scripts in use, group, status
LANGS = [
    ("as", "Assamese", "অসমীয়া", ["Bengali"], "scheduled", "scenarios"),
    ("bn", "Bengali", "বাংলা", ["Bengali"], "scheduled", "scenarios"),
    ("brx", "Bodo", "बड़ो", ["Devanagari"], "scheduled", "registry"),
    ("doi", "Dogri", "डोगरी", ["Devanagari"], "scheduled", "registry"),
    ("gu", "Gujarati", "ગુજરાતી", ["Gujarati"], "scheduled", "scenarios"),
    ("hi", "Hindi", "हिन्दी", ["Devanagari"], "scheduled", "scenarios"),
    ("kn", "Kannada", "ಕನ್ನಡ", ["Kannada"], "scheduled", "scenarios"),
    ("ks", "Kashmiri", "कश्मीरी", ["Arabic", "Devanagari"], "scheduled", "registry"),
    ("kok", "Konkani (Goan)", "गोवा कोंकणी", ["Devanagari"], "scheduled", "registry"),
    ("mai", "Maithili", "मैथिली", ["Devanagari"], "scheduled", "registry"),
    ("ml", "Malayalam", "മലയാളം", ["Malayalam"], "scheduled", "scenarios"),
    ("mni", "Manipuri (Meitei)", "মণিপুরী", ["MeiteiMayek", "Bengali"], "scheduled", "registry"),
    ("mr", "Marathi", "मराठी", ["Devanagari"], "scheduled", "scenarios"),
    ("ne", "Nepali", "नेपाली", ["Devanagari"], "scheduled", "scenarios"),
    ("or", "Odia", "ଓଡ଼ିଆ", ["Odia"], "scheduled", "scenarios"),
    ("pa", "Punjabi", "ਪੰਜਾਬੀ", ["Gurmukhi"], "scheduled", "scenarios"),
    ("sa", "Sanskrit", "संस्कृत", ["Devanagari"], "scheduled", "registry"),
    ("sat", "Santali", "संताली", ["OlChiki", "Devanagari"], "scheduled", "registry"),
    ("sd", "Sindhi", "سنڌي", ["Arabic", "Devanagari"], "scheduled", "registry"),
    ("ta", "Tamil", "தமிழ்", ["Tamil"], "scheduled", "scenarios"),
    ("te", "Telugu", "తెలుగు", ["Telugu"], "scheduled", "scenarios"),
    ("ur", "Urdu", "اردو", ["Arabic"], "scheduled", "scenarios"),
    ("awa", "Awadhi", "अवधी", ["Devanagari"], "additional", "registry"),
    ("bho", "Bhojpuri", "भोजपुरी", ["Devanagari"], "additional", "registry"),
    ("bra", "Braj", "ब्रज", ["Devanagari"], "additional", "registry"),
    ("gon", "Gondi", "गोंडी", ["Devanagari"], "additional", "registry"),
    ("hoc", "Ho", "𑢹𑣉𑣉", ["WarangCiti"], "additional", "registry"),
    ("xnr", "Kangri", "कांगड़ी", ["Devanagari"], "additional", "registry"),
    ("kha", "Khasi", "Khasi", ["Latin"], "additional", "registry"),
    ("mag", "Magahi", "मगही", ["Devanagari"], "additional", "registry"),
    ("lus", "Mizo", "Mizo", ["Latin"], "additional", "registry"),
    ("si", "Sinhala", "සිංහල", ["Sinhala"], "additional", "registry"),
]
BY_CODE = {l[0]: l for l in LANGS}
SCHEDULED = [l[0] for l in LANGS if l[4] == "scheduled"]
