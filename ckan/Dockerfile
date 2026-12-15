# =====================================================================
#  CKAN Docker per l'Italia — immagine CKAN 2.12
#  Base ufficiale ckan/ckan-base (Python 3.14, utente non-root `ckan`, uid 503).
#
#  Estensioni, nell'ordine di installazione:
#    upstream (pip, tag fissato) : ckanext-xloader, ckanext-harvest, ckanext-dcat
#    patch minime a upstream     : patches/ckanext-xloader-patches, patches/ckanext-harvest-patches,
#                                  patches/ckanext-dcat-patches
#    fork nel repo (cartella ckan/): ckanext-dcatita, ckanext-dcatapit, ckanext-multilang,
#                                  ckanext-oai-pmh-server, ckanext-dcat-ap-edp-mqa
#    patch al core               : patches/ckan-core-patches
#  Per aggiornare un'estensione upstream: cambiare il tag qui e riapplicare le patch.
#  Storia della migrazione da 2.10: CHANGELOG.md
# =====================================================================
FROM ckan/ckan-base:2.12.1-py3.14

USER root

# Strumenti di base: `patch` serve al loop delle patch, nano/curl per il debug.
# `apt-get upgrade`: aggiornamenti di sicurezza Debian non ancora presenti
# nell'immagine base (perl, expat, pcre2, libssh2...).
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends git patch nano curl \
    && rm -rf /var/lib/apt/lists/*

# ---------------------------------------------------------------------
#  ckanext-xloader (DataStore)
# ---------------------------------------------------------------------
# NB: le estensioni vanno installate in modalita' editable sotto ${SRC_DIR}
# (PIP_SRC), altrimenti il namespace `ckanext` di /srv/app/src/ckan oscura
# quello di site-packages e il plugin non viene trovato.
RUN pip3 install --no-cache-dir -e git+https://github.com/ckan/ckanext-xloader.git@2.5.0#egg=ckanext-xloader \
    && pip3 install --no-cache-dir -r ${SRC_DIR}/ckanext-xloader/requirements.txt
# Backport del fix upstream 4572304 (xloader 2.6.0): su CKAN 2.12 notify()
# chiamava resource_show su risorse appena marcate deleted -> NotFound nel
# before_commit, che faceva fallire l'harvest (fetch/import). Rimuovere la
# patch (0001) quando si passa a xloader >= 2.6.0.
# 0002: datastore_delete/datastore_create con il site user; senza utente, su CKAN
# 2.12 con il plugin activity falliscono ("User not found") dopo aver gia'
# cancellato la tabella. Non corretto a monte (xloader 2.8.0): tenerla.
COPY patches/ckanext-xloader-patches ${APP_DIR}/patches/ckanext-xloader-patches
RUN cd ${SRC_DIR}/ckanext-xloader && for f in ${APP_DIR}/patches/ckanext-xloader-patches/*.patch; do \
        echo "Applying $f"; patch -p1 < "$f"; done

# ---------------------------------------------------------------------
#  ckanext-harvest upstream + patch locali (patches/ckanext-harvest-patches:
#  normalizzazione dei cataloghi CKAN federati, id risorsa non-UUID,
#  harvest source con URL duplicato, ordine dei job di job-all)
# ---------------------------------------------------------------------
# (dalla 1.6.3 le dipendenze stanno nel pyproject.toml: niente requirements.txt)
RUN pip3 install --no-cache-dir -e git+https://github.com/ckan/ckanext-harvest.git@v1.6.3#egg=ckanext-harvest
COPY patches/ckanext-harvest-patches ${APP_DIR}/patches/ckanext-harvest-patches
RUN cd ${SRC_DIR}/ckanext-harvest && for f in ${APP_DIR}/patches/ckanext-harvest-patches/*.patch; do \
        echo "Applying $f"; patch -p1 < "$f"; done

# ---------------------------------------------------------------------
#  ckanext-dcat upstream (DCAT-AP 3) + 15 patch minime (patches/ckanext-dcat-patches:
#  subcatalog per organizzazione, fq multipli sul catalog.ttl, file-type nel
#  JSON harvester, export completo temporaneo per EDP, priorita' tra sorgenti) + ckanext-dcatita (regole dati.gov.it via interfacce
#  ufficiali di ckanext-dcat, vedi ckanext-dcatita/README.md)
# ---------------------------------------------------------------------
RUN pip3 install --no-cache-dir -e git+https://github.com/ckan/ckanext-dcat.git@v2.4.4#egg=ckanext-dcat \
    && pip3 install --no-cache-dir -r ${SRC_DIR}/ckanext-dcat/requirements.txt
COPY patches/ckanext-dcat-patches ${APP_DIR}/patches/ckanext-dcat-patches
RUN cd ${SRC_DIR}/ckanext-dcat && for f in ${APP_DIR}/patches/ckanext-dcat-patches/*.patch; do \
        echo "Applying $f"; patch -p1 < "$f"; done
COPY ckanext-dcatita ${SRC_DIR}/ckanext-dcatita
RUN pip3 install --no-cache-dir -e ${SRC_DIR}/ckanext-dcatita

# ---------------------------------------------------------------------
#  ckanext-dcatapit (fork adeguato a CKAN 2.12): form e vocabolari DCAT-AP_IT,
#  profilo RDF it_dcat_ap. Richiede ckanext-multilang e ckanext-dcatita a runtime.
# ---------------------------------------------------------------------
COPY ckanext-dcatapit ${SRC_DIR}/ckanext-dcatapit
RUN pip3 install --no-cache-dir -e ${SRC_DIR}/ckanext-dcatapit \
    && pip3 install --no-cache-dir -r ${SRC_DIR}/ckanext-dcatapit/requirements.txt
# file di mapping usati da dcatapit (temi->gruppi, temi non conformi, regioni, gruppi tematici)
COPY patches/theme_to_group.ini patches/topics.json patches/regions.rdf \
     patches/edp-licences-skos.rdf patches/edp-machine-readable-format.rdf patches/application.csv \
     ${APP_DIR}/patches/
COPY patches/groups ${APP_DIR}/patches/groups
RUN chmod 666 ${APP_DIR}/patches/theme_to_group.ini ${APP_DIR}/patches/topics.json
# ckanext-multilang (fork geosolutions-it, master 2026-05, portato a SQLAlchemy 2)
COPY ckanext-multilang ${SRC_DIR}/ckanext-multilang
RUN pip3 install --no-cache-dir -e ${SRC_DIR}/ckanext-multilang

# ---------------------------------------------------------------------
#  OAI-PMH server (OpenAIRE/DataCite) e profilo MQA data.europa.eu.
#  Entrambe facoltative: si attivano/disattivano via CKAN__PLUGINS e
#  CKANEXT__DCAT__RDF__PROFILES nel .env (vedi .env.example).
# ---------------------------------------------------------------------
COPY ckanext-oai-pmh-server ${SRC_DIR}/ckanext-oai-pmh-server
RUN pip3 install --no-cache-dir -e ${SRC_DIR}/ckanext-oai-pmh-server \
    && pip3 install --no-cache-dir -r ${SRC_DIR}/ckanext-oai-pmh-server/requirements.txt
# pyoai (2013) importa pkg_resources, assente con i setuptools recenti: vedi patches/patch_pyoai.py
COPY patches/patch_pyoai.py ${APP_DIR}/patches/patch_pyoai.py
RUN python3 ${APP_DIR}/patches/patch_pyoai.py
COPY ckanext-dcat-ap-edp-mqa ${SRC_DIR}/ckanext-dcat-ap-edp-mqa
RUN pip3 install --no-cache-dir -e ${SRC_DIR}/ckanext-dcat-ap-edp-mqa \
    && pip3 install --no-cache-dir -r ${SRC_DIR}/ckanext-dcat-ap-edp-mqa/requirements.txt

# ---------------------------------------------------------------------
#  Patch a CKAN core (patches/ckan-core-patches/*.patch, generate contro 2.12.0, si applicano senza modifiche a 2.12.1):
#  01/02 il selettore lingua usava un campo `url` che dentro il form dataset
#        sovrascriveva l'extra landingpage (dcatapit) -> campo `redirect_url`
#  03    _json_serial sollevava TypeError("Unhandled Object") senza dire quale
#        oggetto: 500 opaco su /api/3/action/organization_list?all_fields=true.
#        Causa: il sentinella `missing` di navl finiva in output (str(missing)
#        solleva Invalid). Ora e' mappato a None come in MissingNullEncoder;
#        gli altri tipi ignoti vanno a log con tipo e repr.
#  04    paginazione accessibile (WCAG 1.3.1, 2.4.4, 4.1.2): contenitore <nav>
#        con etichetta, frecce precedente/successiva con testo per i lettori
#        di schermo, aria-current sulla pagina corrente, puntini non piu' link.
# ---------------------------------------------------------------------
COPY patches/ckan-core-patches ${APP_DIR}/patches/ckan-core-patches
RUN cd ${SRC_DIR}/ckan && for f in ${APP_DIR}/patches/ckan-core-patches/*.patch; do \
        echo "Applying $f"; patch -p1 < "$f"; done
COPY patches/ckan_logo_col.png patches/sprite-resource-icons.png ${SRC_DIR}/ckan/ckan/public/base/images/

# Script di inizializzazione (eseguiti da start_ckan.sh a ogni avvio)
# CSS predefinito accessibile (WCAG 2.1 AA): impostato come "Custom CSS" da
# docker-entrypoint.d/04_custom_css.sh se l'admin non ne ha uno proprio
COPY css.example ${APP_DIR}/css.example
COPY docker-entrypoint.d/*.sh /docker-entrypoint.d/
RUN chmod 755 /docker-entrypoint.d/*.sh

# Script manuale per il setup iniziale dei gruppi tematici (vedi README)
COPY setup_groups.sh ${APP_DIR}/setup_groups.sh
RUN chmod +x ${APP_DIR}/setup_groups.sh

# Aggiornamenti di sicurezza delle librerie Python fissate da CKAN 2.12.1 e dalle
# estensioni (versioni minime che correggono CVE note, segnalate da Trivy/Docker Scout).
# certifi aggiornato serve anche all'harvest verso host con catena Sectigo R46 ecc.
# setuptools resta sotto la 81: i namespace ckanext usano ancora pkg_resources.
RUN pip3 install --no-cache-dir -U \
        "certifi>=2026.10.19" \
        "PyJWT>=2.14.0,<3" \
        "urllib3>=2.8.0,<3" \
        "msgpack>=1.2.1,<2" \
        "setuptools>=78.1.1,<81" \
    && (pip3 check || true)

# Entrypoint: genera e conserva nel volume i segreti se nel .env mancano
# (o sono CHANGE_ME). Con segreti reali nel .env non fa nulla. Vedi lo script.
COPY setup/ckan-ita-entrypoint.sh ${APP_DIR}/ckan-ita-entrypoint.sh
COPY setup/ckan-ita-settings.sh ${APP_DIR}/ckan-ita-settings.sh
RUN chmod 755 ${APP_DIR}/ckan-ita-entrypoint.sh ${APP_DIR}/ckan-ita-settings.sh

# Permessi: tutto cio' che e' stato aggiunto deve essere leggibile da `ckan`
RUN chown -R ckan:ckan-sys ${SRC_DIR} ${APP_DIR}/patches ${APP_DIR}/setup_groups.sh

USER ckan

# Impostare ENTRYPOINT azzera il CMD ereditato: va ridichiarato.
ENTRYPOINT ["/srv/app/ckan-ita-entrypoint.sh"]
CMD ["/srv/app/start_ckan.sh"]
