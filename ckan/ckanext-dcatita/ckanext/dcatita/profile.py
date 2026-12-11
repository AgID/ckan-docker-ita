"""
Profilo RDF `dcat_ita` — va messo IN CODA alla catena dei profili:

    ckanext.dcat.rdf.profiles = euro_dcat_ap_3 it_dcat_ap dcat_ita

Non produce triple "sue": rifinisce il grafo gia' costruito dai profili
precedenti applicando le regole che nello stack 2.10 erano patch dentro
ckanext-dcat (processors.py / euro_dcat_ap.py / base.py). Lato parse non fa
nulla: le normalizzazioni dei dati harvestati stanno in plugins.DCATItaHarvestPlugin.
"""
import logging

from rdflib import BNode, Literal, URIRef
from rdflib.namespace import RDF, SKOS, XSD

import ckan.plugins.toolkit as tk

from ckanext.dcat.profiles.base import (
    RDFProfile, CleanedURIRef, ADMS, DCAT, DCATAP, DCT, RDFS, SPDX, FOAF,
)
from ckanext.dcat.utils import resource_uri

from ckanext.dcatita import rules
from ckanext.dcatita.plugins import rewrite_uri, _cfg

log = logging.getLogger(__name__)

DCATAPIT = URIRef("http://dati.gov.it/onto/dcatapit#")


def _ns(local):
    return URIRef(str(DCATAPIT) + local)


# 26.10.26 dcat:bbox e dcat:centroid del luogo (raccomandati DCAT-AP 3).
# Tabella geo_bbox.json accanto a questo file (rigenerabile con
# tools/build_geo_bbox.py):
#   istat    codice ISTAT del comune -> [bbox WKT, centroide WKT]
#                (da Cruscotto Italia, estensione OSM del comune)
#   geonames id GeoNames (comune ADM3 o localita') -> codice ISTAT
#   place    codice EU place (ITA_MIL...) -> codice ISTAT
#   aree     id GeoNames di regioni, province e Italia -> [bbox, centroide]
_GEO_BBOX = None
_WKT = URIRef("http://www.opengis.net/ont/geosparql#wktLiteral")
IANA_ZIP = rules.IANA_MEDIA_TYPES + "application/zip"


def _geo_bbox(value):
    import json
    import os
    import re
    global _GEO_BBOX
    if _GEO_BBOX is None:
        try:
            with open(os.path.join(os.path.dirname(__file__), "geo_bbox.json")) as fp:
                _GEO_BBOX = json.load(fp)
        except (IOError, ValueError) as err:
            log.warning("[dcatita] geo_bbox.json non leggibile: %s", err)
            _GEO_BBOX = {}
    if not _GEO_BBOX or not value:
        return None
    v = str(value).strip()
    m = re.search(r"geonames\.org/(\d+)", v) or re.fullmatch(r"(\d+)", v)
    if m:
        gid = m.group(1)
        if gid in _GEO_BBOX["aree"]:
            return _GEO_BBOX["aree"][gid]
        return _GEO_BBOX["istat"].get(_GEO_BBOX["geonames"].get(gid))
    m = re.search(r"/(?:place|country)/(ITA(?:_[A-Z]{3})?)/?$", v)
    if m:
        if m.group(1) == "ITA":
            return _GEO_BBOX["aree"].get("ITA")
        return _GEO_BBOX["istat"].get(_GEO_BBOX["place"].get(m.group(1)))
    return None


class DCATItaProfile(RDFProfile):

    # ------------------------------------------------------------------ parse
    def parse_dataset(self, dataset_dict, dataset_ref):
        # dct:provenance del catalogo d'origine (03.11.26): il parser di base
        # legge solo i letterali e, per un dct:ProvenanceStatement, lascia l'id
        # del nodo. Si conserva il suo rdfs:label; se non c'e', si scarta l'id
        # e set_provenance() compone il testo all'harvest, come prima.
        text, node_ids = rules.source_provenance(
            self.g, dataset_ref, tk.config.get("ckan.locale_default", "it"))
        if text:
            dataset_dict["provenance"] = text
            rules.set_extra(dataset_dict, "provenance", text)
        elif node_ids:
            if dataset_dict.get("provenance") in node_ids:
                dataset_dict.pop("provenance", None)
            dataset_dict["extras"] = [
                ex for ex in dataset_dict.get("extras") or []
                if not (ex.get("key") == "provenance" and ex.get("value") in node_ids)]
        return dataset_dict

    # ------------------------------------------------------------------ graph
    def graph_from_dataset(self, dataset_dict, dataset_ref):
        g = self.g
        cfg = _cfg()
        entry = rules.match_subcatalog(dataset_dict, cfg) or {}
        site_url = tk.config.get("ckan.site_url", "").rstrip("/")

        # --- identificatore --------------------------------------------------
        for obj in list(g.objects(dataset_ref, DCT.identifier)):
            if isinstance(obj, Literal):
                clean = rules.sanitize_identifier(str(obj))
                if clean != str(obj):
                    g.remove((dataset_ref, DCT.identifier, obj))
                    g.add((dataset_ref, DCT.identifier, Literal(clean)))

        # --- landing page ------------------------------------------------------
        for obj in list(g.objects(dataset_ref, DCAT.landingPage)):
            if not rules.clean_dataset_url(str(obj)):
                g.remove((dataset_ref, DCAT.landingPage, obj))

        # 10.10.26 DCAT-AP 3.0: dcat:landingPage ha sh:class foaf:Document e il
        # validatore non dereferenzia, quindi il tipo va dichiarato nel grafo.
        # Finora veniva dichiarato solo per effetto collaterale, quando il
        # fallback di foaf:page piu' sotto capitava di usare la landingPage:
        # sui dataset la cui sorgente fornisce gia' foaf:page (es. Cruscotto
        # Italia, che emette about.html#fonti) la landingPage restava un IRI
        # nudo e violava la shape. Qui il profilo e' l'ultimo della catena,
        # quindi vede anche le landingPage aggiunte da it_dcat_ap.
        for obj in set(g.objects(dataset_ref, DCAT.landingPage)):
            if obj != dataset_ref:
                g.add((obj, RDF.type, FOAF.Document))

        # --- dcatap:availability: authority table EU con http:// ----------------
        # Un valore salvato o harvestato con https:// non corrisponde ad alcun
        # concetto del vocabolario planned-availability.
        for dist in list(g.objects(dataset_ref, DCAT.distribution)):
            for obj in list(g.objects(dist, DCATAP.availability)):
                if str(obj).startswith("https://publications.europa.eu/"):
                    g.remove((dist, DCATAP.availability, obj))
                    g.add((dist, DCATAP.availability,
                           URIRef("http://" + str(obj)[len("https://"):])))
            # 26.10.26 raccomandata DCAT-AP 3 (max 1): se manca, STABLE
            if not any(g.objects(dist, DCATAP.availability)):
                g.add((dist, DCATAP.availability, URIRef(rules.DEFAULT_AVAILABILITY)))

        # --- dct:accessRights come RightsStatement (default PUBLIC) -------------
        if not any(g.objects(dataset_ref, DCT.accessRights)):
            ar = dataset_dict.get("access_rights") or rules._get_extra(dataset_dict, "access_rights") \
                or rules.PUBLIC_ACCESS_RIGHTS
            self._add_statement(dataset_ref, DCT.accessRights, ar, DCT.RightsStatement)
        else:
            for obj in g.objects(dataset_ref, DCT.accessRights):
                if isinstance(obj, URIRef) and (obj, RDF.type, DCT.RightsStatement) not in g:
                    g.add((obj, RDF.type, DCT.RightsStatement))

        # --- dcatap:applicableLegislation se manca (indicatore MQA) -------------
        # HVD -> 2023/138, DGA -> 2022/868, altri -> Direttiva 2019/1024
        is_hvd = any(g.objects(dataset_ref, DCATAP.hvdCategory))
        if not any(g.objects(dataset_ref, DCATAP.applicableLegislation)):
            ar = str(dataset_dict.get("access_rights") or rules._get_extra(dataset_dict, "access_rights") or "")
            for obj in g.objects(dataset_ref, DCT.accessRights):
                ar += " " + str(obj)
            g.add((dataset_ref, DCATAP.applicableLegislation,
                   URIRef(rules.default_legislation(ar, is_hvd=is_hvd))))
        # dataset HVD: l'ELI 2023/138 anche su ogni distribuzione (shape HVD), dove manca
        if is_hvd:
            hvd_eli = URIRef(rules.HVD_LEGISLATION)
            for dist in g.objects(dataset_ref, DCAT.distribution):
                if (dist, DCATAP.applicableLegislation, hvd_eli) not in g:
                    g.add((dist, DCATAP.applicableLegislation, hvd_eli))

        prov = dataset_dict.get("provenance") or rules._get_extra(dataset_dict, "provenance")
        if not prov:
            # anche per i dataset senza provenance nel DB (vedi rules.export_provenance)
            prov = rules.export_provenance(
                dataset_dict,
                site_title=tk.config.get("ckan.site_title") or "",
                template=tk.config.get("ckanext.dcatita.provenance_template") or None,
            )
        if prov and not any(g.objects(dataset_ref, DCT.provenance)):
            self._add_statement(dataset_ref, DCT.provenance, prov, DCT.ProvenanceStatement)

        # --- vocabolari EU: frequenza, temi, lingue --------------------------------
        self._to_vocab(dataset_ref, DCT.accrualPeriodicity, rules.frequency_uri)
        self._to_vocab(dataset_ref, DCAT.theme, rules.theme_uri)
        self._to_vocab(dataset_ref, DCT.language, rules.language_uri,
                       keep_if=lambda v: "authority" in v)

        # --- publisher: dct:type dal codice IPA, identificatore, classe dcatapit ---
        holder = dataset_dict.get("holder_identifier") or rules._get_extra(dataset_dict, "holder_identifier") or ""
        pub_type = rules.publisher_type_from_ipa(holder, cfg)
        for pub in g.objects(dataset_ref, DCT.publisher):
            if pub_type:
                for old in list(g.objects(pub, DCT.type)):
                    g.remove((pub, DCT.type, old))
                g.add((pub, DCT.type, URIRef(pub_type)))
            if holder and not any(g.objects(pub, DCT.identifier)):
                g.add((pub, DCT.identifier, Literal(holder)))

        # --- metriche MQA 2.0.0 "Optional" rimaste a zero --------------------------
        # Su dati.gov.it (CKAN 2.10) i soli result=0 dell'API MQA erano
        # admsIdentifierAvailability e relationAvailability (0,25 ciascuna).
        # Il mapping degli extra alternate_identifier/related_resource esiste
        # in euro_dcat_ap, ma gli extra non sono mai valorizzati.
        # Entrambe le shape DCAT-AP 3.0 impongono sh:nodeKind
        # sh:BlankNodeOrIRI: niente Literal, altrimenti warning nuovo.
        if not any(g.objects(dataset_ref, ADMS.identifier)) and dataset_dict.get("id"):
            # adms:IdentifierShape: esattamente una skos:notation literal.
            idnode = BNode()
            g.add((idnode, RDF.type, ADMS.Identifier))
            g.add((idnode, SKOS.notation, Literal(dataset_dict["id"])))
            g.add((dataset_ref, ADMS.identifier, idnode))

        # 17.10.26 dct:relation: il ripiego punta alla ricerca dei dataset
        # dello stesso titolare, non all'organizzazione. Su un portale
        # federato (dati.gov.it) le organizzazioni sono i cataloghi, non i
        # titolari. Si scartano anche i valori del vecchio ripiego dello stack
        # 2.10 (https://www.dati.gov.it/view-dataset?organization=<org>), che
        # arrivano dall'harvest con organizzazioni del portale di origine.
        for rel in list(g.objects(dataset_ref, DCT.relation)):
            if "view-dataset?organization=" in str(rel):
                g.remove((dataset_ref, DCT.relation, rel))
        if not any(g.objects(dataset_ref, DCT.relation)) and site_url:
            rel_url = rules.holder_relation_url(
                dataset_dict, site_url, tk.config.get("ckanext.dcatita.relation_url"))
            if rel_url:
                g.add((dataset_ref, DCT.relation, URIRef(rel_url)))

        # --- distribuzioni ---------------------------------------------------------
        resources = {}
        for r in dataset_dict.get("resources") or []:
            resources[str(CleanedURIRef(resource_uri(r)))] = r

        for dist in list(g.objects(dataset_ref, DCAT.distribution)):
            r = resources.get(str(dist), {})
            self._fix_distribution(dataset_dict, dataset_ref, dist, r, entry, site_url, cfg)

        # 11.10.26 Ogni oggetto di foaf:page va tipizzato foaf:Document, non
        # solo quello che il fallback qui sotto imposta di sua iniziativa: la
        # shape impone sh:class foaf:Document e il validatore non dereferenzia.
        # Caso non coperto prima: l'extra `documentation` della risorsa, che
        # alcuni cataloghi sorgente pubblicano e che il mapping generico di
        # euro_dcat_ap riemette come foaf:page senza tipo; il fallback lo salta
        # per la guardia `if not any(g.objects(dist, FOAF.page))`.
        # Il ciclo resta limitato a questo dataset e non esteso a tutto il
        # grafo: in catalog.ttl il grafo contiene tutti i dataset della pagina,
        # quindi una scansione globale per ogni dataset sarebbe quadratica.
        for ref in [dataset_ref] + list(g.objects(dataset_ref, DCAT.distribution)):
            for pg in set(g.objects(ref, FOAF.page)):
                if pg != dataset_ref and pg != ref:
                    g.add((pg, RDF.type, FOAF.Document))

        # 26.10.26 dcat:bbox e dcat:centroid dei luoghi (max 1 ciascuno), dalla
        # tabella geo_bbox.json: per identificativo GeoNames o EU place
        for loc in list(g.objects(dataset_ref, DCT.spatial)):
            if any(g.objects(loc, DCAT.bbox)) and any(g.objects(loc, DCAT.centroid)):
                continue
            cands = list(g.objects(loc, _ns("geographicalIdentifier")))
            if isinstance(loc, URIRef):
                cands.append(loc)
            for c in cands:
                bc = _geo_bbox(c)
                if bc:
                    if not any(g.objects(loc, DCAT.bbox)):
                        g.add((loc, DCAT.bbox, Literal(bc[0], datatype=_WKT)))
                    if not any(g.objects(loc, DCAT.centroid)):
                        g.add((loc, DCAT.centroid, Literal(bc[1], datatype=_WKT)))
                    break

        self._prune_orphan_license_nodes()

    def _prune_orphan_license_nodes(self):
        """ckanext-dcat 2.4.x aggiunge `dct:type adms:licencetype/*` al nodo della
        licenza derivata da license_id; quando it_dcat_ap sostituisce dct:license
        con il proprio LicenseDocument quel nodo resta nel grafo senza che nessuna
        tripla lo referenzi. Si rimuovono i nodi-licenza non piu' referenziati."""
        g = self.g
        licence_type_ns = "http://purl.org/adms/licencetype/"
        candidates = {s for s, o in g.subject_objects(DCT.type)
                      if isinstance(s, URIRef) and str(o).startswith(licence_type_ns)}
        candidates |= set(g.subjects(RDF.type, DCT.LicenseDocument))
        unknown = URIRef(licence_type_ns + "UnknownIPR")
        for node in candidates:
            if not any(g.subjects(None, node)):
                g.remove((node, None, None))
                continue
            # stessa URI di licenza tipizzata da piu' profili: se c'e' un tipo
            # specifico (es. Attribution, da dcatapit) UnknownIPR e' ridondante
            types = set(g.objects(node, DCT.type))
            if unknown in types and len(types) > 1:
                g.remove((node, DCT.type, unknown))

    # ------------------------------------------------------------------ helpers
    def _fix_distribution(self, dataset_dict, dataset_ref, dist, r, entry, site_url, cfg):
        g = self.g

        # accessURL = pagina risorsa CKAN (fix "delicato" del 22.12.25), downloadURL = url
        url = r.get("url")
        if r.get("id") and dataset_dict.get("id") and site_url:
            access_url = f"{site_url}/dataset/{dataset_dict['id']}/resource/{r['id']}"
            if entry.get("access_url_from_download"):
                # Fallback a cascata: su dati.gov.it (CKAN 2.10) alcune risorse INPS
                # senza download_url producevano un accessURL vuoto e rompevano la
                # generazione di catalog.ttl.
                access_url = r.get("download_url") or url or access_url
            self._replace_all(dist, DCAT.accessURL, CleanedURIRef(access_url))
        if url and not any(g.objects(dist, DCAT.downloadURL)):
            g.add((dist, DCAT.downloadURL, CleanedURIRef(url)))

        # dct:rights PUBLIC se assente
        if not any(g.objects(dist, DCT.rights)):
            self._add_statement(dist, DCT.rights, r.get("rights") or rules.PUBLIC_ACCESS_RIGHTS,
                                DCT.RightsStatement)

        # adms:status della distribuzione (richiesto dal modello MQA 0-7,5 di
        # data.europa.eu). Si valorizza solo se la risorsa ha un URL reale e la
        # sorgente non dichiara gia' uno status (es. Deprecated/Withdrawn).
        # Nota: accessURL qui e' sempre valorizzato (pagina risorsa CKAN), quindi
        # non e' un criterio utile per capire se la risorsa esiste davvero.
        if url and not any(g.objects(dist, ADMS.status)):
            g.add((dist, ADMS.status, URIRef(rules.DISTRIBUTION_STATUS_COMPLETED)))
        # Dichiarazione SKOS del concetto: il validatore di EDP cerca skos:inScheme
        # nel grafo pubblicato e non risolve il vocabolario, quindi senza queste due
        # triple segnala StatusRestrictionADMS (vedi rules.DISTRIBUTION_STATUS_SCHEME).
        for _st in list(g.objects(dist, ADMS.status)):
            if str(_st).startswith(rules.DISTRIBUTION_STATUS_SCHEME):
                g.add((_st, RDF.type, SKOS.Concept))
                g.add((_st, SKOS.inScheme, URIRef(rules.DISTRIBUTION_STATUS_SCHEME)))
                # La shape dei concetti (DCAT-AP 3.0.1) richiede skos:prefLabel
                # su ogni skos:Concept presente nel grafo: senza, Violation.
                if str(_st) == rules.DISTRIBUTION_STATUS_COMPLETED:
                    g.add((_st, SKOS.prefLabel, Literal("Completed", lang="en")))
                    g.add((_st, SKOS.prefLabel, Literal("Completato", lang="it")))

        # foaf:page sulla distribuzione (documentationAvailability, 0,25):
        # terza metrica MQA a zero. La shape impone sh:class foaf:Document,
        # quindi il nodo va tipizzato NEL GRAFO perche' il validatore non
        # dereferenzia (stesso meccanismo di skos:inScheme per adms:status).
        if not any(g.objects(dist, FOAF.page)):
            doc = r.get("documentation") or r.get("describedBy") or r.get("describedby")
            if not doc:
                # Prima scelta: una landingPage gia' nel grafo. Costruire un
                # URL "pagina del dataset" e' rischioso: sullo stack 2.10
                # l'URI del dataset era proprio quel pattern e la
                # distribuzione finiva per documentarsi col dataset stesso.
                for lp in g.objects(dataset_ref, DCAT.landingPage):
                    doc = lp
                    break
            if not doc and site_url and dataset_dict.get("name"):
                doc = f"{site_url}/dataset/{dataset_dict['name']}"
            if doc:
                doc = CleanedURIRef(doc)
                # mai il dataset stesso o la distribuzione stessa
                if doc != dataset_ref and doc != dist:
                    g.add((dist, FOAF.page, doc))
                    g.add((doc, RDF.type, FOAF.Document))

        # licenza: mapping URI italiane -> URI canoniche (solo le voci lato grafo)
        for obj in list(g.objects(dist, DCT.license)):
            new = rules.normalize_license(str(obj), cfg, side="graph")
            if new != str(obj):
                g.remove((dist, DCT.license, obj))
                g.add((dist, DCT.license, URIRef(new)))

        # media type non registrati IANA usati da browser/Windows per gli zip
        # (application/x-zip-compressed, application/x-zip) -> application/zip,
        # mantenendo la forma dell'URI gia' scelta dai profili precedenti
        for obj in list(g.objects(dist, DCAT.mediaType)):
            s = str(obj)
            low = s.lower()
            for bad in ("application/x-zip-compressed", "application/x-zip"):
                if low.endswith(bad):
                    base = s[: len(s) - len(bad)]
                    new = base + "application/zip" if base.startswith("http") else IANA_ZIP
                    g.remove((dist, DCAT.mediaType, obj))
                    g.add((dist, DCAT.mediaType, URIRef(new)))
                    g.add((URIRef(new), RDF.type, DCT.MediaType))
                    break

        # formato normalizzato + media type IANA
        fmt = rules.normalize_format(r.get("format"), url)
        if fmt:
            for obj in list(g.objects(dist, DCT["format"])):
                if isinstance(obj, Literal):
                    g.remove((dist, DCT["format"], obj))
            if not any(g.objects(dist, DCT["format"])):
                g.add((dist, DCT["format"], Literal(fmt)))
            if not any(g.objects(dist, DCAT.mediaType)):
                mt = rules.mimetype_for_format(fmt, cfg)
                if mt:
                    g.add((dist, DCAT.mediaType, URIRef(mt)))
                    g.add((URIRef(mt), RDF.type, DCT.MediaType))

        # byteSize: MQA vuole un valore; storico = 1024 se sconosciuto.
        # Datatype xsd:nonNegativeInteger: dal 07/11/2026 data.europa.eu valida i
        # dataset con il profilo piveau "dcatap301level1" (shape DCAT-AP 3.0.1), che
        # impone sh:datatype xsd:nonNegativeInteger (con "dcatap300level1" chiedeva
        # xsd:decimal). Questo profilo e' l'ultimo della catena, quindi il datatype
        # qui e' quello pubblicato.
        for obj in list(g.objects(dist, DCAT.byteSize)):
            try:
                _b = int(float(str(obj)))
                g.remove((dist, DCAT.byteSize, obj))
                g.add((dist, DCAT.byteSize, Literal(_b, datatype=XSD.nonNegativeInteger)))
            except (ValueError, TypeError):
                pass
        if not any(g.objects(dist, DCAT.byteSize)):
            g.add((dist, DCAT.byteSize, Literal(1024, datatype=XSD.nonNegativeInteger)))

        # checksum: Emilia-Romagna espone hash non validi -> si toglie; altrimenti algoritmo default sha1
        for cs in list(g.objects(dist, SPDX.checksum)):
            if entry.get("skip_checksum"):
                g.remove((cs, None, None))
                g.remove((dist, SPDX.checksum, cs))
            elif not any(g.objects(cs, SPDX.algorithm)):
                g.add((cs, SPDX.algorithm, URIRef(rules.SPDX_SHA1)))

        # dcat:accessService: licenza e diritti di default
        for svc in g.objects(dist, DCAT.accessService):
            if not any(g.objects(svc, DCT.license)):
                g.add((svc, DCT.license, URIRef(rules.FALLBACK_LICENSE)))
            if not any(g.objects(svc, DCT.accessRights)):
                g.add((svc, DCT.accessRights, URIRef(rules.PUBLIC_ACCESS_RIGHTS)))

        # URI della distribuzione: normalmente gia' riscritta da dcatita_uri
        # (IDCATURIGenerator.resource_uri); la rinomina qui resta come rete di
        # sicurezza per nodi prodotti senza passare da resource_uri().
        if entry.get("base_uri") and not entry.get("dataset_only"):
            new = rewrite_uri(str(dist), entry)
            if new != str(dist):
                self._rename_node(dist, CleanedURIRef(new))

    def _add_statement(self, subject, predicate, value, _class):
        if str(value).startswith("http"):
            obj = URIRef(value)
            self.g.add((subject, predicate, obj))
            self.g.add((obj, RDF.type, _class))
        else:
            node = BNode()
            self.g.add((subject, predicate, node))
            self.g.add((node, RDF.type, _class))
            self.g.add((node, RDFS.label, Literal(value)))

    def _to_vocab(self, subject, predicate, to_uri, keep_if=None):
        for obj in list(self.g.objects(subject, predicate)):
            v = str(obj)
            if isinstance(obj, URIRef) and (keep_if(v) if keep_if else v.startswith("http")):
                continue
            new = to_uri(v)
            if new != v or not isinstance(obj, URIRef):
                self.g.remove((subject, predicate, obj))
                self.g.add((subject, predicate, URIRef(new)))

    def _replace_all(self, subject, predicate, obj):
        for old in list(self.g.objects(subject, predicate)):
            self.g.remove((subject, predicate, old))
        self.g.add((subject, predicate, obj))

    # predicati il cui oggetto e' un URL "vero" e non va riscritto quando si
    # rinomina il nodo della distribuzione
    _KEEP_OBJECT = (DCAT.accessURL, DCAT.downloadURL, DCAT.landingPage, FOAF.homepage)

    def _rename_node(self, old, new):
        g = self.g
        for s, p, o in list(g.triples((old, None, None))):
            g.remove((s, p, o))
            g.add((new, p, o))
        for s, p, o in list(g.triples((None, None, old))):
            if p in self._KEEP_OBJECT:
                continue
            g.remove((s, p, o))
            g.add((s, p, new))

    # ------------------------------------------------------------------ catalog
    def graph_from_catalog(self, catalog_dict, catalog_ref):
        g = self.g
        taxonomy = URIRef("http://publications.europa.eu/resource/authority/data-theme")
        if (catalog_ref, DCAT.themeTaxonomy, taxonomy) not in g:
            g.add((catalog_ref, DCAT.themeTaxonomy, taxonomy))

        # 26.10.26 licenza dei metadati (CC BY 4.0) e copertura (Italia) del
        # catalogo, raccomandate DCAT-AP: solo se mancano
        if not any(g.objects(catalog_ref, DCT.license)):
            lic = URIRef(rules.FALLBACK_LICENSE)
            g.add((catalog_ref, DCT.license, lic))
            g.add((lic, RDF.type, DCT.LicenseDocument))
            if not any(g.objects(lic, DCT.type)):
                g.add((lic, DCT.type, URIRef("http://purl.org/adms/licencetype/Attribution")))
        if not any(g.objects(catalog_ref, DCT.spatial)):
            g.add((catalog_ref, DCT.spatial, URIRef(rules.CATALOG_SPATIAL)))
