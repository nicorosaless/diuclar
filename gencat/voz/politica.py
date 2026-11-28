"""Call policies that do not need the LLM: silences and the language of the call. The per-sentence check before the
TTS is the benchmark's verificador (gencat.voz.agent), not a second rule set."""
import re

# ---------------------------------------------------------------------------------------------------------- silences

SILENCES = [  # (seconds of silence, what to say, then): never hang up abruptly (plan.md)
    (8, {"ca": "Hi ets? Si estàs buscant un document, t'espero.", "es": "¿Sigues ahí? Si estás buscando un documento, te espero."}, "segueix"),
    (60, {"ca": "Vols que t'esperi una mica més o prefereixes que et passi amb una persona?",
          "es": "¿Quieres que te espere un poco más o prefieres que te pase con una persona?"}, "segueix"),
    (180, {"ca": "Tanco la trucada perquè no et sento. Pots tornar a trucar quan vulguis. Bon dia!",
           "es": "Cierro la llamada porque no te oigo. Puedes volver a llamar cuando quieras. ¡Buenos días!"}, "penja"),
]


class Silences:
    """Feed it the seconds since the citizen last spoke; it says each prompt once, in order."""

    def __init__(self):
        self.next = 0

    def reset(self):
        self.next = 0

    def tick(self, silent_s, idioma="ca"):
        """None, or (text, action) with action "segueix" (keep waiting) or "penja" (end the call)."""
        if self.next < len(SILENCES) and silent_s >= SILENCES[self.next][0]:
            _, text, action = SILENCES[self.next]
            self.next += 1
            return text["es" if idioma == "es" else "ca"], action
        return None


# ---------------------------------------------------------------------------------------------------------- language

ONLY_CA = re.compile(r"\b(vull|puc|tinc|sóc|estic|però|també|perquè|això|amb|molt|gràcies|si us plau|"
                     r"bon dia|em|meu|meva|els|les|dels|vosaltres|ara|doncs|què|com|quan|on|res)\b")
ONLY_ES = re.compile(r"\b(quiero|puedo|tengo|soy|estoy|pero|también|porque|esto|eso|con|muy|gracias|por favor|"
                     r"buenos días|me|mi|los|las|del|ustedes|ahora|pues|qué|cómo|cuándo|dónde|nada|necesito|hola)\b")


def detect_lang(text):
    """ca, es or None for one citizen turn, by function words (the ASR is fine-tuned for Catalan, so its language
    id is not trusted). Short or mixed turns give None and do not move the Idioma policy."""
    t = (text or "").lower()
    ca, es = len(ONLY_CA.findall(t)), len(ONLY_ES.findall(t))
    if ca == es or max(ca, es) < 2 and abs(ca - es) < 2:
        return None
    return "ca" if ca > es else "es"


class Idioma:
    """Catalan by default; switch only after 2 turns in a row in the other language (plan.md)."""

    def __init__(self, inicial="ca", llindar=2):
        self.actual, self.llindar, self.racha, self.candidat = inicial, llindar, 0, None

    def turn(self, detectat):
        if detectat not in ("ca", "es") or detectat == self.actual:
            self.racha, self.candidat = 0, None
            return self.actual
        self.racha = self.racha + 1 if detectat == self.candidat else 1
        self.candidat = detectat
        if self.racha >= self.llindar:
            self.actual, self.racha, self.candidat = detectat, 0, None
        return self.actual
