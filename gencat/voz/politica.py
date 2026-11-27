"""Call policies that do not need the LLM: silences, language of the call, and the per-sentence gate before the TTS."""
import re
import unicodedata

from gencat.voz.normalitzador import dir_en_veu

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


# ---------------------------------------------------------------------------------------------------------- sentences

SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
ELIGIBILITY = re.compile(r"\b(tens|te|teniu|tiene|tienes) (dret|derecho)\b|\b(compleix|cumple|cumples|compleixes) (els|los) requisits?\b")
NUMBER = re.compile(r"\d[\d.,]*\d|\d")
FALLBACK = {"ca": "Això no ho sé amb seguretat. Si vols, et passo amb una persona.",
            "es": "Eso no lo sé con seguridad. Si quieres, te paso con una persona."}


def sentences(stream_text):
    """Split what the LLM has produced so far into finished sentences and the unfinished rest."""
    parts = SENTENCE_END.split(stream_text)
    return parts[:-1], parts[-1]


def gate(sentence, support, idioma="ca"):
    """Check one sentence before it is spoken. Returns (ok, problems, spoken_text).

    support: tool results and citizen words seen in this call (numbers the agent may say). Deterministic, < 5 ms.
    A failing sentence is regenerated once by the caller; if it fails again, FALLBACK is spoken instead.
    """
    plain = re.sub(r"[.,\s]", "", support or "")
    problems = []
    for n in NUMBER.findall(sentence):
        d = re.sub(r"[.,]", "", n)
        if len(d) >= 2 and d not in plain and d not in ("012", "112", "016", "024"):
            problems.append(f"xifra sense suport: {n}")
    folded = unicodedata.normalize("NFKD", sentence.lower()).encode("ascii", "ignore").decode()
    m = ELIGIBILITY.search(folded)
    if m and not re.search(r"\b(si|no)\b", folded[max(0, m.start() - 12):m.start()]):
        problems.append("afirmació d'elegibilitat")
    return (not problems), problems, dir_en_veu(sentence, idioma)
