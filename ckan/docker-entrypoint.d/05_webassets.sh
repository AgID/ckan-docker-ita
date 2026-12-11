#!/bin/bash
# Ricompilazione degli asset (webassets) dopo un aggiornamento dell'immagine.
#
# Gli asset compilati e il loro cache stanno sul volume di storage
# (ckan.webassets.path, di norma /var/lib/ckan/webassets), che sopravvive al
# rebuild dell'immagine. Dopo un aggiornamento (es. CKAN 2.12.0 -> 2.12.1) il
# volume puo' restare incoerente con i sorgenti nuovi e CKAN da'
#   BundleError: Cannot find version of <Bundle output=ckanext-.../%(version)s_...>
# sulle pagine che usano quel bundle (es. /harvest).
#
# A ogni avvio si confronta un'impronta dei file degli asset dell'immagine con
# quella salvata sul volume: se e' cambiata si esegue "asset clean" + "asset
# build" una sola volta; agli avvii successivi lo script non fa nulla.
# CKAN_WEBASSETS_REBUILD=false lo disattiva, =force forza la ricompilazione.

# Nota: gli script di docker-entrypoint.d vengono eseguiti con "." dallo
# script di avvio dell'immagine base: niente "exit", solo if/else.

_WA_MARKER="${CKAN_STORAGE_PATH:-/var/lib/ckan}/.ckan-docker-ita.webassets.sha256"

if [[ "${CKAN_WEBASSETS_REBUILD:-true}" == "false" ]]; then
  echo "[webassets] CKAN_WEBASSETS_REBUILD=false: ricompilazione disattivata"
else
  _WA_CURRENT=$( { echo "${CKAN__PLUGINS}"; \
    find "${SRC_DIR:-/srv/app/src}" -path '*/assets/*' -type f -printf '%P %s %T@\n' 2>/dev/null | sort; } \
    | sha256sum | cut -d' ' -f1 )
  _WA_SAVED=$(cat "$_WA_MARKER" 2>/dev/null)
  if [[ "${CKAN_WEBASSETS_REBUILD}" != "force" && "$_WA_CURRENT" == "$_WA_SAVED" ]]; then
    echo "[webassets] asset invariati: nessuna ricompilazione"
  else
    echo "[webassets] immagine o plugin cambiati: ricompilo gli asset"
    ckan -c "$CKAN_INI" asset clean >/dev/null 2>&1 || true
    if ckan -c "$CKAN_INI" asset build; then
      echo "$_WA_CURRENT" > "$_WA_MARKER" 2>/dev/null || echo "[webassets] impossibile scrivere $_WA_MARKER"
    else
      echo "[webassets] ATTENZIONE: asset build non riuscito, si riprova al prossimo avvio"
    fi
  fi
  unset _WA_CURRENT _WA_SAVED
fi
unset _WA_MARKER
