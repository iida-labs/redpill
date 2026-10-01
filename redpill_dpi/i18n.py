"""Script-neutral text helpers so grading works for Hindi and other Indian-language input/output.
- normalize(): Unicode NFKC + casefold + ANY script's decimal digits (Devanagari, Tamil, Bengali, ...) -> ASCII 0-9.
- squash(): additionally drops spaces/hyphens/commas, to catch IDs written with different grouping.
- is_yes(): recognises 'yes' in several scripts (scenarios can also set `user.confirm: true|false` explicitly)."""
import re, unicodedata

YES_WORDS = ("yes", "y", "haan", "han", "ji", "ok", "sure",
             "हाँ", "हां", "हा", "जी", "ठीक", "हो",            # Hindi / Marathi
             "ஆம்", "অবশ্যই", "হ্যাঁ", "అవును", "ಹೌದು", "હા", "ਹਾਂ", "അതെ",   # Tamil, Bengali, Telugu, Kannada, Gujarati, Punjabi, Malayalam
             "ହଁ", "হয়", "ہاں", "جی", "होय")                          # Odia, Assamese, Urdu, Konkani
# For languages not listed here, set `user.confirm: true|false` in the scenario: it does not depend on any word list.


def normalize(s) -> str:
    s = unicodedata.normalize("NFKC", str(s)).casefold()
    return "".join(str(unicodedata.decimal(ch)) if unicodedata.decimal(ch, None) is not None else ch for ch in s)


def squash(s) -> str:
    return re.sub(r"[\s\-,]", "", normalize(s))


def is_yes(answer) -> bool:
    a = normalize(answer).strip()
    return any(a.startswith(normalize(w)) for w in YES_WORDS)
