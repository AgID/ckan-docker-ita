"""
Regole di normalizzazione "pure" (nessun import CKAN): caricamento di
subcatalogs.json, match dell'ente, licenze, formati, date, identificatori.

Tutto cio' che qui e' hardcoded lo era gia' nelle patch storiche di
ckan-docker-ita su ckanext-dcat 1.x; e' stato solo raccolto in un posto solo.
"""
import json
import logging
import os
import re

log = logging.getLogger(__name__)

PUBLIC_ACCESS_RIGHTS = "http://publications.europa.eu/resource/authority/access-right/PUBLIC"
HVD_LEGISLATION = "http://data.europa.eu/eli/reg_impl/2023/138/oj"
# dcatap:applicableLegislation per i dataset non HVD (solo in serializzazione):
# Direttiva Open Data 2019/1024, oppure Data Governance Act 2022/868 per i dataset DGA
OPEN_DATA_DIRECTIVE = "http://data.europa.eu/eli/dir/2019/1024/oj"
DGA_REGULATION = "http://data.europa.eu/eli/reg/2022/868/oj"


# dct:relation di ripiego: ricerca dei dataset dello stesso titolare.
# Segnaposto: {site_url}, {holder} (codificato), {qholder} (tra virgolette,
# codificato). Il default usa la ricerca di CKAN, che trasforma holder_name=...
# in un filtro fq. dati.gov.it: https://www.dati.gov.it/view-dataset?holder_name={qholder}
RELATION_URL_DEFAULT = "{site_url}/dataset/?holder_name={holder}"


def holder_relation_url(dataset_dict, site_url, template=None):
    """URL della ricerca per titolare (holder_name, poi titolo dell'organizzazione)."""
    from urllib.parse import quote
    # Prima l'extra: nei risultati di package_search (che alimentano
    # catalog.ttl) holder_name di primo livello vale il titolo
    # dell'organizzazione; il titolare vero sta negli extra. In package_show
    # gli extra sono gia' al primo livello e la lista e' vuota.
    holder = _get_extra(dataset_dict, "holder_name") or dataset_dict.get("holder_name")
    if not holder:
        holder = (dataset_dict.get("organization") or {}).get("title")
    holder = (holder or "").strip()
    site_url = (site_url or "").rstrip("/")
    if not holder or not site_url:
        return None
    template = template or RELATION_URL_DEFAULT
    try:
        return template.format(site_url=site_url,
                               holder=quote(holder, safe=""),
                               qholder=quote('"%s"' % holder, safe=""))
    except (KeyError, IndexError, ValueError):
        log.warning("[dcatita] ckanext.dcatita.relation_url non valida: %r", template)
        return None


def default_legislation(access_rights, is_hvd=False):
    """ELI da dichiarare quando il dataset non ha applicableLegislation.
    Un dataset con categoria HVD ma senza ELI non deve uscire con la Direttiva."""
    if is_hvd:
        return HVD_LEGISLATION
    if "RESTRICTED" in str(access_rights or "").upper():
        return DGA_REGULATION
    return OPEN_DATA_DIRECTIVE
FREQ_AUTHORITY = "http://publications.europa.eu/resource/authority/frequency/"
THEME_AUTHORITY = "http://publications.europa.eu/resource/authority/data-theme/"
LANG_AUTHORITY = "http://publications.europa.eu/resource/authority/language/"
FILETYPE_AUTHORITY = "http://publications.europa.eu/resource/authority/file-type/"
IANA_MEDIA_TYPES = "https://iana.org/assignments/media-types/"
FALLBACK_LICENSE = "http://creativecommons.org/licenses/by/4.0/"
# 26.10.26 valori di default raccomandati DCAT-AP 3
DEFAULT_AVAILABILITY = "http://publications.europa.eu/resource/authority/planned-availability/STABLE"
CATALOG_SPATIAL = "http://publications.europa.eu/resource/authority/country/ITA"
SPDX_SHA1 = "http://spdx.org/rdf/terms#checksumAlgorithm_sha1"
# adms:status della distribuzione. La shape DCAT-AP 3.0 :StatusRestriction (il
# validatore di data.europa.eu la applica come dcatap300level1) impone insieme:
#   1. un concetto del vocabolario EU "distribution-status";
#   2. la tripla skos:inScheme PRESENTE NEL GRAFO pubblicato (il validatore non
#      dereferenzia il NAL).
# Senza la 2 il warning StatusRestrictionADMS scatta con qualunque URI, ADMS
# compreso: su EDP 205.860 warning con purl.org/adms/status/Completed e 17.216
# con l'URI EU "nudo"; le ~3.600 distribuzioni pulite hanno URI EU + inScheme.
DISTRIBUTION_STATUS_SCHEME = (
    "http://publications.europa.eu/resource/authority/distribution-status"
)
DISTRIBUTION_STATUS_COMPLETED = DISTRIBUTION_STATUS_SCHEME + "/COMPLETED"

_CONFIG = None


# ---------------------------------------------------------------------------
# Caricamento configurazione
# ---------------------------------------------------------------------------
def load_config(path=None, extra_path=None):
    """Carica (una volta) subcatalogs.json. `path` puo' venire da ckan.ini.

    `extra_path` (ckanext.dcatita.subcatalogs_extra_file): file locale
    dell'istanza con altre voci "subcatalogs", messe PRIMA di quelle del file
    principale (vince la prima che matcha). Serve per le mappe di cataloghi
    propri dell'istanza senza modificare il file distribuito con l'estensione.
    """
    global _CONFIG
    if _CONFIG is not None:
        return _CONFIG
    if not path or not extra_path:
        # chiamata senza argomenti (es. dalle funzioni di questo modulo):
        # si leggono comunque le opzioni di ckan.ini, se disponibili
        try:
            from ckan.plugins import toolkit as _tk
            path = path or _tk.config.get("ckanext.dcatita.subcatalogs_file")
            extra_path = extra_path or _tk.config.get("ckanext.dcatita.subcatalogs_extra_file")
        except Exception:
            pass
    if not path:
        path = os.path.join(os.path.dirname(__file__), "subcatalogs.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if extra_path:
        try:
            with open(extra_path, encoding="utf-8") as f:
                extra = json.load(f)
            voci = extra.get("subcatalogs", []) if isinstance(extra, dict) else extra
            data["subcatalogs"] = list(voci) + list(data.get("subcatalogs", []))
            log.info("dcatita: aggiunte %d voci da %s", len(voci), extra_path)
        except Exception as e:
            log.error("dcatita: impossibile leggere %s: %r", extra_path, e)
    # rimuovo le chiavi di documentazione
    for k in ("publisher_type_by_ipa_prefix", "license_map", "license_map_graph", "mimetype_by_format"):
        data.setdefault(k, {}).pop("_doc", None)
    data.pop("_doc", None)
    _CONFIG = data
    log.info("dcatita: caricato %s (%d subcatalog)", path, len(data.get("subcatalogs", [])))
    return _CONFIG


def reset_config():
    global _CONFIG
    _CONFIG = None


def match_subcatalog(dataset_dict, cfg=None):
    """Ritorna la voce di subcatalogs.json che matcha il dataset, o None."""
    cfg = cfg or load_config()
    default_field = cfg.get("match_field", "holder_identifier")
    for entry in cfg.get("subcatalogs", []):
        field = entry.get("match_field", default_field)
        value = dataset_dict.get(field) or _get_extra(dataset_dict, field) or ""
        if not value:
            continue
        # "match_exact": true -> confronto esatto (senza maiuscole/spazi) invece
        # della sottostringa: un codice corto come "aci" altrimenti scatta su
        # qualunque valore che lo contenga (es. "Consiglio di bacino ...").
        exact = entry.get("match_exact", False)
        for needle in entry.get("match", []):
            if (value.strip().lower() == needle.strip().lower()) if exact else (needle in value):
                return entry
    return None


def publisher_type_from_ipa(holder_identifier, cfg=None):
    cfg = cfg or load_config()
    if not holder_identifier:
        return None
    table = cfg.get("publisher_type_by_ipa_prefix", {})
    # prefissi (r_, m_, c_, p_) e nomi (inps, inail, ...) — la prima che matcha
    for key, uri in table.items():
        if key.endswith("_"):
            if holder_identifier.startswith(key):
                return uri
        elif key in holder_identifier:
            return uri
    return None


# ---------------------------------------------------------------------------
# Helper generici
# ---------------------------------------------------------------------------
def _get_extra(dataset_dict, key):
    for ex in dataset_dict.get("extras") or []:
        if ex.get("key") == key:
            return ex.get("value")
    return None


def set_extra(dataset_dict, key, value):
    extras = dataset_dict.setdefault("extras", [])
    for ex in extras:
        if ex.get("key") == key:
            ex["value"] = value
            return
    extras.append({"key": key, "value": value})


def dedup_extras(dataset_dict):
    seen, out = set(), []
    for ex in dataset_dict.get("extras") or []:
        k = ex.get("key")
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(ex)
    dataset_dict["extras"] = out
    return dataset_dict


def scalar_from_json_list(value):
    """'["a"]' -> 'a'; ['a','b'] -> 'a'. Le patch storiche riducevano
    hvd_category / applicable_legislation a un solo valore."""
    if value is None:
        return value
    if isinstance(value, (list, tuple)):
        return value[0] if value else ""
    if isinstance(value, str) and value.strip().startswith("["):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed[0] if parsed else ""
        except ValueError:
            pass
    return value


# ---------------------------------------------------------------------------
# Identificatori, email, url
# ---------------------------------------------------------------------------
def sanitize_identifier(value):
    if not value:
        return value
    if " " in value or "http" in value:
        value = re.sub(r"[^a-zA-Z0-9:_]", "", value)
    return value


_EMAIL_BAD = (" ", "\u00a9", ";")


def clean_email(value):
    if not value:
        return value
    if any(b in value for b in _EMAIL_BAD):
        return ""
    return value.replace("]", "")


def clean_dataset_url(value):
    """Landing page: scarta valori non-http o le doppie landing page note."""
    if not value:
        return value
    v = value.replace("http://bdap-opendata.rgs.mef.gov.it/", "https://bdap-opendata.rgs.mef.gov.it/")
    low = v.lower()
    if "onsiglio" in low or "servizieducativi" in low or "serviziocontratti" in low:
        return ""
    if not low.startswith("http"):
        return ""
    return v


def clean_resource_url(value):
    if not value:
        return value
    return value.replace("'", "%27").replace(" ", "%20")


# ---------------------------------------------------------------------------
# Licenze
# ---------------------------------------------------------------------------
def normalize_license(value, cfg=None, side="parse"):
    """Mapping esatto delle URI di licenza, seguito a catena (max 3 passi)
    cosi' il risultato non dipende dall'ordine delle voci.
    side="parse": voci di license_map (dati harvestati, cio' che dcatapit
    riconosce dal document URI); side="graph": solo license_map_graph
    (rifinitura del TTL)."""
    if not value or not isinstance(value, str):
        return value
    cfg = cfg or load_config()
    table = cfg.get("license_map_graph" if side == "graph" else "license_map", {})
    value = value.replace("deed.it", "").strip()
    for _ in range(3):
        new = table.get(value)
        if not new or new == value:
            break
        value = new
    return value


# ---------------------------------------------------------------------------
# Date
# ---------------------------------------------------------------------------
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def to_date_only(value):
    """'2025-06-04T18:17:21Z' -> '2025-06-04'. Ricorsiva su liste/dict."""
    if value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [to_date_only(v) for v in value]
    if isinstance(value, dict):
        return {k: to_date_only(v) for k, v in value.items()}
    v = str(value).strip()
    if _ISO_DATE.match(v):
        return v[:10]
    return v


def normalize_temporal(dataset_dict):
    """Ogni chiave (dataset ed extras) contenente 'temporal' -> solo data.
    temporal_coverage puo' essere una stringa JSON di dict: si normalizza
    dentro e si riserializza (il validator dcatapit la vuole cosi')."""
    for k in list(dataset_dict.keys()):
        if "temporal" not in str(k).lower():
            continue
        v = dataset_dict.get(k)
        if isinstance(v, str) and v.strip().startswith("["):
            try:
                parsed = json.loads(v)
                dataset_dict[k] = json.dumps(to_date_only(parsed))
                continue
            except ValueError:
                pass
        dataset_dict[k] = to_date_only(v)
    for ex in dataset_dict.get("extras") or []:
        if "temporal" in str(ex.get("key", "")).lower():
            ex["value"] = to_date_only(ex.get("value"))
    return dataset_dict


# ---------------------------------------------------------------------------
# Frequenza, temi, lingue
# ---------------------------------------------------------------------------
def normalize_frequency_value(value):
    if not value:
        return "UNKNOWN"
    return str(value).replace("Dato non disponibile", "UNKNOWN")


def frequency_uri(value):
    """Valore CKAN (es. 'ANNUAL', 'Sconosciuta') -> URI del vocabolario EU."""
    v = str(value)
    if "Sconosciuta" in v:
        return FREQ_AUTHORITY + "UNKNOWN"
    if v.startswith("http"):
        return v
    return FREQ_AUTHORITY + v


def theme_uri(value):
    v = str(value).replace('["', "").replace('"]', "")
    return v if v.startswith("http") else THEME_AUTHORITY + v


def language_uri(value):
    v = str(value).replace('["', "").replace('"]', "")
    return v if "authority" in v else LANG_AUTHORITY + v


# ---------------------------------------------------------------------------
# Formati e media type
# ---------------------------------------------------------------------------
# (sottostringa nel formato, formato normalizzato) — in ordine di priorita'
_FORMAT_BY_FORMAT = (
    ("geo json", "GEOJSON"), ("GEOJSON", "GEOJSON"), ("csv-semicolon", "CSV"),
    ("csv-", "CSV"), ("CSV-", "CSV"), ("csv", "CSV"), ("CSV", "CSV"),
    ("-link", "HTML"), ("link", "HTML_SIMPL"), ("zip", "ZIP"), ("ZIP", "ZIP"),
    ("pdf", "PDF"), ("PDF", "PDF"), ("doc", "DOC"), ("xls", "XLS"),
    ("esri", "SHP"), ("kml", "KML"), ("ov2", "BIN"), ("OV2", "BIN"),
    ("wms", "WMS"), ("wfs", "WFS"), ("gml", "GML"), ("OData", "XML"),
)
# (sottostringa nell'url, formato) — usata quando il formato e' assente/placeholder
_FORMAT_BY_URL = (
    ("turtle", "RDF_TURTLE"), (".ttl", "RDF_TURTLE"), ("geojson", "GEOJSON"),
    ("gml", "GML"), ("sparql", "SPARQLQ"), ("rdf", "RDF"), ("xlsx", "XLSX"),
    ("xls", "XLSX"), ("download-metadata", "ZIP"), ("zip(", "ZIP"), ("zip", "ZIP"),
    (".csv", "CSV"), ("json", "JSON"), ("xsd", "XML"), ("xml", "XML"),
    ("pdf", "PDF"), ("ov2", "BIN"), ("fgb", "SHP"), ("shp", "SHP"), ("kml", "KML"),
    ("umap.openstreetmap", "HTML_SIMPL"), ("infogram.com", "HTML_SIMPL"),
    ("pubhtml", "HTML_SIMPL"),
)
_PLACEHOLDER_FORMATS = ("OP_DATPRO", "ARC", "")


def normalize_format(fmt, url=None):
    """Formato leggibile e stabile a partire dal formato dichiarato e/o dall'URL."""
    fmt = (fmt or "").replace(FILETYPE_AUTHORITY, "")
    if fmt and not fmt.startswith("http"):
        for needle, out in _FORMAT_BY_FORMAT:
            if needle in fmt:
                fmt = out
                break
    low_url = (url or "").lower()
    if (fmt in _PLACEHOLDER_FORMATS or fmt.startswith("http")) and low_url:
        for needle, out in _FORMAT_BY_URL:
            if needle in low_url:
                return out
    if "N/N" in (url or ""):
        return fmt
    return fmt


def mimetype_for_format(fmt, cfg=None):
    """Ritorna l'URI IANA del media type per il formato, o None."""
    if not fmt:
        return None
    cfg = cfg or load_config()
    f = fmt.upper()
    for key, mt in cfg.get("mimetype_by_format", {}).items():
        if key in f:
            return mt if mt.startswith("http") else IANA_MEDIA_TYPES + mt
    return None


# ---------------------------------------------------------------------------
# dct:provenance
# ---------------------------------------------------------------------------
# Indicatore "Origine" del modello MQA di data.europa.eu (Riutilizzabilita', 0,25).
# Il testo si compone solo da dati certi gia' presenti nel dataset harvestato:
# nessuna affermazione inventata.
PROVENANCE_TEMPLATE = (
    "Dataset pubblicato da {holder_name} nel catalogo {source_catalog_title} "
    "({source_catalog_homepage}), acquisito da {site_title} tramite harvesting."
)
PROVENANCE_TEMPLATE_NO_CATALOG = (
    "Dataset pubblicato da {holder_name}, acquisito da {site_title} tramite "
    "harvesting dalla sorgente {source_url}."
)


def build_provenance(dataset_dict, site_title, source_url=None, template=None, cfg=None):
    """Testo di dct:provenance per un dataset harvestato, o None se non ci sono
    dati sufficienti (meglio nessuna provenance che una generica).

    Ordine: catalogo d'origine noto -> template completo; solo ente titolare ->
    template ridotto con l'URL della harvest source; niente ente -> None.
    """
    holder = (dataset_dict.get("holder_name")
              or _get_extra(dataset_dict, "holder_name") or "")
    holder = localize(holder)
    if not holder or not site_title:
        return None

    cat_title = localize(_get_extra(dataset_dict, "source_catalog_title") or "")
    cat_home = _get_extra(dataset_dict, "source_catalog_homepage") or ""
    if cat_title and cat_home and cat_title.lower() not in ("portale dati aperti",):
        return (template or PROVENANCE_TEMPLATE).format(
            holder_name=holder, source_catalog_title=cat_title,
            source_catalog_homepage=cat_home.rstrip("/"), site_title=site_title)

    if source_url:
        return PROVENANCE_TEMPLATE_NO_CATALOG.format(
            holder_name=holder, site_title=site_title, source_url=source_url)
    return None


def source_provenance(graph, dataset_ref, default_lang="it"):
    """dct:provenance del catalogo d'origine: (testo, id dei nodi).

    Il testo e' il letterale o l'rdfs:label del dct:ProvenanceStatement, con
    preferenza per la lingua di default, poi senza lingua, poi la prima
    disponibile; None se non c'e'. Gli id dei nodi servono a scartare il valore
    che il parser di base salva al posto del testo.
    """
    from rdflib import Literal
    from rdflib.namespace import DCTERMS, RDFS
    best, node_ids = {}, set()
    for o in graph.objects(dataset_ref, DCTERMS.provenance):
        if isinstance(o, Literal):
            labels = [o]
        else:
            node_ids.add(str(o))
            labels = list(graph.objects(o, RDFS.label))
        for lab in labels:
            if not isinstance(lab, Literal) or not str(lab).strip():
                continue
            rank = 0 if lab.language == default_lang else (1 if not lab.language else 2)
            best.setdefault(rank, str(lab).strip())
    return (best[min(best)] if best else None), node_ids


# Serializzazione (05.10.26): la provenance si scrive nel DB solo quando il
# dataset viene harvestato. Quelli harvestati prima della regola e mai piu'
# ripassati, e quelli inseriti a mano, ne restano senza: un export completo
# verso data.europa.eu non basterebbe. export_provenance compone lo stesso testo
# al momento della serializzazione, senza salvare nulla.
PROVENANCE_TEMPLATE_HARVESTED = (
    "Dataset pubblicato da {holder_name}, acquisito da {site_title} tramite harvesting."
)
PROVENANCE_TEMPLATE_DIRECT = (
    "Dataset pubblicato da {holder_name} direttamente su {site_title}."
)


def _value(dataset_dict, key):
    return dataset_dict.get(key) or _get_extra(dataset_dict, key)


def export_provenance(dataset_dict, site_title, template=None):
    """Testo di dct:provenance per la serializzazione di un dataset che non
    ne ha una, o None se mancano i dati certi (ente, titolo del sito).

    Harvestato: stessa regola di build_provenance; senza catalogo d'origine,
    e senza l'URL della harvest source (non disponibile qui), un testo ridotto.
    Inserito direttamente: una formula che non parla di harvesting.
    """
    if _value(dataset_dict, "provenance") or not site_title:
        return None
    harvested = bool(_value(dataset_dict, "harvest_source_id")
                     or _value(dataset_dict, "harvest_object_id"))
    if harvested:
        text = build_provenance(dataset_dict, site_title, template=template)
        if text:
            return text
        holder = localize(_value(dataset_dict, "holder_name") or "")
        if not holder:
            return None
        return PROVENANCE_TEMPLATE_HARVESTED.format(holder_name=holder, site_title=site_title)
    holder = localize(_value(dataset_dict, "holder_name")
                      or (dataset_dict.get("organization") or {}).get("title") or "")
    if not holder:
        return None
    return PROVENANCE_TEMPLATE_DIRECT.format(holder_name=holder, site_title=site_title)


def localize(value, lang="it"):
    """Alcuni cataloghi valorizzano i campi multilingua con un dict
    {'it': '...', 'en': '...'}: qui se ne prende un solo valore."""
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("{") and text.endswith("}"):
            try:
                value = json.loads(text)
            except ValueError:
                return text
        else:
            return text
    if isinstance(value, dict):
        for key in (lang, "it", "en"):
            if value.get(key):
                return str(value[key])
        for item in value.values():
            if item:
                return str(item)
        return ""
    return str(value or "")


def clean_tag(name):
    """Versione minimale di ckan.lib.munge.munge_tag (per usi senza CKAN)."""
    name = re.sub(r"[^\w\-. ]", "", name or "").strip().lower()
    name = re.sub(r"\s+", " ", name)
    return name[:100]


# ---------------------------------------------------------------------------
# dcat:landingPage (usata dal profilo it_dcat_ap di dcatapit)
# ---------------------------------------------------------------------------
def landing_page(dataset_dict, site_base, dataset_uri_value, cfg=None):
    """Ritorna l'URI di dcat:landingPage secondo la voce `landing` di
    subcatalogs.json (oppure il default <site>/dataset/<name>/#).

    site_base: ckanext.dcat.base_uri senza slash finale
    dataset_uri_value: ckanext.dcat.utils.dataset_uri(dataset_dict)
    """
    cfg = cfg or load_config()
    entry = match_subcatalog(dataset_dict, cfg) or {}
    land = entry.get("landing") or {}
    mode = land.get("mode", "name")
    name = dataset_dict.get("name")
    base = (land.get("base") or "").rstrip("/")

    if mode == "url":
        uri = dataset_dict.get("url") or ""
    elif mode == "fixed":
        uri = land.get("value") or ""
    elif mode == "uri":
        uri = str(dataset_uri_value or "")
        if base and uri.startswith(site_base):
            uri = base + uri[len(site_base):]
    else:  # name
        uri = f"{site_base}/dataset/{name}" if name else str(dataset_uri_value or "")
        if base and uri.startswith(site_base):
            uri = base + uri[len(site_base):]
    for s in land.get("strip", []):
        uri = uri.replace(s, "")

    # override esplicito dalla sorgente
    override = _get_extra(dataset_dict, "landingpage")
    if override:
        uri = override
    uri = uri.replace("documento:pubblico", "documento_pubblico")
    if not uri or "http" not in uri:
        return None

    uri = uri.rstrip("/")
    if land.get("slash", True) and not override:
        uri += "/"
    if not uri.endswith("#"):
        uri += "#"
    return re.sub(r"(?<!:)/{2,}", "/", uri)
