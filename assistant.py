"""Local Gencat service locator. Uses Python's standard library and Ollama."""
import argparse
import json
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen

MODEL = "ainahack-salamandra:2606-q5"
DEPENDENCIA = "https://tramits.gencat.cat/ca/tramits/tramits-temes/Reconeixement-de-la-situacio-de-dependencia"
ATENCIO = "https://web.gencat.cat/ca/ciutadania/atenem/"

# Short editorial summaries of official pages, checked on 2026-11-25.
ROUTES = {
    "inicial": (
        "Primera valoració de dependència, encara no té grau.",
        "Pots demanar la valoració inicial de dependència. Obre el tràmit i consulta l’apartat «Documentació» abans de començar la sol·licitud.",
        DEPENDENCIA + "?moda=1"),
    "revisio": (
        "Ja té grau de dependència i la situació ha canviat des de la valoració.",
        "Consulta com demanar la revisió del grau de dependència. Si la situació ha canviat de manera important, el tràmit preveu que puguis demanar-la abans dels sis mesos des de l’última resolució.",
        DEPENDENCIA + "?moda=1"),
    "reclamacio": (
        "Discrepància amb la resolució de dependència rebuda.",
        "Si discrepes de la resolució, consulta l’opció «Presentar un recurs contra la resolució de dependència». Revisa-hi el termini i com presentar-lo.",
        DEPENDENCIA + "?moda=5"),
    "estat": (
        "Vol consultar el progrés d’un tràmit que ja ha presentat a la Generalitat.",
        "Pots consultar l’Àrea privada. Per fer la consulta directa et calen el codi ID del tràmit i el número del document que vas indicar a la sol·licitud. La pàgina també recull els tràmits amb portal propi.",
        ATENCIO + "veure-estat-del-meu-tramit"),
    "cita": (
        "Demanar, modificar o anul·lar una cita d’atenció ciutadana.",
        "Des de la pàgina de cites pots demanar hora o canviar o anul·lar una cita existent. Per demanar-ne una, també pots trucar al 012.",
        ATENCIO + "demanar-cita"),
    "video": (
        "Ajuda d’un agent per videotrucada per fer una gestió des de casa.",
        "Consulta si el teu tràmit admet videoatenció i demana cita. Per a la videotrucada et calen connexió, càmera, micròfon, altaveus i un document identificatiu amb fotografia.",
        ATENCIO + "servei-videoatencio"),
    "pregunta": (
        "Necessita ajuda per a les activitats quotidianes però falta saber si ja té grau de dependència.",
        "A la persona que necessita ajuda, ja li han reconegut algun grau de dependència o seria la primera valoració?", None),
    "fora": (
        "La petició concreta no queda resolta per cap de les opcions anteriors.",
        "Aquesta consulta queda fora del meu catàleg actual. Pots consultar el cercador de la Generalitat.", "https://web.gencat.cat/ca/"),
}
INSTRUCTION = (
    "Classifica la petició actual segons el catàleg següent. Interpreta la resposta breu "
    "en el context de la conversa. Tria fora si cap fitxa dona resposta a la petició concreta.\n"
    + "\n".join(f"{key}: {entry[0]}" for key, entry in ROUTES.items())
)


def classify(messages):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": INSTRUCTION}, *messages],
        "stream": False,
        "format": {"type": "object", "properties": {
            "ruta": {"type": "string", "enum": list(ROUTES)}}, "required": ["ruta"]},
        "options": {"num_predict": 40},
    }
    request = Request("http://localhost:11434/api/chat", json.dumps(payload).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        result = json.load(response)
    return json.loads(result["message"]["content"])["ruta"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    messages = []
    while True:
        try:
            question = args.question or input("Tu> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question:
            break
        messages.append({"role": "user", "content": question})
        try:
            route = classify(messages)
        except (URLError, TimeoutError, KeyError, ValueError) as exc:
            sys.exit(f"Ollama error ({exc}). Start Ollama and run ./setup.sh.")
        _, answer, link = ROUTES[route]
        print(answer)
        if link:
            print(link)
        if args.question:
            break
        messages.append({"role": "assistant", "content": answer})
        messages = messages[-6:]


if __name__ == "__main__":
    main()
