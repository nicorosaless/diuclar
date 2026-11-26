"""Public housing offices, protected-housing proceedings and municipal rent-zone evidence."""
import json
import re
from datetime import datetime
from urllib.parse import parse_qs, quote, urljoin, urlsplit

from bs4 import BeautifulSoup, NavigableString

from .discovery import MADRID, _download, official_url
from .education import _town
from .text import fold, words

AGENCY = "https://agenciahabitatge.gencat.cat/ca/contacte/"
OFFICE_API = "https://agenciahabitatge.gencat.cat/_vti_bin/SearchService.svc/puntsinformacio"
REGISTER = "https://aplicacions.habitatge.gencat.cat/registre/"
PROCEEDINGS = REGISTER + "apuntate/01_sorteos.jsp"
NEWS = REGISTER + "noticias/03_noticias.jsp"
NEWS_DETAIL = REGISTER + "noticias/03_noticias_detalle.jsp"
SIGNUP = REGISTER + "paginas/pagina.jsp?idPagina=10"
LOCAL_GUIDE = "https://habitatge.gencat.cat/ca/ambits/Habitatge-proteccio-oficial/faqs-acces-habitatge/"
BARCELONA = "https://www.consorcihabitatge.barcelona/ca/acces-lhabitatge/registre-de-sollicitants"
ZONES = "https://habitatge.gencat.cat/ca/ambits/preus-ingressos-i-zones/limit-preu-lloguer/llistat-municipis-zmrt/"
RENT_GUIDE = "https://habitatge.gencat.cat/ca/ambits/preus-ingressos-i-zones/limit-preu-lloguer/"
OFFICE_TYPES = {"locals": "Oficines Locals d'Habitatge", "borses": "Borses d'Habitatge",
                "ofideute": "Oficina d'Ofideute", "territorials": "Serveis Territorials"}
OFFICE_FIELDS = {"Title": "nom", "Adreca": "adreca", "Municipi": "municipi", "Barri": "barri", "Horari": "horari",
                 "Telefon": "telefon", "Telefon2": "telefon_alternatiu", "Correu": "correu",
                 "CodiPostal": "codi_postal", "TramitaCedules": "tramita_cedules"}
DATE_LABELS = {"limit inscripcio": "limit_inscripcio", "public llistats provisionals": "llistes_provisionals",
               "fi termini allegacions": "fi_allegacions", "public llistats definitius": "llistes_definitives",
               "data sorteig": "data_sorteig"}
ROUTES = {"oficines": AGENCY, "adjudicacions": PROCEEDINGS, "anuncis": NEWS,
          "anunci": NEWS, "zones_tensades": ZONES, "registre": SIGNUP}


def _key(label):
    return " ".join(words(label))


def _town_key(label):
    before, separator, suffix = label.partition(",")
    if separator and _key(suffix) in {"el", "la", "els", "les", "l"}:
        label = f"{suffix} {before}"
    return _key(label)


def _plain(markup, sep=" "):
    return BeautifulSoup(str(markup or ""), "html.parser").get_text(sep, strip=True)


def _html(url, **params):
    source, _, body = _download(url, params=params or None, max_bytes=4_000_000)
    return source, BeautifulSoup(body, "html.parser")


def _url(base, link):
    url = quote(urljoin(base, link), safe=":/?&=%+@;,#[]()!'")
    return url if official_url(url) else None


def _date(value):
    if match := re.search(r"\b\d{2}/\d{2}/\d{4}\b", value):
        try:
            return datetime.strptime(match[0], "%d/%m/%Y").date().isoformat()
        except ValueError:
            return None
    return None


def _page(records, offset, limit):
    end = offset + limit
    return {"files": records[offset:end], "total": len(records), "seguent": end if end < len(records) else None}


def offices(town, office_type, offset, limit):
    if not town and office_type != "territorials":
        return {"estat": "cal_municipi", "font": AGENCY, "opcions": [], **_page([], offset, limit)}
    source, _, body = _download(OFFICE_API, params={"categoria": OFFICE_TYPES[office_type], "nom": town or ""})
    data = json.loads(body)
    if not isinstance(data, list):
        raise ValueError("El cercador d’oficines no ha retornat una llista.")
    records = []
    for raw in data:
        item = {}
        for name, label in OFFICE_FIELDS.items():
            value = _plain(raw.get(name), " · " if label == "horari" else " ")
            if value and value.casefold() not in {"none", "null"}:
                item[label] = value.zfill(5) if label == "codi_postal" and value.isdigit() else value
        if item.get("nom"):
            records.append(item)
    return {**_page(records, offset, limit), "estat": "punts_publicats" if records else "sense_coincidencies",
            "font": AGENCY, "font_dades": source, "municipi_consultat": town, "categoria": office_type}


def _local_register(town):
    _, soup = _html(LOCAL_GUIDE)
    anchor = next((p for p in soup.find_all("p") if "municipis que tenen registre propi" in fold(p.get_text(" ", strip=True))), None)
    items = anchor.find_next_sibling("ul") if anchor else None
    if not items or items.find_previous_sibling() is not anchor:
        return {"estat": "ambit_del_registre_no_verificat", "font": LOCAL_GUIDE,
                "destinacions": [LOCAL_GUIDE, SIGNUP, AGENCY]}
    local = {_town_key(li.get_text(" ", strip=True)) for li in items.select("li")}
    if _town_key(town) == "barcelona":
        return {"estat": "registre_barcelona", "font": LOCAL_GUIDE, "destinacions": [BARCELONA]}
    if _town_key(town) in local:
        return {"estat": "registre_local_publicat", "font": LOCAL_GUIDE, "destinacions": [LOCAL_GUIDE, AGENCY]}
    return {"estat": "registre_generalitat", "font": LOCAL_GUIDE, "destinacions": [SIGNUP, REGISTER]}


def registration(town):
    result = _local_register(town) if town else {"estat": "canals_publicats", "font": LOCAL_GUIDE,
                                                  "destinacions": [SIGNUP, LOCAL_GUIDE, BARCELONA]}
    return {**result, "municipi": town, "execucio": "no_verificada", "files": [], "seguent": None}


def _draw_rows(soup, source, include_closed):
    records = []
    for title in soup.select("span.txtMa"):
        table = title.find_parent("table")
        heading = table.find_previous("span", class_="tituloTipoExpediente") if table else None
        if not heading:
            continue
        label = heading.get_text(" ", strip=True)
        active = _key(label) == "expedients actius"
        if not active and (not include_closed or _key(label) != "expedients tancats"):
            continue
        record = {"titol": " ".join(title.stripped_strings), "estat_publicat": label, "url": source}
        for field in table.select("span.txtNa"):
            key = _key(field.get_text(" ", strip=True))
            value = field.next_sibling
            if not isinstance(value, NavigableString):
                continue
            if key == "municipi":
                record["municipi"] = value.strip()
            if key in DATE_LABELS and (found := _date(value)):
                record[DATE_LABELS[key]] = found
        bases = []
        for icon in table.select('a[href] img[alt="Bases"]'):
            if base := _url(source, icon.parent["href"]):
                bases.append(base)
        record["bases"] = list(dict.fromkeys(bases))
        if cutoff := record.get("limit_inscripcio"):
            record["limit_inscripcio_superat"] = cutoff < datetime.now(MADRID).date().isoformat()
        if record["titol"]:
            records.append(record)
    return records


def adjudications(town, include_closed, offset, limit):
    source, index = _html(PROCEEDINGS)
    active = []
    for anchor in index.select('a[href*="01_sorteos.jsp"][href*="ambito="]'):
        name = anchor.get_text(" ", strip=True)
        if name and (url := _url(source, anchor["href"])):
            active.append({"municipi": name, "url": url})
    if not town:
        return {**_page(active, offset, limit), "estat": "municipis_publicats", "font": source,
                "abast": "municipis_amb_procediment_obert_al_registre", "disponibilitat": "no_verificada"}
    municipality = next((option["value"] for option in index.select("select option[value]")
                         if _town_key(option.get_text(" ", strip=True)) == _town_key(town)
                         and option["value"].isdigit()), None)
    if not municipality:
        return {**_page([], offset, limit), "estat": "municipi_no_localitzat", "font": source,
                "municipi": town, "canals_alternatius": [BARCELONA] if _town_key(town) == "barcelona" else [LOCAL_GUIDE]}
    url, page = _html(PROCEEDINGS, ambito=municipality)
    records = _draw_rows(page, url, include_closed)
    return {**_page(records, offset, limit), "estat": "expedients_publicats" if records else "sense_expedients_publicats",
            "municipi": town, "font": url, "abast": "registre_HPO", "disponibilitat": "no_verificada",
            "canals_alternatius": [BARCELONA, NEWS] if _town_key(town) == "barcelona" else [NEWS, LOCAL_GUIDE]}


def announcements(page, town, query, offset, limit):
    source, soup = _html(NEWS, numpagactual=page)
    records = []
    for anchor in soup.select("a.not[href]"):
        url = _url(source, anchor["href"])
        if not url or not re.fullmatch(r"\d{1,12}", identifier := parse_qs(urlsplit(url).query).get("idNoticia", [""])[0]):
            continue
        title = anchor.get_text(" ", strip=True)
        normalized = " " + _key(title) + " "
        if town and f" {_town_key(town)} " not in normalized or query and not set(words(query)) <= set(words(title)):
            continue
        published = anchor.parent.find_previous_sibling("div", class_="notizd")
        records.append({"id": identifier, "titol": title, "url": url,
                        "tipus_publicacio": "alerta" if fold(title).startswith("alerta") else "anunci",
                        "data_publicacio": _date(published.get_text(" ", strip=True)) if published else None})
    future = {int(value) for anchor in soup.select('a[href*="numpagactual="]')
              if (value := parse_qs(urlsplit(anchor["href"]).query).get("numpagactual", [""])[0]).isdigit()}
    return {**_page(records, offset, limit), "estat": "anuncis_publicats" if records else "sense_coincidencies_a_la_pagina",
            "font": source, "pagina": page, "pagina_seguent": min((n for n in future if n > page), default=None),
            "abast": "pagina_del_tauler_HPO", "disponibilitat": "no_verificada"}


def announcement(identifier, offset, limit):
    source, soup = _html(NEWS_DETAIL, idNoticia=identifier)
    main = soup.select_one("#contInt .ContenidoGral")
    if not main or not (title := main.find("strong")):
        return {**_page([], offset, limit), "estat": "anunci_no_localitzat", "font": source}
    docs = []
    for a in main.select("a[href]"):
        if (url := _url(source, a["href"])) and urlsplit(url).path.lower().endswith(".pdf"):
            docs.append({"titol": a.get_text(" ", strip=True), "url": url})
    return {**_page(docs, offset, limit), "estat": "anunci_publicat", "font": source,
            "titol": title.get_text(" ", strip=True), "data_publicacio": _date(main.get_text(" ", strip=True))}


def rent_zones(town, offset, limit):
    source, soup = _html(ZONES)
    records = []
    for heading in soup.select("[data-crawling=blocks] h2, [data-crawling=blocks] h3"):
        title = heading.get_text(" ", strip=True)
        match = re.search(r"dels\s+(\d+)\s+municipis.*?Resolució\s+([A-Z]+/\d+/\d{4})", title)
        if not match:
            continue
        labels = [li.get_text(" ", strip=True) for li in heading.parent.select("li")]
        if len(labels) != int(match[1]):
            raise ValueError("El llistat de municipis no coincideix amb el recompte publicat.")
        records.extend({"municipi": label, "resolucio": match[2]} for label in labels)
    if not records:
        raise ValueError("No s’han pogut identificar els llistats de municipis publicats.")
    selected = [row for row in records if not town or _town_key(row["municipi"]) == _town_key(town)]
    return {**_page(selected, offset, limit), "estat": "llistat_publicat" if selected else "municipi_no_figura_al_llistat",
            "font": source, "guia": RENT_GUIDE, "municipi": town, "abast": "llistats_publicats_per_Habitatge",
            "aplicacio_al_contracte": "no_verificada"}


def housing(mode, place, query, office_type, page, identifier, include_closed, offset, limit):
    options = _town(place)
    if place and len(options) != 1:
        return {"estat": "cal_municipi", "font": ROUTES[mode], "opcions": [name for name, _ in options],
                "files": [], "seguent": None}
    town = options[0][0] if options else None
    if mode == "oficines":
        return offices(town, office_type, offset, limit)
    if mode == "adjudicacions":
        return adjudications(town, include_closed, offset, limit)
    if mode == "anuncis":
        return announcements(page, town, query, offset, limit)
    if mode == "anunci":
        return announcement(identifier, offset, limit)
    if mode == "registre":
        return registration(town)
    return rent_zones(town, offset, limit)


def chat_args(question):
    text = fold(question)
    if re.search(r"\b(?:zona\w*\s+(?:de mercat residencial )?tens(?:ad|ionad)\w*|mercat residencial tensat|mercado residencial tensionado)\b", text):
        return {"mode": "zones_tensades", "municipi": question}
    if re.search(r"\b(?:serveis?|oficin\w*) territorials? d habitatge\b", " ".join(words(question))):
        return {"mode": "oficines", "tipus_oficina": "territorials"}
    if re.search(r"\b(?:ofideute|oficin\w*\s+(?:local\w*\s+)?(?:d )?habitatge|"
                 r"oficin\w*\s+(?:local\w*\s+)?de vivienda|bors\w* de mediacio|bolsa de mediacion)\b",
                 " ".join(words(question))):
        kind = "ofideute" if "ofideute" in text else "borses" if re.search(r"\b(?:bors|bols)", text) else "locals"
        return {"mode": "oficines", "tipus_oficina": kind, "municipi": question}
    hpo = re.search(r"\b(?:hpo|vpo|habitatg\w* (?:amb )?protegit\w*|habitatg\w* (?:amb|de) proteccio oficial|"
                    r"viviend\w* (?:de proteccion oficial|protegid\w*))\b", text)
    if not hpo:
        return None
    if re.search(r"\b(?:registre|registro|inscri\w*|apunt\w*)\b", text):
        return {"mode": "registre", **({"municipi": question} if re.search(r"\b(?:a|en)\s+\w+", text) else {})}
    if re.search(r"\b(?:anuncis?|anuncios?|avisos?|alertes?)\b", text):
        if identifier := re.search(r"\b(?:anunci|anuncio)\s+(?:hpo\s+)?([0-9]{1,12})\b", text):
            return {"mode": "anunci", "id_anunci": identifier[1]}
        return {"mode": "anuncis", **({"municipi": question} if re.search(r"\b(?:a|en)\s+\w+", text) else {})}
    if re.search(r"\b(?:adjudic\w*|promocio\w*|promocion\w*|sortei\w*|ofert\w*|disponib\w*|trobar|buscar)\b", text):
        return {"mode": "adjudicacions", **({"municipi": question} if re.search(r"\b(?:a|en)\s+\w+", text) else {})}
    return None
