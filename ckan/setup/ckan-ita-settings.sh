#!/bin/bash
# =====================================================================
#  Impostazioni idempotenti di ckan.ini, COMUNI a web e worker.
#
#  Le esegue ckan-ita-entrypoint.sh a ogni avvio di ogni container.
#  Prima stavano in docker-entrypoint.d/02_ckan-init.sh, che gira solo nel
#  servizio web (i worker hanno un proprio `command:` e saltano
#  start_ckan.sh): i worker restavano con il ckan.ini di base, e l'harvest
#  girava senza expose_subcatalogs (nessun extra source_catalog_*), senza
#  normalize_ckan_format e clean_tags, con locale_default=en.
#  Qui un'impostazione vale per tutti: aggiungerne di nuove in questo file.
# =====================================================================
INI="${CKAN_INI:-/srv/app/ckan.ini}"
if [ ! -w "$INI" ]; then
  echo "[settings] ATTENZIONE: $INI non scrivibile, impostazioni non applicate"
  exit 0
fi

ARGS=()
if [[ "${CKAN__PLUGINS:-}" == *"dcat"* ]]; then
  # Profili RDF: euro_dcat_ap_3 e' il profilo base DCAT-AP 3; it_dcat_ap lo estende.
  # SE NON SERVE OpenAIRE/MQA togliere dcat_ap_edp_mqa da CKANEXT__DCAT__RDF__PROFILES nel .env
  ARGS+=("ckanext.dcat.rdf.profiles=${CKANEXT__DCAT__RDF__PROFILES:-euro_dcat_ap_3}"
         "ckanext.dcat.base_uri=${CKAN_SITE_URL}"
         "ckanext.dcat.expose_subcatalogs=True"
         "ckanext.dcat.normalize_ckan_format=true"
         "ckanext.dcat.clean_tags=True"
         "ckanext.dcat.resource.inherit.license=True"
         # licenze proposte nel form risorsa (solo la select: harvest ed export
         # usano il vocabolario completo). Vuoto = tutte.
         "ckanext.dcatapit.form_licenses=${CKANEXT__DCATAPIT__FORM_LICENSES-A21_CCBY40 A31_CCBYSA40 A11_CCO10 A310_ODBL A29_IODL20}"
         "solr_timeout=500")
fi
ARGS+=("ckan.locale_default=${CKAN_LOCALE_DEFAULT:-it}"
       "ckan.locales_offered=it en"
       "ckan.auth.create_user_via_web=false"
       "ckan.auth.public_user_details=false"
       "ckan.uploads_enabled=True"
       "geonames.username=${GEONAMES_USERNAME:-demo}")

# Xloader: senza queste chiavi i worker registravano i job in un SQLite dentro il
# container (/tmp/xloader_jobs.db) e scaricavano i file dall'URL pubblico.
# Le variabili CKANEXT__XLOADER__* del .env, se presenti, hanno la precedenza.
if [[ "${CKAN__PLUGINS:-}" == *"xloader"* ]]; then
  ARGS+=("ckanext.xloader.jobs_db.uri=${CKANEXT__XLOADER__JOBS_DB__URI:-${CKAN_SQLALCHEMY_URL}}"
         "ckanext.xloader.site_url=${CKANEXT__XLOADER__SITE_URL:-http://ckan:5000}")
  # Il token lo crea il servizio web (docker-entrypoint.d/01_setup_xloader.sh) e lo
  # salva nel volume condiviso: qui lo leggono gli altri servizi. Il web non lo
  # rilegge, cosi' un token non piu' valido (DB o segreti JWT cambiati) viene rifatto.
  XLOADER_TOKEN_FILE="${CKAN_STORAGE_PATH:-/var/lib/ckan}/.ckan-docker-ita.xloader-token"
  if [ "${1:-}" != "/srv/app/start_ckan.sh" ] && [ -s "$XLOADER_TOKEN_FILE" ]; then
    ARGS+=("ckanext.xloader.api_token=$(cat "$XLOADER_TOKEN_FILE")")
  fi
fi

ckan config-tool "$INI" "${ARGS[@]}" >/dev/null \
  && echo "[settings] ckan.ini allineato: ${#ARGS[@]} impostazioni" \
  || echo "[settings] ATTENZIONE: config-tool fallito"
# log delle estensioni a INFO: il livello DEBUG di default (multilang, dcatapit)
# scrive centinaia di righe per pagina di catalogo
ckan config-tool "$INI" -s logger_ckanext "level = ${CKAN_LOG_LEVEL_EXTENSIONS:-INFO}" >/dev/null \
  || echo "[settings] ATTENZIONE: livello di log non impostato"
exit 0
