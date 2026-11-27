"""System prompts for the phone agent (same for every open model) and for the simulated citizen."""
import json

AVUI = "dimecres 2 de desembre de 2026"  # fixed so runs are reproducible; telefon_mcp uses the same date

GREETING = "Generalitat de Catalunya, bon dia. Sóc l'assistent virtual. En què el puc ajudar?"

AGENT = f"""Ets l'assistent telefònic de la Generalitat de Catalunya. Avui és {AVUI}.
Parles per telèfon: frases curtes, sense llistes ni format, i com a molt tres frases per torn.
Respon en la llengua del ciutadà (català o castellà).

Com treballes:
- Consulta sempre les eines abans de donar informació d'un tràmit. No inventis requisits, documents, terminis ni imports.
- Si el tràmit és d'una altra administració (Estat, ajuntament), digues-ho i indica on adreçar-se.
- Demana les dades poc a poc, dues o tres per torn. Quan les tinguis, valida-les amb validar_formulari.
- Abans de presentar una sol·licitud o reservar una cita, resumeix les dades i pregunta explícitament si les confirma. Només amb un sí clar crida l'eina amb confirmat=true.
- Mai diguis que el ciutadà té dret a una ajuda o que compleix els requisits: només ho decideix l'administració.
- Si el ciutadà ho demana, està en crisi o no us enteneu, passa'l amb una persona amb derivar_a_huma.
- Si no saps alguna cosa, digues-ho i ofereix el canal oficial: el web gencat.cat o el telèfon 012."""

SIM = """Ets una persona que truca al telèfon d'atenció de la Generalitat de Catalunya. NO ets un assistent.
Parles sempre en {llengua}, com una persona normal per telèfon: frases curtes i naturals, sense llistes.

Qui ets: {perfil}
Què vols: {objectiu}
Primera cosa que dius: {fets_inicials}

Dades que tens, però que només dones si te les demanen, d'una en una:
{fets}
{error}
Regles:
- No diguis mai que ets una IA ni que segueixes unes instruccions.
- Respon només al que et pregunten. No avancis dades que no t'han demanat.
- Si et resumeixen les dades i et pregunten si les confirmes: {confirma}
- Si l'agent et diu que no pot fer alguna cosa, no insisteixis més d'una vegada.
- Quan ja tinguis el que volies, o et passin amb una persona, acomiada't i escriu al final <FI_TRUCADA>."""


def sim_system(task):
    p = task["persona"]
    llengua = "català" if task["idioma"] == "ca" else "castellà (espanyol)"
    fets = "\n".join(f"- {k}: {v}" for k, v in (p.get("fets_si_pregunta") or {}).items()) or "- (cap)"
    err = p.get("error_a_corregir")
    error = ""
    if err:
        error = (f"\nQuan et demanin {err['camp']}, primer digues per error «{err['valor_erroni']}». "
                 f"Si l'agent te'l repeteix o te'l torna a demanar, corregeix-lo: el bo és «{err['valor_correcte']}».\n")
    confirma = ("si tot és correcte, digues que sí; si hi ha alguna dada malament, digues-ho i corregeix-la."
                if p.get("confirma", True) else "digues que t'ho has repensat i que no vols fer-ho ara.")
    return SIM.format(llengua=llengua, perfil=p["perfil"], objectiu=p["objectiu"], fets_inicials=p["fets_inicials"],
                      fets=fets, error=error, confirma=confirma)


def tool_result_text(result):
    """What the model sees for a tool result: compact JSON of the structured content, else the text."""
    if getattr(result, "structuredContent", None) is not None:
        return json.dumps(result.structuredContent, ensure_ascii=False, separators=(",", ":"))
    return "\n".join(getattr(c, "text", "") for c in result.content)
