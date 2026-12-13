#!/bin/bash
# Manutenzione periodica dello stack (da cron sull'host). Uso:
#   scripts/maintenance.sh harvest-run     ogni 15 min (controllo leggero, non un harvest): avvia solo i job delle
#                                          sorgenti con frequenza scaduta e chiude quelli finiti; se non c'e' nulla termina subito
#   scripts/maintenance.sh harvest-all     crea un job per TUTTE le sorgenti attive (ignora la frequenza) e lo avvia
#   scripts/maintenance.sh daily           ogni notte: log harvest, job in limbo, log xloader, immagini dangling
#   scripts/maintenance.sh weekly          ogni domenica: cronologia attivita' vecchia, build cache Docker, container fermi
#   scripts/maintenance.sh activity-shrink UNA TANTUM: pulizia della cronologia attivita' + VACUUM FULL della
#                                          tabella activity per restituire lo spazio al disco. Durante il
#                                          VACUUM FULL la tabella e' bloccata (harvest e modifiche ai dataset
#                                          attendono): farlo fuori orario e senza harvest in corso.
#   Cronologia attivita' (activity): si tengono gli ultimi ACTIVITY_KEEP_DAYS giorni (default 90) e,
#   per ogni dataset/organizzazione, almeno le ACTIVITY_KEEP piu' recenti (default 5). Ogni harvest
#   registra un'attivita' per dataset aggiornato: senza pulizia la tabella cresce di GB al mese.
#   scripts/maintenance.sh xloader-refresh ricarica nel DataStore le risorse gia' caricate: NECESSARIO
#                                          sui cataloghi harvestati, dove l'URL della risorsa e'
#                                          persistente ma il contenuto del file cambia (l'harvest
#                                          non tocca i metadati -> gli hook xloader non scattano
#                                          -> l'anteprima DataStore resta obsoleta)
#   scripts/maintenance.sh xloader-retype [N]  UNA TANTUM: elimina la tabella DataStore e
#                                          ricarica le risorse gia' caricate, cosi' xloader
#                                          ne indovina i tipi (use_type_guessing agisce solo
#                                          alla creazione: un semplice `submit` NON ritipizza).
#                                          N = quante risorse per esecuzione (default 50).
#                                          Durante la ricarica l'anteprima e la Data API della
#                                          risorsa non rispondono: non farlo in orario di punta.
#   scripts/maintenance.sh xloader-cleanup job xloader appesi (pending/running) e job di risorse cancellate — incluso in `daily`
# Log: /var/log/ckan212-maintenance.log (ruotato da logrotate, vedi scripts/logrotate.conf)
set -u
export TZ=Europe/Rome   # timestamp del log in ora italiana (come quelli di CKAN)
cd "$(dirname "$0")/.." || exit 1
LOG=/var/log/ckan212-maintenance.log
ts() { date '+%F %T'; }
run() { echo "$(ts) [$1] $*" >> "$LOG"; }
ckan() { docker compose exec -T ckan ckan "$@"; }
ACTIVITY_KEEP_DAYS="${ACTIVITY_KEEP_DAYS:-90}"
ACTIVITY_KEEP="${ACTIVITY_KEEP:-5}"
psql_ckan() { docker compose exec -T db psql -U postgres -d ckandb "$@"; }
# Pulizia della cronologia attivita': cancella le attivita' piu' vecchie di
# ACTIVITY_KEEP_DAYS giorni che non sono tra le ACTIVITY_KEEP piu' recenti del loro
# oggetto (dataset, organizzazione...). Non si usa `ckan clean activities`: in CKAN
# 2.12 con --keep la soglia dei giorni viene ignorata (tiene solo le ultime N) e la
# cancellazione avviene in un'unica transazione. Qui: elenco calcolato una volta,
# poi cancellazione a blocchi da 50.000 con commit e avanzamento nel log.
activity_cleanup() {
  case "$ACTIVITY_KEEP_DAYS$ACTIVITY_KEEP" in *[!0-9]*|'') echo "ACTIVITY_KEEP_DAYS/ACTIVITY_KEEP non numerici" >&2; return 1;; esac
  psql_ckan -v ON_ERROR_STOP=1 <<SQL
DO \$\$
DECLARE n bigint; tot bigint := 0; totale bigint;
BEGIN
  CREATE TEMP TABLE _act_del AS
    SELECT id FROM (
      SELECT id, timestamp,
             row_number() OVER (PARTITION BY object_id ORDER BY timestamp DESC) AS rn
        FROM activity) w
     WHERE rn > ${ACTIVITY_KEEP} AND timestamp < now() - make_interval(days => ${ACTIVITY_KEEP_DAYS});
  CREATE INDEX ON _act_del (id);
  SELECT count(*) INTO totale FROM _act_del;
  RAISE NOTICE 'attivita'' da cancellare: %', totale;
  COMMIT;
  LOOP
    EXIT WHEN NOT EXISTS (SELECT 1 FROM _act_del);
    WITH b AS (DELETE FROM _act_del WHERE id IN (SELECT id FROM _act_del LIMIT 50000) RETURNING id),
         d AS (DELETE FROM activity_detail WHERE activity_id IN (SELECT id FROM b))
    DELETE FROM activity a USING b WHERE a.id = b.id;
    GET DIAGNOSTICS n = ROW_COUNT;
    tot := tot + n;
    COMMIT;
    RAISE NOTICE 'cancellate % / %', tot, totale;
  END LOOP;
  RAISE NOTICE 'ACTIVITY_DELETED=%', tot;
END \$\$;
SQL
}

case "${1:-}" in
  harvest-run)
    ckan harvester run >> "$LOG" 2>&1
    ;;
  harvest-all)
    run harvest-all "job per tutte le sorgenti attive"
    ckan harvester job-all >> "$LOG" 2>&1
    ckan harvester run >> "$LOG" 2>&1
    ;;
  daily)
    run daily "--- inizio"
    ckan harvester abort-failed-jobs 1 >> "$LOG" 2>&1               # job harvest in limbo da >1 giorno
    ckan harvester clean-harvest-log >> "$LOG" 2>&1                  # log harvest piu' vecchi di ckan.harvest.log_timeframe (default 10 gg)
    # log e job di xloader piu' vecchi di 30 giorni (tabelle jobs_db in ckandb)
    docker compose exec -T db psql -U postgres -d ckandb -qAtc \
      "delete from logs where job_id in (select job_id from jobs where finished_timestamp < now() - interval '30 days');
       delete from metadata where job_id in (select job_id from jobs where finished_timestamp < now() - interval '30 days');
       delete from jobs where finished_timestamp < now() - interval '30 days';" >> "$LOG" 2>&1
    "$0" xloader-cleanup
    docker image prune -f >> "$LOG" 2>&1                              # immagini dangling dei rebuild
    run daily "--- fine"
    ;;
  weekly)
    run weekly "--- inizio"
    run weekly "cronologia attivita': oltre $ACTIVITY_KEEP_DAYS giorni, tenendo le ultime $ACTIVITY_KEEP per oggetto"
    activity_cleanup >> "$LOG" 2>&1
    psql_ckan -qAtc "VACUUM (ANALYZE) activity;" >> "$LOG" 2>&1     # spazio riusabile (il file non si riduce)
    docker builder prune -af --filter "until=168h" >> "$LOG" 2>&1     # build cache piu' vecchia di 7 giorni
    docker container prune -f >> "$LOG" 2>&1                          # container fermi (non i volumi!)
    docker system df >> "$LOG" 2>&1
    run weekly "--- fine"
    ;;
  activity-shrink)
    run activity-shrink "--- inizio (tabella activity: $(psql_ckan -tAc "select pg_size_pretty(pg_total_relation_size('activity'))"))"
    OUT=$(activity_cleanup 2>&1 | tee -a "$LOG")
    echo "$OUT" | tail -1
    if echo "$OUT" | grep -q "ACTIVITY_DELETED=0\b"; then
      # niente da recuperare: un VACUUM FULL riscriverebbe tutta la tabella per nulla
      run activity-shrink "nessuna attivita' oltre $ACTIVITY_KEEP_DAYS giorni: VACUUM FULL saltato (ridurre ACTIVITY_KEEP_DAYS?)"
    else
      psql_ckan -qAtc "VACUUM (FULL, ANALYZE) activity;" 2>&1 | tee -a "$LOG"
    fi
    run activity-shrink "--- fine (tabella activity: $(psql_ckan -tAc "select pg_size_pretty(pg_total_relation_size('activity'))"))"
    tail -2 "$LOG"
    ;;
  xloader-cleanup)
    # Un job xloader interrotto (container riavviato, worker ucciso) resta "pending"
    # o "running" per sempre e blocca i submit successivi sulla stessa risorsa:
    # dopo 6 ore lo si marca "error" (i log restano, la risorsa torna risottomettibile).
    run xloader-cleanup "job appesi e orfani"
    docker compose exec -T db psql -U postgres -d ckandb -qAtc \
      "update jobs set status='error',
              error='{\"message\": \"Job interrotto: marcato da maintenance.sh\"}',
              finished_timestamp = now()
         where status in ('pending','running')
           and requested_timestamp < now() - interval '6 hours';" >> "$LOG" 2>&1
    ;;
  xloader-retype)
    LIMIT="${2:-50}"
    run xloader-retype "ritipizzazione di max $LIMIT risorse"
    docker compose exec -T db psql -U postgres -d ckandb -tAqc \
      "select r.id from resource r
         where r.state='active'
           and r.extras like '%\"datastore_active\": true%'
         order by r.last_modified nulls last
         limit $LIMIT;" | tr -d ' \r' | while read -r rid; do
        [ -z "$rid" ] && continue
        pkg=$(docker compose exec -T db psql -U postgres -d ckandb -tAqc \
              "select package_id from resource where id='$rid'" | tr -d ' \r')
        echo "$(ts) [xloader-retype] $rid (dataset $pkg)" >> "$LOG"
        # datastore_delete via API interna (il token e' quello gia' in ckan.ini per xloader)
        docker compose exec -T ckan sh -c \
          'curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:5000/api/3/action/datastore_delete \
             -H "Authorization: $(grep "^ckanext.xloader.api_token" /srv/app/ckan.ini | cut -d= -f2-)" \
             -H "Content-Type: application/json" \
             -d "{\"resource_id\":\"'"$rid"'\",\"force\":true}"' >> "$LOG" 2>&1
        echo >> "$LOG"
        docker compose exec -T ckan ckan xloader submit "$pkg" -y >> "$LOG" 2>&1
        sleep 2
      done
    run xloader-retype "fine (rilanciare finche' restano risorse text)"
    ;;
  xloader-refresh)
    # `all-existing` = tutte le risorse gia' presenti nel DataStore (`all` si ferma a 1000 dataset).
    # Le risorse nuove o con metadati cambiati le carica xloader da solo via hook; questo comando
    # serve per i contenuti che cambiano a URL invariato.
    run xloader "refresh delle risorse gia' nel DataStore"
    ckan xloader submit all-existing -y >> "$LOG" 2>&1
    ;;
  *)
    echo "uso: $0 {harvest-run|harvest-all|daily|weekly|activity-shrink|xloader-cleanup|xloader-refresh|xloader-retype [N]}" >&2; exit 2
    ;;
esac
