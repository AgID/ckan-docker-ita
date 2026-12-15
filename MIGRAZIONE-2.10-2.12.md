# Migrazione da CKAN 2.10 a CKAN 2.12

Guida per chi ha installato lo stack `ckan-docker-ita` nella versione con **CKAN 2.10**
e vuole passare alla versione con **CKAN 2.12**.

La serie CKAN 2.10 è a **fine supporto**: le vulnerabilità scoperte dopo la 2.10.11
non vengono più corrette. La 2.12 riceve le correzioni di sicurezza (vedi il
[CHANGELOG](CHANGELOG.md)).

La versione 2.10 resta disponibile nella storia del repository, al commit **`a3b44f1`** (ultima versione 2.10, congelata), sia per
consultazione sia per un eventuale rollback.

Le strade sono due:

| | Aggiornamento sul posto | Due stack affiancati |
|---|---|---|
| Quando | una sola macchina, si accetta un fermo di qualche ora | si vuole provare la 2.12 con i dati veri prima dello switch |
| Volumi | gli stessi del 2.10 (il database viene aggiornato) | nuovi; il 2.10 non viene toccato |
| Rollback | ripristino del backup del database | si riaccende lo stack 2.10 |
| Procedura | questa guida | [README, «Migrare da ckan-docker-ita (CKAN 2.10)»](README.md#migrare-da-ckan-docker-ita-ckan-210) |

---

## Cosa cambia tra le due versioni

- **CKAN 2.12** (Python 3.14, SQLAlchemy 2). Al primo avvio `ckan db upgrade` porta
  lo schema del database alla 2.12. Tra l'altro gli extras dei dataset passano in un
  campo JSONB e la tabella `package_extra` viene rimossa.
  **La migrazione non è reversibile**: per tornare al 2.10 serve il backup.
- **Solr**: l'immagine passa da `2.10-solr9` a `2.12-solr9`, con lo schema di CKAN 2.12.
  L'indice va ricostruito.
- **DCAT**: `ckanext-dcat` 2.4.4 (DCAT-AP 3) con patch minime. Le regole italiane per
  l'harvesting dei cataloghi federati stanno nell'estensione `ckan/ckanext-dcatita`.
  La catena dei profili RDF diventa `dcat_ap_edp_mqa it_dcat_ap dcat_ita`.
- **Plugin**: si aggiungono `activity`, `dcatita_harvest` e `dcatita_uri`.
  `recline_view` non esiste più in CKAN 2.12.
- **Worker**: jobs, harvest gather e harvest fetch girano come servizi Compose
  separati (`ckan-worker`, `ckan-gather`, `ckan-fetch`), non più dentro il container `ckan`.
- **Segreti**: `beaker.session.secret` non esiste più. Servono `SECRET_KEY` e
  `WTF_CSRF_SECRET_KEY`.
- **Invariati**: PostgreSQL 16, i nomi dei volumi (`ckan_storage`, `pg_data`,
  `solr_data`) e le URI dei dataset e dei subcatalog esposte nel `catalog.ttl`.

### Variabili del `.env` da rivedere

| 2.10 | 2.12 |
|---|---|
| `CKAN_VERSION=2.10.11` | `CKAN_VERSION=2.12.1` |
| `SOLR_IMAGE_VERSION=2.10-solr9` | `SOLR_IMAGE_VERSION=2.12-solr9` |
| `CKAN___BEAKER__SESSION__SECRET` | `CKAN___SECRET_KEY` e `CKAN___WTF_CSRF_SECRET_KEY` (nuovi, obbligatori in produzione) |
| `CKANEXT__DCATAPIT__ACCESSIBILITY_STATEMENT_URL` | `CKANEXT__DCATITA__ACCESSIBILITY_STATEMENT_URL` |
| `CKANEXT__DCATAPIT__FOOTER_REBUILT_BY` | `CKANEXT__DCATITA__FOOTER_REBUILT_BY` |
| `CKANEXT__DCAT__RELATION_URL` | `CKANEXT__DCATITA__RELATION_URL` |
| `CKANEXT__DCAT__RDF__PROFILES=dcat_ap_edp_mqa euro_dcat_ap_2 it_dcat_ap` | `CKANEXT__DCAT__RDF__PROFILES=dcat_ap_edp_mqa it_dcat_ap dcat_ita` |
| `CKAN__PLUGINS=...` | la lista di `.env.example` (aggiunge `activity dcatita_harvest dcatita_uri`, toglie `recline_view`) |
| — | `COMPOSE_PROJECT_NAME`: **lo stesso nome di progetto dello stack 2.10** (vedi il passo 2) |
| — | `CKAN_MIGRATE_FROM_210=true` per autorizzare la migrazione del database (vedi il passo 4) |
| — | facoltative: `CKANEXT__DCATITA__MQA_BADGE`, `CKAN___CKAN__MAX_RESOURCE_SIZE`, `CKAN_WEBASSETS_REBUILD`, `CKAN__HARVEST__SOURCE_PRIORITY`, `CKAN__HARVEST__JOB_ALL_ORDER` |

Il modo più sicuro è partire dal nuovo `.env.example` e riportarci i valori del
vecchio `.env`: dominio, password, email, chiavi, eventuali personalizzazioni.

---

## Aggiornamento sul posto

Tempi indicativi: 15-30 minuti di fermo, più la ricostruzione dell'indice Solr
(circa 1,5 ore ogni 10.000 dataset). Durante la ricostruzione il portale è
online, ma la ricerca mostra solo i dataset già reindicizzati.

### 1. Backup

Dalla cartella dello stack 2.10, con lo stack acceso:

```sh
cd /percorso/ckan-docker-ita
mkdir -p ~/backup-ckan210
cp .env ~/backup-ckan210/env.2.10
docker compose exec -T db pg_dump -U postgres -Fc ckandb    > ~/backup-ckan210/ckandb.dump
docker compose exec -T db pg_dump -U postgres -Fc datastore > ~/backup-ckan210/datastore.dump
docker run --rm -v "$(docker volume ls -q | grep '_ckan_storage$' | head -1)":/data -v ~/backup-ckan210:/backup \
  alpine tar czf /backup/ckan_storage.tgz -C /data .
ls -lh ~/backup-ckan210
```

I nomi dei database (`ckandb`, `datastore`) e dell'utente `postgres` sono quelli di
`.env.example`. Se nel `.env` sono stati cambiati, usare quelli. Controllare che i
dump non siano vuoti.

### 2. Nome del progetto Compose

I volumi hanno come prefisso il nome del progetto Compose. Nello stack 2.10 il nome
non era impostato, quindi coincide con il nome della cartella:

```sh
docker volume ls | grep pg_data
# es. ckan-docker-ita_pg_data  ->  nome del progetto: ckan-docker-ita
```

Lo stesso nome va in `COMPOSE_PROJECT_NAME` nel nuovo `.env`. Il default
(`ckan-docker-ita`) va già bene se il repository era stato clonato nella cartella
predefinita. **Con un nome diverso, Compose crea volumi nuovi e vuoti** e il
portale riparte da zero (i dati restano nei vecchi volumi, ma non vengono usati).

### 3. Fermare lo stack 2.10 e passare al codice 2.12

```sh
docker compose down
git fetch origin
git checkout main && git pull
```

Se nella copia locale ci sono modifiche ai file del repository, `git pull` si
ferma. Salvarle prima (`git stash` oppure una copia dei file) e riapplicarle a mano
dopo il confronto con i file nuovi.

### 4. Nuovo `.env`

```sh
cp .env.example .env
# riportare in .env i valori di ~/backup-ckan210/env.2.10 (tabella sopra),
# compreso COMPOSE_PROJECT_NAME, e generare i nuovi segreti:
python3 -c "import secrets; print(secrets.token_urlsafe())"   # per CKAN___SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe())"   # per CKAN___WTF_CSRF_SECRET_KEY
chmod 600 .env
```

Nel nuovo `.env` impostare anche **`CKAN_MIGRATE_FROM_210=true`**. Senza questa
variabile il container `ckan` trova il database 2.10 e si ferma con un messaggio,
invece di migrarlo: è la protezione contro gli aggiornamenti involontari, per
esempio un `git pull && docker compose up -d` di routine. Dopo la migrazione il
valore non conta più e si può rimettere a `false`.

Token API: se nel `.env` del 2.10 erano impostati `CKAN___API_TOKEN__JWT__ENCODE__SECRET`
e `DECODE__SECRET`, riportarli uguali e i token già emessi restano validi. Altrimenti
i token usati da script esterni vanno rigenerati dal profilo utente. Il token interno
di Xloader viene ricreato in automatico all'avvio.

### 5. Indice Solr nuovo

Lo schema di CKAN 2.12 è diverso: si elimina il solo volume di Solr. Database e
file caricati restano intatti.

```sh
docker volume rm "$(docker volume ls -q | grep '_solr_data$' | head -1)"
```

### 6. Build e avvio

```sh
docker compose build --pull
docker compose up -d
docker compose logs -f ckan     # attendere "Running init file" degli script e l'avvio di uWSGI
```

All'avvio `prerun.py` esegue `ckan db upgrade`, la migrazione dello schema 2.10 → 2.12
(alcuni minuti su cataloghi grandi). Verifiche:

```sh
docker compose ps                                                   # tutti healthy / running
docker compose exec ckan python3 -c "import ckan; print(ckan.__version__)"   # 2.12.x
docker compose exec -T db psql -U postgres -d ckandb -tAc "select version_num from alembic_version"
```

### 7. Pulizia delle viste non più disponibili

Le viste `recline_view` dei dataset non hanno più un plugin che le gestisce:

```sh
docker compose exec ckan ckan -c /srv/app/ckan.ini views clean
```

Il comando chiede conferma ed elimina solo le viste di tipi non attivi.

### 8. Ricostruzione dell'indice

```sh
docker compose exec -d ckan sh -c "ckan -c /srv/app/ckan.ini search-index rebuild -e > /var/lib/ckan/reindex.log 2>&1"
docker compose exec ckan tail -f /var/lib/ckan/reindex.log
```

### 9. Controlli finali

- Home, ricerca, pagina di un dataset, login dell'amministratore.
- `/harvest`: le sorgenti ci sono e un harvest manuale di una sorgente piccola va a buon fine.
- `/catalog.ttl` e `/dataset/<name>.ttl`: stesse URI di dataset e distribuzioni del
  2.10 (confrontare con un `catalog.ttl` salvato prima della migrazione).
- Il validatore SHACL sul proprio catalogo (vedi il README, «Validazione SHACL»).
- DataStore: ripubblicare una risorsa CSV e verificare che l'anteprima funzioni. Le colonne
  `numeric`/`timestamp` senza `type_override` nel Data Dictionary (tabelle create via API o
  Datapusher) diventano `text` al primo ricaricamento di xloader: per conservare il tipo,
  impostarlo prima nel Data Dictionary della risorsa.
- Il cron di manutenzione dell'host: vedi `scripts/crontab.example`.

### Rollback

Se il container `ckan` si è fermato con «STOP: il database e' di CKAN 2.10» senza
che si volesse migrare, il database **non è stato modificato**. Basta tornare al branch
2.10 (`git checkout a3b44f1`, ripristinare il vecchio `.env`,
`docker compose build --pull && docker compose up -d`).

Se qualcosa non va prima di riaprire il portale agli utenti:

```sh
docker compose down
git checkout a3b44f1
cp ~/backup-ckan210/env.2.10 .env
P=$(grep '^COMPOSE_PROJECT_NAME=' ~/backup-ckan210/env.2.10 | cut -d= -f2); P=${P:-$(basename "$PWD")}
docker volume rm ${P}_pg_data ${P}_solr_data
docker compose up -d db && sleep 20
docker compose exec -T db psql -U postgres -c "DROP DATABASE IF EXISTS ckandb" -c "DROP DATABASE IF EXISTS datastore"
docker compose exec -T db psql -U postgres -c "CREATE DATABASE ckandb OWNER ckandbuser" -c "CREATE DATABASE datastore OWNER ckandbuser"
docker compose exec -T db pg_restore -U postgres -d ckandb    --no-owner --role=ckandbuser < ~/backup-ckan210/ckandb.dump
docker compose exec -T db pg_restore -U postgres -d datastore --no-owner --role=ckandbuser < ~/backup-ckan210/datastore.dump
docker compose build --pull && docker compose up -d
docker compose exec -d ckan sh -c "ckan -c \$CKAN_INI search-index rebuild -e"
```

Dopo il rollback la cartella resta sul commit `a3b44f1` (2.10): per riprovare la migrazione,
ripartire dal passo 3.
