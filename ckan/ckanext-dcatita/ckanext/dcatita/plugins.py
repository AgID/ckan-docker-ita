"""
Plugin CKAN di ckanext-dcatita.

- DCATItaHarvestPlugin: implementa IDCATRDFHarvester (ckanext-dcat >= 2.4) e
  applica alle risorse harvestate le normalizzazioni che nel vecchio stack
  vivevano dentro patch a rdf.py / euro_dcat_ap.py.
- DCATItaURIPlugin: implementa IDCATURIGenerator e riscrive le URI di dataset e
  distribuzioni con la base del catalogo d'origine (subcatalogs.json).

Opzioni ckan.ini (tutte facoltative):
  ckanext.dcatita.subcatalogs_file        = /path/subcatalogs.json
  ckanext.dcatita.subcatalogs_extra_file  = /path/voci-locali.json  (voci aggiunte in testa)
  ckanext.dcatita.harvest_verify_ssl      = false   (default: false, come lo stack 2.10)
  ckanext.dcatita.default_applicable_legislation = true  (imposta l'ELI HVD in creazione se assente e il dataset ha hvd_category)
"""
import json
import logging

import ckan.plugins as p
import ckan.plugins.toolkit as tk
from ckan.lib.plugins import DefaultTranslation

from ckanext.dcat.interfaces import IDCATRDFHarvester

try:  # ckanext-dcat >= 2.4 (CKAN 2.12). Su CKAN 2.10 / dcat 1.x non esiste:
    from ckanext.dcat.interfaces import IDCATURIGenerator
except ImportError:  # l'estensione resta installabile, senza il plugin dcatita_uri
    IDCATURIGenerator = None
from ckanext.dcat.utils import catalog_uri

from ckanext.dcatita import edp_mqa, rules

log = logging.getLogger(__name__)

# campi del dataset che dcatapit / edp-mqa valorizzano da soli in creazione
# e che l'harvester non deve far validare (comportamento storico)
_SCHEMA_KEYS_TO_DROP = ("access_rights", "applicable_legislation",
                        "applicableLegislation", "hvd_category", "package_id")


def _cfg():
    return rules.load_config(tk.config.get("ckanext.dcatita.subcatalogs_file"),
                             tk.config.get("ckanext.dcatita.subcatalogs_extra_file"))


# cache owner_org -> (site dell'organizzazione o "", istante di lettura).
# Con scadenza: web e consumer harvest sono processi lunghi, e una modifica del
# `site` dell'organizzazione deve valere senza riavviare i container.
_ORG_SITE = {}
_ORG_SITE_TTL = 600  # secondi


def _org_site(dataset_dict):
    """Campo `site` dell'organizzazione del dataset, o ""."""
    org_id = dataset_dict.get("owner_org") or \
        (dataset_dict.get("organization") or {}).get("id")
    if not org_id:
        return ""
    import time
    cached = _ORG_SITE.get(org_id)
    if cached is None or time.time() - cached[1] > _ORG_SITE_TTL:
        try:
            org = tk.get_action("organization_show")(
                {"ignore_auth": True},
                {"id": org_id, "include_datasets": False, "include_users": False})
            cached = ((org.get("site") or "").strip(), time.time())
            _ORG_SITE[org_id] = cached
        except Exception as e:  # organizzazione non trovata o errore: nessun site
            log.warning("dcatita: organization_show %s fallita: %s", org_id, e)
            return ""
    return cached[0]


def _host(url):
    from urllib.parse import urlparse
    h = urlparse(url if "://" in url else "http://" + url).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def _entry_for(dataset_dict, cfg):
    """Voce di subcatalogs.json per il dataset, ma solo se non contraddice il
    catalogo d'origine dichiarato dall'organizzazione (campo `site`).

    Le regole decidono dal titolare (holder_identifier). Un catalogo con piu'
    titolari per dataset (es. Cruscotto Italia: ISTAT, ACI, Ministero del
    Lavoro...) ne vede salvato uno solo, e la regola di quel titolare
    sposterebbe il dataset nel catalogo di un'altra amministrazione
    (lod.aci.it, dati.lavoro.gov.it). Se l'organizzazione ha un site con un
    dominio diverso da quello della voce, la voce non si applica: stesso
    criterio del 2.10, dove il site dell'organizzazione prevale.
    """
    entry = rules.match_subcatalog(dataset_dict, cfg) or {}
    site = _org_site(dataset_dict) if entry else ""
    if site:
        cat = entry.get("homepage") or entry.get("base_uri") or ""
        if cat and _host(cat) != _host(site):
            return {}
    return entry


# ---------------------------------------------------------------------------
# Harvest
# ---------------------------------------------------------------------------
# "Firma" del progetto: la frase sta nel sorgente solo in base64 e viene
# decodificata a runtime dall'helper; il template base.html la scrive nel
# <head> di ogni pagina (commento HTML + meta), visibile nel sorgente della home.
_SIGNATURE_B64 = "UHJvZ2V0dG8gb3JpZ2luYXJpbyBkaSBQaWVyc29mdCAoRnJhbmNlc2NvIFBpZXJvIFBhb2xpY2VsbGkpIC0gY2thbi1kb2NrZXItaXRhLTIxMiAtIEFHUEwtMy4wLW9yLWxhdGVyIC0gaHR0cHM6Ly9naXRodWIuY29tL3BpZXJzb2Z0L2NrYW4tZG9ja2VyLWl0YS0yMTI="


def dcatita_signature():
    import base64
    try:
        return base64.b64decode(_SIGNATURE_B64).decode("utf-8")
    except Exception:  # pragma: no cover
        return ""


RESTRICTED_ACCESS_RIGHTS = "http://publications.europa.eu/resource/authority/access-right/RESTRICTED"


def dcatita_is_restricted(pkg):
    """True se il dataset ha dct:accessRights RESTRICTED (dati ad accesso limitato
    ai sensi del Data Governance Act). Funziona sia con il dict completo di
    package_show sia con quello ridotto dei risultati di ricerca."""
    if not pkg:
        return False
    value = pkg.get("access_rights") or rules._get_extra(pkg, "access_rights") or ""
    return "RESTRICTED" in str(value).upper()


def dcatita_restricted_search_url():
    """URL della ricerca filtrata sui soli dataset ad accesso limitato."""
    try:
        return tk.h.url_for("dataset.search", access_rights=RESTRICTED_ACCESS_RIGHTS)
    except Exception:
        return "/dataset/?access_rights=" + RESTRICTED_ACCESS_RIGHTS


def dcatita_mqa_badge_enabled():
    """Badge MQA di data.europa.eu nella pagina dataset (ha senso solo se il
    catalogo e' harvestato dal portale europeo)."""
    return tk.asbool(tk.config.get("ckanext.dcatita.mqa_badge", False))


def dcatita_footer_rebuilt_by():
    """Chi ha ricostruito lo stack, mostrato nel footer ("rebuilt by ...").
    Vuoto = AgID."""
    return (tk.config.get("ckanext.dcatita.footer_rebuilt_by") or "").strip() or "AgID"


def dcatita_accessibility_statement_url():
    """URL della dichiarazione di accessibilita' (link nel footer).
    Vuoto = link non mostrato."""
    return (tk.config.get("ckanext.dcatita.accessibility_statement_url") or "").strip()


@tk.blanket.config_declarations
class DCATItaHarvestPlugin(p.SingletonPlugin, DefaultTranslation):
    p.implements(IDCATRDFHarvester, inherit=True)
    p.implements(p.IConfigurer)
    p.implements(p.ITemplateHelpers)
    # Traduzioni italiane delle stringhe di CKAN core rimaste vuote nel
    # catalogo ufficiale (etichette aria, skip link, paginazione, ...).
    # Le traduzioni delle estensioni vengono unite dopo quelle del core,
    # quindi sovrascrivono anche le voci tradotte male ("Linguaggio").
    p.implements(p.ITranslation, inherit=True)

    def i18n_domain(self):
        return "ckanext-dcatita"

    def update_config(self, config_):
        tk.add_template_directory(config_, "templates")

    def get_helpers(self):
        return {"dcatita_signature": dcatita_signature,
                "dcatita_accessibility_statement_url": dcatita_accessibility_statement_url,
                "dcatita_footer_rebuilt_by": dcatita_footer_rebuilt_by,
                "dcatita_mqa_badge_enabled": dcatita_mqa_badge_enabled,
                "dcatita_is_restricted": dcatita_is_restricted,
                "dcatita_restricted_search_url": dcatita_restricted_search_url,
                "dcatita_edp_mqa": edp_mqa.edp_mqa}

    # --- sessione HTTP: i cataloghi PA con catene TLS rotte ------------------
    def update_session(self, session):
        if not tk.asbool(tk.config.get("ckanext.dcatita.harvest_verify_ssl", False)):
            session.verify = False
            try:
                import urllib3
                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            except Exception:  # pragma: no cover
                pass
        return session

    # --- schema ---------------------------------------------------------------
    def update_package_schema_for_create(self, package_schema):
        for k in _SCHEMA_KEYS_TO_DROP:
            package_schema.pop(k, None)
        return package_schema

    def update_package_schema_for_update(self, package_schema):
        for k in _SCHEMA_KEYS_TO_DROP:
            package_schema.pop(k, None)
        return package_schema

    # --- dataset ---------------------------------------------------------------
    def before_create(self, harvest_object, dataset_dict, temp_dict):
        self._normalize(dataset_dict, creating=True, harvest_object=harvest_object)

    def before_update(self, harvest_object, dataset_dict, temp_dict):
        self._normalize(dataset_dict, creating=False, harvest_object=harvest_object)

    @staticmethod
    def _harvest_source_url(harvest_object):
        try:
            return harvest_object.source.url
        except Exception:
            return None

    def _normalize(self, d, creating, harvest_object=None):
        cfg = _cfg()
        entry = _entry_for(d, cfg)

        d.pop("package_id", None)

        # identificatore, descrizione, tag, frequenza
        if not d.get("identifier"):
            d["identifier"] = d.get("id")
        d["identifier"] = rules.sanitize_identifier(d.get("identifier"))
        if not d.get("notes"):
            d["notes"] = "N_A"
        tags = d.get("tags") or []
        if not tags:
            d["tags"] = [{"name": "N_A"}]
        else:
            d["tags"] = self._clean_tags(tags)
        if entry.get("frequency_unknown"):
            d["frequency"] = "UNKNOWN"
        else:
            d["frequency"] = rules.normalize_frequency_value(d.get("frequency"))

        # landing page
        d["url"] = rules.clean_dataset_url(d.get("url"))
        landing = rules._get_extra(d, "landingpage")
        if landing and not d.get("url"):
            d["url"] = landing
        if d.get("url") and not landing:
            rules.set_extra(d, "landingpage", d["url"])

        # email
        for k in ("author_email", "maintainer_email"):
            if d.get(k) is not None:
                d[k] = rules.clean_email(d[k])

        # diritti di accesso / HVD (solo se assenti: non si sovrascrive un
        # eventuale RESTRICTED dichiarato dalla sorgente, serve al DGA)
        if not d.get("access_rights"):
            d["access_rights"] = rules._get_extra(d, "access_rights") or rules.PUBLIC_ACCESS_RIGHTS
        for k in ("hvd_category", "applicable_legislation"):
            if d.get(k) is not None:
                d[k] = rules.scalar_from_json_list(d[k])
            ex = rules._get_extra(d, k)
            if ex is not None:
                rules.set_extra(d, k, rules.scalar_from_json_list(ex))
        if d.get("applicableLegislation") and not d.get("applicable_legislation"):
            d["applicable_legislation"] = rules.scalar_from_json_list(d.pop("applicableLegislation"))
        # l'ELI HVD si imposta solo se il dataset ha una categoria HVD: ai non HVD
        # l'applicableLegislation (Direttiva Open Data / DGA) la aggiunge il profilo
        if creating and not d.get("applicable_legislation") and \
                (d.get("hvd_category") or rules._get_extra(d, "hvd_category")) and \
                tk.asbool(tk.config.get("ckanext.dcatita.default_applicable_legislation", True)):
            d["applicable_legislation"] = rules.HVD_LEGISLATION

        # date
        rules.normalize_temporal(d)

        # risorse
        for r in d.get("resources") or []:
            self._normalize_resource(r, d, cfg)

        # subcatalog (dct:hasPart) — metadati del catalogo d'origine
        self._apply_source_catalog(d, entry, cfg)

        # dct:provenance: da dove arriva il dato prima di questo portale
        # (indicatore "Origine" del modello MQA), vedi set_provenance()
        set_provenance(d, harvest_object)

        rules.dedup_extras(d)

    def _normalize_resource(self, r, d, cfg):
        if r.get("url"):
            r["url"] = rules.clean_resource_url(r["url"])
        r["format"] = rules.normalize_format(r.get("format"), r.get("url"))
        if not r.get("distribution_format"):
            r["distribution_format"] = r["format"]
        if not r.get("rights"):
            r["rights"] = rules.PUBLIC_ACCESS_RIGHTS
        for k in ("license", "license_type"):
            if r.get(k):
                r[k] = rules.normalize_license(r[k], cfg)
        if not r.get("name") or len(r["name"]) < 2:
            r["name"] = "N/A"

    def _apply_source_catalog(self, d, entry, cfg):
        """Completa gli extras source_catalog_* letti da processors._add_source_catalog."""
        homepage = entry.get("homepage") or entry.get("base_uri")
        if homepage:
            rules.set_extra(d, "source_catalog_homepage", homepage)
        if entry.get("language"):
            rules.set_extra(d, "source_catalog_language", entry["language"])
        if entry.get("modified_from_extra"):
            v = rules._get_extra(d, entry["modified_from_extra"])
            if v:
                rules.set_extra(d, "source_catalog_modified", v)
        if entry.get("publisher") and not rules._get_extra(d, "source_catalog_publisher"):
            pub = dict(entry["publisher"])
            pub.setdefault("uri", "")
            pub.setdefault("email", "")
            rules.set_extra(d, "source_catalog_publisher", json.dumps(pub))
        # default storici quando l'harvest ha lasciato la chiave vuota
        for key, default in (("source_catalog_title", "Portale Dati Aperti"),
                             ("source_catalog_description", "Portale Dati Aperti")):
            for ex in d.get("extras") or []:
                if ex.get("key") == key and not ex.get("value"):
                    ex["value"] = default

    @staticmethod
    def _clean_tags(tags):
        from ckan.lib.munge import munge_tag
        out = []
        for t in tags:
            if isinstance(t, dict):
                name = munge_tag(t.get("name") or "")
                if name:
                    t["name"] = name
                    out.append(t)
            else:
                name = munge_tag(t)
                if name and name not in out:
                    out.append(name)
        return out


# ---------------------------------------------------------------------------
# Provenance (plugin autonomo)
# ---------------------------------------------------------------------------
def set_provenance(dataset_dict, harvest_object=None):
    """Valorizza `provenance` se assente; ritorna il testo impostato o None."""
    if dataset_dict.get("provenance") or rules._get_extra(dataset_dict, "provenance"):
        return None
    source_url = None
    try:
        source_url = harvest_object.source.url
    except Exception:
        pass
    provenance = rules.build_provenance(
        dataset_dict,
        site_title=tk.config.get("ckan.site_title") or "",
        source_url=source_url,
        template=tk.config.get("ckanext.dcatita.provenance_template") or None,
    )
    if provenance:
        # Va scritta negli extras: `provenance` non e' nello schema di dcatapit,
        # quindi la chiave di primo livello verrebbe scartata da package_create.
        # ckanext-dcat la rilegge comunque (_get_dict_value guarda anche gli extras).
        dataset_dict["provenance"] = provenance
        rules.set_extra(dataset_dict, "provenance", provenance)
    return provenance


class DCATItaProvenancePlugin(p.SingletonPlugin):
    """Compila `dct:provenance` sui dataset harvestati che non ce l'hanno.

    Serve per gli stack dove NON si vuole attivare l'intero `dcatita_harvest`:
    tipicamente CKAN 2.10, dove le normalizzazioni vivono ancora come patch
    dentro ckanext-dcat. Su CKAN 2.12 la regola e' gia' in `dcatita_harvest`:
    attivare entrambi non fa danno (il secondo trova il campo valorizzato).
    """
    p.implements(IDCATRDFHarvester, inherit=True)

    def before_create(self, harvest_object, dataset_dict, temp_dict):
        set_provenance(dataset_dict, harvest_object)

    def before_update(self, harvest_object, dataset_dict, temp_dict):
        set_provenance(dataset_dict, harvest_object)


# ---------------------------------------------------------------------------
# URI
# ---------------------------------------------------------------------------
# cache package_id -> voce di subcatalogs.json, riempita da dataset_uri() (che
# ckanext-dcat chiama sempre prima delle risorse dello stesso dataset) e letta
# da resource_uri(), dove il dict della risorsa non porta holder_identifier.
_ENTRY_BY_DATASET = {}
_ENTRY_CACHE_MAX = 5000


class DCATItaURIPlugin(p.SingletonPlugin):
    """URI di dataset e distribuzioni con la base del catalogo d'origine
    (es. https://dati.regione.marche.it/dataset/<id>) anziche' quella di
    dati.gov.it, per i cataloghi elencati in subcatalogs.json. Passando da
    IDCATURIGenerator la stessa URI viene vista da TUTTI i profili
    (euro_dcat_ap_3, it_dcat_ap, dcat_ita): nessun nodo sdoppiato."""
    if IDCATURIGenerator is not None:
        p.implements(IDCATURIGenerator, inherit=True)

    def dataset_uri(self, dataset_dict, default_uri):
        entry = _entry_for(dataset_dict, _cfg())
        if len(_ENTRY_BY_DATASET) > _ENTRY_CACHE_MAX:
            _ENTRY_BY_DATASET.clear()
        if dataset_dict.get("id"):
            _ENTRY_BY_DATASET[dataset_dict["id"]] = entry
        if not entry or entry.get("distribution_only"):
            return None
        return rewrite_uri(default_uri, entry)

    def resource_uri(self, resource_dict, default_uri):
        entry = _ENTRY_BY_DATASET.get(resource_dict.get("package_id"))
        if not entry or entry.get("dataset_only"):
            return None
        return rewrite_uri(default_uri, entry)


def rewrite_uri(uri, entry):
    base = catalog_uri().rstrip("/")
    new_base = entry.get("base_uri")
    out = str(uri)
    if new_base:
        out = out.replace(base + "/", new_base.rstrip("/") + "/")
        out = out.replace(base, new_base.rstrip("/"))
    for src, dst in entry.get("replace", []):
        out = out.replace(src, dst)
    return out
