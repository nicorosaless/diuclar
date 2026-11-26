"""Contact details for every Catalan local authority, from the Generalitat's Municat register.

Dataset 6nei-4b44 ("Dades generals dels ens locals de Catalunya") publishes each ajuntament,
consell comarcal, diputació, EMD and the AMB with address, phone, email, website and hours.
Population nuclei carry their municipality, so a village name resolves to the right ajuntament.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .text import fold

DATASET = "https://analisi.transparenciacatalunya.cat/resource/6nei-4b44.json"
SOURCE = "https://analisi.transparenciacatalunya.cat/d/6nei-4b44"
PATH = Path(__file__).resolve().parents[1] / "data" / "local-authorities.json"
TYPES = {"Municipis": "ajuntament", "Comarques": "consell_comarcal", "Províncies": "diputacio",
         "Entitats municipals descentralitzades": "emd", "Entitats metropolitanes": "entitat_metropolitana"}
FIELDS = ("nom_complert", "adre_a", "codipostal", "localitat_cp", "telefon", "e_mail", "web", "horari",
          "comarca", "provincia", "codi_ens", "municipi", "municat", "data_actualitzacio")


def _web(value):
    if not value:
        return None
    value = "https://" + re.sub(r"^(?:https?:?/*)+", "", value.strip(), flags=re.I)
    return value if "." in (urlsplit(value).hostname or "") else None


def refresh(path=PATH):
    rows, offset = [], 0
    while True:
        batch = httpx.get(DATASET, params={"$limit": 5000, "$offset": offset, "$order": ":id"}, timeout=60).json()
        rows += batch
        if len(batch) < 5000:
            break
        offset += 5000
    authorities, nuclei = [], {}
    for row in rows:
        kind = TYPES.get(row.get("nomtipus"))
        if kind and row.get("dissolt") != "S":
            record = {"tipus": kind, **{k: row[k] for k in FIELDS if row.get(k)}}
            record["web"] = _web(row.get("web"))
            record["municat"] = (row.get("municat") or {}).get("url")
            authorities.append({k: v for k, v in record.items() if v})
        elif row.get("nomtipus") in {"Nuclis", "Entitats de població"} and row.get("nom_complert") and row.get("municipi"):
            nuclei.setdefault(fold(row["nom_complert"]), set()).add(row["municipi"])
    data = {"font": SOURCE, "descarregat": datetime.now(timezone.utc).isoformat(), "ens": authorities,
            "nuclis": {name: sorted(m) for name, m in nuclei.items()}}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return data


_CACHE = None


def snapshot():
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(PATH.read_text()) if PATH.exists() else refresh()
    return _CACHE


def web_hosts():
    """Hostnames of every local authority's published website (for the official-URL allowlist)."""
    hosts = set()
    for row in snapshot()["ens"]:
        host = urlsplit(row.get("web") or "").hostname
        if host and "." in host:
            hosts.add(host.removeprefix("www."))
    return hosts


def _uninvert(name):
    """"Tres Creus, les" -> "les tres creus"."""
    head, sep, article = name.rpartition(", ")
    if sep and article in {"el", "la", "els", "les", "l'", "l’", "es", "era", "eth", "es"}:
        return f"{article} {head}" if not article.endswith(("'", "’")) else article + head
    return name


def _names(name):
    """Fold a published name and its inverted index form ("Cogul, el" -> "el cogul")."""
    folded = _uninvert(fold(name).strip())
    out = {folded}
    for prefix in ("ajuntament de ", "ajuntament d'", "ajuntament d’", "consell comarcal del ",
                   "consell comarcal de la ", "consell comarcal de l'", "consell comarcal de ", "consell comarcal d'",
                   "conselh generau d'", "entitat municipal descentralitzada de ", "entitat municipal descentralitzada d'",
                   "diputacio de "):
        if folded.startswith(prefix):
            out.add(folded[len(prefix):])
    for article in ("el ", "la ", "els ", "les ", "l'", "l’"):
        for item in list(out):
            if item.startswith(article):
                out.add(item[len(article):])
    return out


def lookup(q, tipus=None, inici=0, limit=10):
    data = snapshot()
    target = fold(q).strip(" ?.!")
    target = {"vall d'aran": "aran", "val d'aran": "aran", "vall d’aran": "aran", "val d’aran": "aran"}.get(target, target)
    rows = [r for r in data["ens"] if not tipus or r["tipus"] == tipus]
    exact = [r for r in rows if target in _names(r.get("municipi", "")) and r["tipus"] == "ajuntament"
             or target in _names(r.get("nom_complert", "")) or target in _names(r.get("comarca", ""))
             and r["tipus"] == "consell_comarcal"]
    via_nucli = []
    if not exact:
        names = {name for key in data["nuclis"] for name in [key] if target in _names(key)}
        for municipality in sorted({m for name in names for m in data["nuclis"][name]}):
            via_nucli += [r for r in rows if r["tipus"] == "ajuntament" and r.get("municipi") == municipality]
    partial = [] if exact or via_nucli else [
        r for r in rows if target and any(target in n for n in _names(r.get("nom_complert", "")))]
    found = exact or via_nucli or partial
    end = inici + limit
    result = {"font": data["font"], "dades_actualitzades": data["descarregat"][:10], "total": len(found),
              "ens": found[inici:end], "seguent": end if end < len(found) else None}
    if via_nucli:
        result["avís"] = f"«{q}» és un nucli de població; es mostra l'ajuntament del municipi."
    if not found:
        result["estat"] = "sense_resultats"
    else:
        result["estat"] = "resultats_publicats"
    return result
