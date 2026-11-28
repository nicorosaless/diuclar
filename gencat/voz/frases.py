"""Every line the call says word for word, in one place, so the TTS can synthesise them once at start.

The pipeline says these as they are (after the normaliser), so their audio never changes: the greeting, the filler,
the safe line, "not understood", the handover to a person, the keypad offer, the silence prompts, the crisis
answers and the fallback. `spoken()` gives them as the TTS receives them. Light on purpose (no Pipecat, no httpx):
the TTS server on MN5 imports it too.
"""
from eval.bench.orchestrator import SAFE
from eval.bench.prompts import GREETING
from gencat.voz import crisi, politica, teclat

FILLER = {"ca": "Un moment, ho consulto.", "es": "Un momento, lo consulto."}
NOT_UNDERSTOOD = {"ca": "Perdona, no t'he sentit bé. M'ho pots repetir?",
                  "es": "Perdona, no te he oído bien. ¿Me lo puedes repetir?"}
FALLBACK_SYSTEM = {"ca": "Ara mateix no puc atendre la consulta. Truca al 012, si us plau. Bon dia!",
                   "es": "Ahora mismo no puedo atender la consulta. Llama al 012, por favor. ¡Buenos días!"}
HANDOVER = {"ca": "Et passo amb una persona del 012, que ja té el que m'has explicat. Un moment, si us plau.",
            "es": "Te paso con una persona del 012, que ya tiene lo que me has explicado. Un momento, por favor."}
KEYS_AGAIN = "No ho he pogut llegir. Torna-ho a teclejar, si us plau, i acaba amb el coixinet."
LANGS = ("ca", "es")


def fixed():
    """[(text, language)]: what the pipeline may say verbatim. The keypad lines exist only in Catalan, but the call
    normalises them for its current language, so they are listed for both."""
    out = [(GREETING, "ca")]
    for d in (FILLER, SAFE, NOT_UNDERSTOOD, FALLBACK_SYSTEM, HANDOVER):
        out += [(d[lang], lang) for lang in LANGS]
    out += [(teclat.OFFER_ONCE, lang) for lang in LANGS] + [(KEYS_AGAIN, lang) for lang in LANGS]
    out += [(texts[lang], lang) for _, texts, _ in politica.SILENCES for lang in LANGS]
    out += [(answers[lang], lang) for answers in crisi.ANSWERS.values() for lang in LANGS]
    return out


def spoken():
    """[(text the TTS receives, language)], without repeats: the fixed lines through the normaliser, as
    CallProcessor.say sends them."""
    from gencat.voz.normalitzador import dir_en_veu
    seen, out = set(), []
    for text, lang in fixed():
        s = dir_en_veu(text, lang)
        if (s, lang) not in seen:
            seen.add((s, lang))
            out.append((s, lang))
    return out
