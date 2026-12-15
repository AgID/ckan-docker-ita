#!/bin/bash
# =====================================================================
#  ENTRYPOINT dell'immagine CKAN (servizio web e worker).
#
#  Segreti applicativi: se nel .env SECRET_KEY, WTF_CSRF_SECRET_KEY e i
#  segreti JWT sono assenti, vuoti o lasciati a CHANGE_ME, vengono generati
#  una sola volta e salvati nel volume ckan_storage
#  (${CKAN_STORAGE_PATH}/.ckan-docker-ita.secrets), condiviso con i worker.
#  Cosi' restano stabili tra un riavvio e l'altro e i token API non si
#  invalidano a ogni ricreazione del container.
#  Se nel .env ci sono valori reali, questo script non tocca nulla.
#
#  I segreti vengono esportati per il processo avviato e scritti anche in
#  ckan.ini, cosi' funzionano pure i comandi lanciati con `docker compose exec`.
# =====================================================================
set -e

is_placeholder() {
  case "$1" in
    ""|CHANGE_ME|string:CHANGE_ME) return 0 ;;
    *) return 1 ;;
  esac
}

if is_placeholder "${CKAN___SECRET_KEY:-}" \
   || is_placeholder "${CKAN___WTF_CSRF_SECRET_KEY:-}" \
   || is_placeholder "${CKAN___API_TOKEN__JWT__ENCODE__SECRET:-}" \
   || is_placeholder "${CKAN___API_TOKEN__JWT__DECODE__SECRET:-}"; then

  SECRETS_FILE="${CKAN_STORAGE_PATH:-/var/lib/ckan}/.ckan-docker-ita.secrets"

  if [ ! -s "$SECRETS_FILE" ]; then
    echo "[entrypoint] Segreti non impostati nel .env: li genero in $SECRETS_FILE"
    umask 077
    JWT="string:$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
    {
      echo "GEN_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
      echo "GEN_WTF_CSRF_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
      echo "GEN_JWT_SECRET=${JWT}"
    } > "${SECRETS_FILE}.tmp"
    mv "${SECRETS_FILE}.tmp" "$SECRETS_FILE"
  fi

  # shellcheck disable=SC1090
  . "$SECRETS_FILE"

  is_placeholder "${CKAN___SECRET_KEY:-}" && export CKAN___SECRET_KEY="$GEN_SECRET_KEY"
  is_placeholder "${CKAN___WTF_CSRF_SECRET_KEY:-}" && export CKAN___WTF_CSRF_SECRET_KEY="$GEN_WTF_CSRF_SECRET_KEY"
  is_placeholder "${CKAN___API_TOKEN__JWT__ENCODE__SECRET:-}" && export CKAN___API_TOKEN__JWT__ENCODE__SECRET="$GEN_JWT_SECRET"
  is_placeholder "${CKAN___API_TOKEN__JWT__DECODE__SECRET:-}" && export CKAN___API_TOKEN__JWT__DECODE__SECRET="$GEN_JWT_SECRET"

  if [ -w "${CKAN_INI:-/srv/app/ckan.ini}" ]; then
    ckan config-tool "${CKAN_INI:-/srv/app/ckan.ini}" \
      "SECRET_KEY=${CKAN___SECRET_KEY}" \
      "WTF_CSRF_SECRET_KEY=${CKAN___WTF_CSRF_SECRET_KEY}" \
      "api_token.jwt.encode.secret=${CKAN___API_TOKEN__JWT__ENCODE__SECRET}" \
      "api_token.jwt.decode.secret=${CKAN___API_TOKEN__JWT__DECODE__SECRET}" >/dev/null \
      || echo "[entrypoint] ATTENZIONE: impossibile scrivere i segreti in ckan.ini"
  fi
fi

# ---------------------------------------------------------------------
#  Protezione contro la migrazione involontaria di un database CKAN 2.10.
#  Il servizio web, all'avvio, esegue `ckan db upgrade` (prerun.py): su un
#  database 2.10 la migrazione a 2.12 non e' reversibile. Se il database ha
#  ancora la tabella package_extra (rimossa dalla 2.12) il container si ferma,
#  a meno che nel .env ci sia CKAN_MIGRATE_FROM_210=true (dopo il backup,
#  vedi MIGRAZIONE-2.10-2.12.md). Database vuoti o gia' 2.12: nessun effetto.
#  Vale solo per il servizio web: i worker non migrano il database.
# ---------------------------------------------------------------------
if [ "${1:-}" = "/srv/app/start_ckan.sh" ] && [ "${CKAN_MIGRATE_FROM_210:-false}" != "true" ] \
   && [ -n "${CKAN_SQLALCHEMY_URL:-}" ]; then
  set +e
  STATO=$(python3 - <<'PYEOF'
import os, sys, time
from sqlalchemy import create_engine, inspect
url = os.environ["CKAN_SQLALCHEMY_URL"]
for _ in range(30):
    try:
        eng = create_engine(url)
        with eng.connect() as c:
            t = set(inspect(c).get_table_names())
        print("ckan210" if {"package", "package_extra"} <= t else "ok")
        sys.exit(0)
    except Exception:
        time.sleep(2)
print("nodb")
PYEOF
)
  set -e
  if [ "$STATO" = "ckan210" ]; then
    cat >&2 <<'MSG'
=====================================================================
 [entrypoint] STOP: il database e' di CKAN 2.10 (tabella package_extra).
 Questa immagine e' CKAN 2.12: all'avvio aggiornerebbe lo schema del
 database e la modifica NON e' reversibile.

 - Per restare sulla 2.10:   git checkout a3b44f1
                             docker compose build --pull && docker compose up -d
 - Per migrare alla 2.12:    seguire MIGRAZIONE-2.10-2.12.md (backup,
                             .env nuovo), poi nel .env CKAN_MIGRATE_FROM_210=true
=====================================================================
MSG
    exit 1
  elif [ "$STATO" != "ok" ]; then
    echo "[entrypoint] database non raggiungibile per il controllo 2.10: esco, il container verra' riavviato" >&2
    exit 1
  fi
fi

# Impostazioni idempotenti di ckan.ini, comuni a web e worker
/srv/app/ckan-ita-settings.sh "${1:-}" || echo "[entrypoint] ATTENZIONE: ckan-ita-settings.sh fallito"

exec "$@"
