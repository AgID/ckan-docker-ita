# CKAN Docker per l'Italia

> [!NOTE]
> Stack CKAN **2.12** + PostgreSQL **16** + Solr **9** + Redis + NGINX, già
> predisposto per le funzionalità open data italiane. Pensato per essere
> provato in locale e poi spostato su un dominio reale cambiando una sola
> variabile (`CKAN_SITE_URL`). Leggere il [CHANGELOG](CHANGELOG.md) per i
> passaggi più delicati legati all'harvesting dei cataloghi federati.

## Cosa include

- **CKAN 2.12.1** (Python 3.14, SQLAlchemy 2) sull'immagine ufficiale `ckan/ckan-base`.
- **DCAT-AP_IT** — `ckan/ckanext-dcatapit` (fork Geosolutions, adeguato a 2.12): form,
  vocabolari, profilo RDF `it_dcat_ap`.
- **Linked Open Data / DCAT-AP 3** — `ckanext-dcat` **2.4.4** upstream (15 patch minime in
  `ckan/patches/ckanext-dcat-patches/`) con export `catalog.rdf` / `catalog.ttl`,
  `/dataset/{id}.rdf|.ttl|.jsonld`.
- **`ckan/ckanext-dcatita`** — regole dati.gov.it (normalizzazione dei cataloghi federati,
  URI dei subcatalog, rifinitura del grafo) via interfacce ufficiali di ckanext-dcat;
  mappe per ente in `subcatalogs.json`.
- **Harvesting** — `ckanext-harvest` **1.6.3** upstream + 4 patch (`ckan/patches/ckanext-harvest-patches/`).
- **OAI-PMH** — `ckan/ckanext-oai-pmh-server` (DataCite/OpenAIRE).
- **MQA / data.europa.eu** — `ckan/ckanext-dcat-ap-edp-mqa` (facoltativo).
- **Multilingua** (`ckan/ckanext-multilang`) e **Xloader 2.5** per il DataStore.

Catena dei profili RDF: `dcat_ap_edp_mqa it_dcat_ap dcat_ita` (o `euro_dcat_ap_3 it_dcat_ap dcat_ita`
senza MQA). `dcat_ita` va sempre per ultimo.

I worker (jobs/xloader, harvest gather e fetch) girano come servizi Compose separati
(`ckan-worker`, `ckan-gather`, `ckan-fetch`) con la stessa immagine di `ckan`.

## Prerequisiti

- Docker Engine + plugin Compose v2 (comando `docker compose`).
  Guida: <https://docs.docker.com/engine/install/ubuntu/>
- Verifica: `docker run hello-world` e `docker compose version`.

---

## Immagini pronte (Docker Hub)

Per provare o installare lo stack senza fare build esistono le immagini
`piersoft/ckan`, `piersoft/ckan-solr`, `piersoft/ckan-db` e `piersoft/ckan-nginx`:
bastano `docker-compose.hub.yml` e `.env.hub.example` (rinominato `.env`).
Istruzioni in [README-dockerhub.md](README-dockerhub.md). Per pubblicare una nuova
versione: `scripts/build-push.sh <versione>` dopo `docker login`.

---

## Configurazione (`.env`)

Tutta la configurazione passa dal file `.env`. Si parte da `.env.example`:
tutte le variabili hanno default sensati per un test locale, e l'unico blocco
realmente da toccare è quello in cima al file (`>>> DA MODIFICARE <<<`).

Variabili chiave:

| Variabile | A cosa serve |
|---|---|
| `CKAN_SITE_URL` | URL pubblico del portale, **senza slash finale**. Da qui vengono derivati automaticamente `ckanext.dcat.base_uri` e l'URL base OAI-PMH. |
| `CKAN_SYSADMIN_NAME` / `CKAN_SYSADMIN_PASSWORD` | Utente e password del primo amministratore. |
| `NGINX_PORT_HOST` / `NGINX_SSLPORT_HOST` | Porte host per accesso **non-SSL** e **SSL**. |
| `GEONAMES_USERNAME` | Username GeoNames per il geocoding (default `demo`). |
| `CKAN_OAIPMH_BASE_URL` | (opzionale) forza l'URL base OAI; se vuoto usa `${CKAN_SITE_URL}/oai`. |
| `CKAN__PLUGINS` | Plugin attivi. Facoltativi: `dcat_ap_edp_mqa` (profilo MQA), `oai_pmh_server` (OpenAIRE). Cambiarli richiede `docker compose up -d ckan` (ricrea il container), non basta `restart`. |
| `CKANEXT__DCAT__RDF__PROFILES` | Catena dei profili RDF: `dcat_ap_edp_mqa it_dcat_ap dcat_ita` (o `euro_dcat_ap_3 it_dcat_ap dcat_ita` senza MQA). `dcat_ita` sempre per ultimo. |
| `CKANEXT__XLOADER__USE_TYPE_GUESSING` | `true` fa indovinare a xloader i tipi delle colonne (Data Dictionary con `numeric`/`timestamp`/`bool` invece di tutto `text`). Più lento del `COPY` diretto e attivo solo alla creazione della tabella. Da accompagnare a `CKANEXT__XLOADER__STRICT_TYPE_GUESSING=false` (una colonna con celle sporche diventa `text` invece di far fallire il typing) e, se serve su file grandi, a `CKANEXT__XLOADER__MAX_TYPE_GUESSING_LENGTH`. |
| `CKANEXT__DCATITA__MQA_BADGE` | `true` mostra nella pagina di ogni dataset il riquadro "Punteggio qualità dal portale europeo" letto via API da data.europa.eu (default `false`). Ha senso solo se il catalogo è harvestato dal portale europeo; per gli altri il riquadro resta senza punteggio. |
| `CKANEXT__DCATITA__HARVEST_VERIFY_SSL` | `false` (default) non verifica i certificati TLS dei cataloghi harvestati via RDF. |
| `CKANEXT__DCATITA__ACCESSIBILITY_STATEMENT_URL` | URL della dichiarazione di accessibilità (per le PA è obbligatoria, Linee guida AgID: quella pubblicata su form.agid.gov.it). Se valorizzato, il footer mostra il link «Dichiarazione di accessibilità»; vuoto (default) = nessun link. |
| `CKANEXT__DCATITA__FOOTER_REBUILT_BY` | Nome mostrato nel footer dopo «rebuilt by» (es. il fornitore che gestisce l'istanza). Vuoto (default) = `AgID`. |
| `CKAN_CUSTOM_CSS_DEFAULT` / `CKAN_CUSTOM_CSS_FORCE` | Tema predefinito accessibile (WCAG 2.1 AA) in `ckan/css.example`: con `true` (default) all'avvio viene impostato come «Custom CSS» (Admin → Config) se l'admin non ne ha uno proprio, e aggiornato alle nuove versioni finché l'admin non lo modifica (script `docker-entrypoint.d/04_custom_css.sh`). `false` non tocca mai il Custom CSS. `CKAN_CUSTOM_CSS_FORCE=true` lo sovrascrive col predefinito al prossimo avvio. Per tornare al predefinito basta anche svuotare il Custom CSS dall'admin e riavviare. |
| `CKANEXT__OAI_PMH_SERVER__RESUMPTION_TOKEN_BATCH_SIZE` | Record per pagina di `ListRecords` (default `1024`). |
| `CKAN_LOG_LEVEL_EXTENSIONS` | Livello di log delle estensioni (default `INFO`; `DEBUG` è molto verboso). |

> Le variabili `CKAN___*` / `CKANEXT__*` sono lette dal plugin `envvars` e finiscono in
> `ckan.ini` (`CKANEXT__DCATITA__MQA_BADGE` → `ckanext.dcatita.mqa_badge`).

### Demo locale vs dominio reale

Basta impostare `CKAN_SITE_URL` 

- HTTP locale: `CKAN_SITE_URL=http://localhost:8090`
- HTTPS locale: `CKAN_SITE_URL=https://localhost:8453`
- IP privato: `CKAN_SITE_URL=http://192.168.1.50:8080`
- Produzione: `CKAN_SITE_URL=https://dati.miocomune.it`

### SSL o non-SSL

NGINX espone **entrambi** gli accessi contemporaneamente:

- non-SSL → `http://<host>:${NGINX_PORT_HOST}` (default `8090`)
- SSL → `https://<host>:${NGINX_SSLPORT_HOST}` (default `8453`, certificato
  self-signed generato in automatico al primo avvio).

Si usa quello che si preferisce; `CKAN_SITE_URL` deve coerentemente puntare
allo schema/porta scelti. In produzione vedi la sezione *Produzione* (Let's Encrypt).

---

## Primo avvio (passi esatti)

Eseguire i comandi **in ordine**, aspettando il completamento di ciascuno.

1. Clonare e preparare il `.env`:

   ```sh
   git clone https://github.com/AgID/ckan-docker-ita.git
   cd ckan-docker-ita
   cp .env.example .env
   ```

2. Modificare nel `.env` almeno `CKAN_SITE_URL` e `CKAN_SYSADMIN_PASSWORD`
   (vedi tabella sopra).

3. Costruire le immagini:

   ```sh
   docker compose build
   ```

4. Avviare lo stack:

   ```sh
   docker compose up -d
   ```

5. Attendere che CKAN sia **healthy** (il primo avvio carica i vocabolari
   DCAT-AP_IT e può richiedere alcuni minuti):

   ```sh
   docker compose ps
   ```

6. Creare i gruppi tematici, **una sola volta** (i gruppi restano nel database,
   anche dopo un rebuild; se rilanciato, i gruppi già presenti vengono saltati):

   ```sh
   docker compose exec ckan bash /srv/app/setup_groups.sh
   ```

   In alternativa, con `CKAN_SETUP_GROUPS=true` nel `.env` i gruppi vengono creati
   da soli al primo avvio.

Il portale è ora raggiungibile all'indirizzo impostato in `CKAN_SITE_URL`.

> [!NOTE]
> L'init una tantum (tabelle e vocabolari DCAT-AP_IT) è protetto da un marker nel
> volume `ckan_storage` e da un controllo sul DB: un `docker compose build` o
> `up --build` successivo **non** lo riesegue. `ckan.ini` vive nel container e viene
> rigenerato a ogni rebuild dagli script in `ckan/docker-entrypoint.d/`.
> I gruppi tematici sono nel database: dopo un rebuild il passo 6 non va ripetuto.

---

## Comandi utili

- **Build** (ricostruire le immagini):

  ```sh
  docker compose build
  ```

- **Start / Stop**:

  ```sh
  docker compose up -d
  docker compose down          # ferma e rimuove i container (i volumi restano)
  ```

- **Dopo una modifica al `.env`** (plugin, profili, `EXTRA_UWSGI_OPTS`, badge MQA…):
  va ricreato il container, non l'immagine. `restart` non basta (tiene l'ambiente vecchio).

  ```sh
  docker compose up -d ckan && docker compose up -d
  ```
  (il secondo `up` riallinea i worker, che leggono lo stesso `.env`)

- **Dopo una modifica al codice** (estensioni in `ckan/`, patch, script di init, Dockerfile):
  va ricostruita l'immagine.

  ```sh
  docker compose up -d --build ckan && docker compose up -d
  ```
  (NGINX ri-risolve l'upstream da solo, non serve riavviarlo)

- **Reindex Solr** (es. dopo un restore del DB):

  ```sh
  docker compose exec ckan ckan search-index rebuild -e
  ```

- **Setup iniziale dei gruppi** (vedi passo 6):

  ```sh
  docker compose exec ckan bash /srv/app/setup_groups.sh
  ```

- **Log** in tempo reale:

  ```sh
  docker compose logs -f ckan
  ```

- **Reset totale** (cancella anche i dati: DB, indice Solr, storage):

  ```sh
  docker compose down -v
  ```

---

## Manutenzione periodica (cron)

`scripts/maintenance.sh` raccoglie i lavori ricorrenti; `scripts/crontab.example` è il
crontab consigliato per root (adattare il percorso):

| quando | comando | cosa fa |
|---|---|---|
| ogni 15 min | `harvest-run` | `ckan harvester run`: avvia i job delle sorgenti la cui frequenza (`DAILY`, `WEEKLY`…) è scaduta **e chiude quelli finiti** (senza, restano "Running"). Con sorgenti `MANUAL` non crea job. |
| ogni notte | `harvest-all` | `ckan harvester job-all` + `run`: harvest di **tutte** le sorgenti attive, indipendentemente dalla frequenza |
| ogni notte | `daily` | `abort-failed-jobs` (job harvest in limbo), `clean-harvest-log`, `xloader-cleanup`, pulizia log/job xloader >30 gg, `docker image prune` |
| domenica | `weekly` | build cache Docker >7 gg, container fermi, riepilogo `docker system df` |
| una tantum | `xloader-retype [N]` | ritipizza le colonne delle risorse già nel DataStore: `datastore_delete` + `submit` a scaglioni di N (default 50). Serve perché `ckanext.xloader.use_type_guessing` agisce **solo alla creazione** della tabella: un `submit` su una risorsa già caricata lascia tutto `text`. Durante la ricarica anteprima e Data API di quella risorsa non rispondono. |
| dentro `daily` | `xloader-cleanup` | marca "error" i job xloader rimasti `pending`/`running` da oltre 6 ore (container riavviato, worker ucciso): senza, quella risorsa non viene più risottomessa |
| ogni notte (dopo l'harvest) | `xloader-refresh` | `ckan xloader submit all-existing`: ricarica nel DataStore le risorse già caricate. **Serve sui cataloghi harvestati**: se l'URL della risorsa è persistente (un webservice che espone sempre lo stesso `dati.csv`) il contenuto cambia senza che cambino i metadati, quindi l'harvest non tocca il dataset, gli hook di xloader non scattano e l'anteprima del DataStore resta obsoleta. Pesante (riscarica ogni file): settimanale se i dati cambiano di rado. |

I log dei container sono ruotati da Docker (`x-logging` in `docker-compose.yml`: 20 MB × 3
per servizio); il log della manutenzione va in `/var/log/ckan212-maintenance.log`
(`scripts/logrotate.conf` → `/etc/logrotate.d/`).

## Sicurezza e aggiornamenti

- **Versione di CKAN supportata.** Lo stack segue la serie **2.12**, che riceve le
  correzioni di sicurezza del progetto CKAN (la serie 2.10 è a fine supporto). Le
  patch release (2.12.x) si applicano aggiornando `CKAN_VERSION` e la riga `FROM`
  di `ckan/Dockerfile`; vedi il [CHANGELOG](CHANGELOG.md). Per chi usa ancora lo
  stack 2.10: [MIGRAZIONE-2.10-2.12.md](MIGRAZIONE-2.10-2.12.md).
- **Aggiornare periodicamente le immagini.** Gli aggiornamenti di sicurezza del
  sistema operativo e delle librerie entrano solo ricostruendo le immagini con le
  basi aggiornate (consigliato almeno una volta al mese e dopo ogni aggiornamento
  del repository):

  ```sh
  git pull
  docker compose build --pull
  docker compose up -d
  ```

  `docker compose up -d` ricrea solo i container cambiati; dati, database, indice
  Solr e file caricati restano nei volumi.
- **Esporre solo NGINX.** Solr, Redis e PostgreSQL stanno su reti Docker interne e
  non vanno pubblicati sull'host (non aggiungere `ports:` a quei servizi). In
  produzione usare HTTPS con un certificato valido.
- **Segreti.** In produzione sostituire tutti i `CHANGE_ME` del `.env`
  (`CKAN___SECRET_KEY`, `CKAN___WTF_CSRF_SECRET_KEY`, segreti JWT) con valori generati,
  es. `python3 -c "import secrets; print(secrets.token_urlsafe())"`. Il file `.env` contiene password e
  segreti: renderlo leggibile solo dall'amministratore (`chmod 600 .env`).
- **Password dell'amministratore.** Cambiare `CKAN_SYSADMIN_PASSWORD` prima del primo
  avvio; in seguito la password si cambia dal profilo utente.

## Verifica delle funzionalità

- Catalogo RDF: `${CKAN_SITE_URL}/catalog.rdf` e `.../catalog.ttl`
- RDF del singolo dataset: `${CKAN_SITE_URL}/dataset/{id}.rdf`
- OAI-PMH: `${CKAN_SITE_URL}/oai?verb=Identify`,
  `.../oai?verb=ListMetadataFormats`,
  `.../oai?verb=ListRecords&metadataPrefix=oai_dc`
- Harvesting: interfaccia in `${CKAN_SITE_URL}/harvest`

---

## Validazione SHACL con il profilo di data.europa.eu

`tools/validate_edp_shacl.py` valida il `catalog.ttl` con **le stesse shape che
usa data.europa.eu**, cosi' da vedere violazioni e warning prima che compaiano
sul portale europeo. Non usa le shape SEMIC "pure": scarica
`shapes.ttl` + `deprecateduris.ttl` dal progetto
[piveau-metrics-validating-shacl](https://gitlab.com/piveau/metrics/piveau-metrics-validating-shacl),
cioe' il profilo "DCAT-AP 3.0.1 Level 1" con cui EDP valida i metadati
harvestati. Piveau aggiunge regole proprie che nelle shape SEMIC non esistono.

```bash
pip install rdflib pyshacl

# un singolo dataset
python3 tools/validate_edp_shacl.py https://dati.gov.it/opendata --name NOME-DATASET

# le prime 3 pagine del catalogo (100 dataset per pagina)
python3 tools/validate_edp_shacl.py https://dati.gov.it/opendata --pages 3

# tutto il catalogo: legge tutte le pagine fino all'hydra:lastPage
python3 tools/validate_edp_shacl.py https://dati.comune.lecce.it --pages tutte

# solo un ente
python3 tools/validate_edp_shacl.py https://dati.gov.it/opendata --fq organization:NOME-ENTE

# un TTL gia' scaricato
python3 tools/validate_edp_shacl.py --file catalog.ttl

# aggiunge anche le shape raccomandate, piu' severe del profilo EDP
python3 tools/validate_edp_shacl.py https://dati.gov.it/opendata --level 2
```

Altre opzioni: `--dcatap` per la versione delle shape (default `3.0.1`, quella
indicata nei report DQV di EDP dal 07/11/2026: `dcatap301level1`),
`--examples` per quanti esempi mostrare di ogni segnalazione, `--json FILE` per
salvare il riepilogo. Codice di uscita: `0` se non ci sono Violation, `1` se ce
ne sono, `2` in caso di errore — quindi si puo' usare in una pipeline.

Le shape vengono scaricate una volta e messe in cache nella directory
temporanea del sistema. Due avvertenze pratiche: serve rete verso `gitlab.com`,
e **`dati.gov.it` va interrogato senza `www`**, perche' il WAF blocca le
richieste che non arrivano da un browser.

Ogni pagina viene validata separatamente, come fa EDP: unire le pagine in un
unico grafo duplicherebbe i nodi anonimi dei sottocataloghi e produrrebbe falsi
errori di cardinalita' sul publisher.

### Come leggere l'esito

`Violation` sono non conformita' da correggere. `Warning` no: molti vengono
dalle shape di deprecazione di piveau, che segnalano cambi di vocabolario fra
DCAT-AP 2.1 e 3.0 e in alcuni casi penalizzano proprio il vocabolario nuovo.
Prima di inseguire un warning conviene leggere la shape che lo genera nei file
in cache, perche' non sempre indica un errore nei metadati.

### Profili italiani: DCAT-AP_IT, vocabolari, HVD

Con `--profile` lo stesso script valida anche secondo le regole italiane. Le
shape stanno in `tools/shapes/` e non vengono scaricate.

| Profilo | Cosa controlla | Fonte |
|---|---|---|
| `edp` (default) | shape di piveau usate da data.europa.eu | piveau-metrics-validating-shacl |
| `dcatapit` | identificativo, titolare (`dct:rightsHolder`), frequenza, temi, data di modifica; soggetti con `dct:identifier` e `foaf:name` non vuoti; punto di contatto con `vcard:fn` e `vcard:hasEmail`; formato, URL di accesso e licenza della distribuzione; tipi `dcatapit:*` | Linee guida AgID per i cataloghi dati |
| `vocabolari` | temi sui 14 valori EU `data-theme`, frequenza, lingua, formato, diritti di accesso, media type IANA, URI ELI, categorie HVD | authority table EU |
| `hvd` | `dcatap:applicableLegislation` con l'ELI del Reg. UE 2023/138 e `dcatap:hvdCategory` su dataset, distribuzioni e servizi | Guida operativa AgID sui dati di elevato valore v1.0 (azione #hvd14), DCAT-AP HVD 2.2.0 |
| `agid` | identificativo del dataset `codiceIPA:identificativo` (dopo i due punti solo lettere, cifre, `.`, `-` e `_`) con il prefisso uguale al codice IPA del titolare; codice IPA del titolare senza caratteri speciali e presente nell'elenco enti di IndicePA (verifica in linea, `--no-ipa` per saltarla); email dell'editore del catalogo e dei sottocataloghi non PEC; tema o formato `OP_DATPRO` («dati provvisori», segnaposto) e formato `ARC` (quasi sempre un errore), contati nel riepilogo | Indicazioni operative AgID per l'harvesting su dati.gov.it (non regole DCAT): escono come `Info` e non cambiano l'esito |

Nel profilo `dcatapit` le proprieta' obbligatorie producono una `Violation`, le
raccomandate un `Warning`. Il profilo `hvd` si applica solo alle risorse che
dichiarano l'ELI 2023/138 o una categoria HVD, alle loro distribuzioni e ai
servizi che le servono: le shape HVD ufficiali di SEMIC assumono invece un
catalogo interamente HVD. Per i vocabolari i temi sono controllati sull'elenco
chiuso dei 14 valori, gli altri valori sul namespace dell'URI; formati e media
type sugli elenchi chiusi di data.europa.eu, gli stessi usati dall'MQA.

Gli elenchi di formati (vocabolario EU `file-type`) e media type (registro
IANA) stanno in `tools/shapes/vocabolari-elenchi.ttl`, generato da
`tools/aggiorna_vocabolari.py` a partire dalle API
`https://data.europa.eu/api/hub/search/vocabularies/{file-type,iana-media-types}`.
Non si aggiorna da solo: si lancia a mano e poi si ricostruisce la pagina web.

```bash
python3 tools/aggiorna_vocabolari.py      # riscrive tools/shapes/vocabolari-elenchi.ttl
cd tools/validatore-web && npm run build  # per il validatore web
```

I media type si confrontano su `tipo/sottotipo`, senza distinguere `http`/`https`,
`www` e maiuscole (EDP accetta anche gli `https://iana.org/...` di CKAN); i
formati sull'URI esatto.

Il profilo `agid` raccoglie criteri di gestione del catalogo nazionale, non
regole DCAT: identificativi univoci e riconducibili all'ente, e un'email
ordinaria (PEO) per contattare chi gestisce il catalogo. Non essendo regole,
tutte le segnalazioni sono `Info` ("indicazioni", in viola nella pagina) e non
rendono il catalogo non conforme. La PEC si riconosce in modo euristico (`pec`
come parte dell'indirizzo, `cert.`, gestori PEC noti). Non e' incluso in `it`;
lo e' in `tutti`.

Il codice IPA del titolare (`dct:rightsHolder/dct:identifier`) deve comparire,
scritto esattamente allo stesso modo (maiuscole comprese: `UNITO`, non `unito`),
nel dataset "enti" di IndicePA
(`https://indicepa.gov.it/ipa-dati`, API `datastore_search_sql`); il vecchio
dataset "amministrazioni" e' nel formato precedente al 2021 e IndicePA stesso
rimanda a "enti". A IndicePA si inviano solo i codici, gia' filtrati sul
formato. Se il codice non e' di un ente ma di una sua unita' organizzativa, o
e' un codice fiscale, la segnalazione indica il codice IPA da usare. Se
IndicePA non risponde la verifica viene saltata e lo si dice nel risultato.

Prima dell'harvesting va sempre verificato che l'endpoint del catalogo e, a
campione, le risorse rispondano `200` a una richiesta `HEAD` (`curl -I <url>`),
senza WAF o filtri su IP e User-Agent: i dati aperti devono essere accessibili
e interoperabili. Il validatore non lo controlla: il risultato dipende da chi fa
la richiesta, e quello che conta e' l'harvester.

```bash
# EDP + tutti i profili italiani + regole operative AgID
python3 tools/validate_edp_shacl.py --file catalog.ttl --profile tutti

# solo i profili italiani (it = dcatapit,vocabolari,hvd)
python3 tools/validate_edp_shacl.py https://dati.gov.it/opendata --pages 2 --profile it
```

`--file` accetta anche RDF/XML e JSON-LD.

### Report settimanale per PA

`tools/report_settimanale.py` valida ogni settimana i cataloghi di tutte le PA presenti su dati.gov.it, con gli stessi profili del validatore web, e scrive una cartella con un report per PA:

```
validazione/
├── index.html            pagina generale, ordinata per gravita'
├── riepilogo.csv         una riga per PA
└── <slug>/
    ├── index.html        report della PA
    └── <slug>.csv        elenco puntuale delle segnalazioni
```

- Per le PA con una harvest source DCAT-RDF valida il catalogo **sorgente**: la pagina 1, oppure, oltre 2.000 dataset, un campione di 6 pagine distribuite (prima, seconda, meta', ultima e alcune a caso, con un seme che cambia ogni settimana). Per le PA senza sorgente RDF (dataset inseriti dal front end, sorgenti CKAN o JSON) valida il catalogo esposto da dati.gov.it per l'organizzazione.
- Controlla anche che l'endpoint del catalogo e tre risorse a caso rispondano 200 (HEAD, oppure GET con Range se HEAD non e' ammesso).
- I codici IPA dei titolari di tutte le PA vengono verificati su IndicePA con un'unica serie di query.
- L'avviso noto su `adms:status` (StatusRestrictionADMS) non entra nei CSV: viene solo contato.
- Con `--telegram FILE` (JSON con `token` e `chat_id`) invia un riepilogo e il `riepilogo.csv` a un bot Telegram. `run_validazione.sh` lo cerca come `report-validazione.json` nella propria cartella; va tenuto con permessi 600 e fuori dalla web root.

Per un server senza librerie Python installabili, `tools/build_report_pyz.sh` crea `tools/dist/report_settimanale.pyz`, un unico file con lo script, le regole e le librerie (rdflib, pyshacl e dipendenze, tutte in puro Python): basta Python 3.9 o successivo.

```bash
tools/build_report_pyz.sh
python3 report_settimanale.pyz --out validazione --limit 10      # prova sulle prime 10 PA
python3 report_settimanale.pyz --out validazione --org regione-toscana
```

`tools/script_validazione/run_validazione.sh` e' lo script da mettere in cron: scrive in una cartella temporanea e la sostituisce solo a esecuzione riuscita, cosi' durante il lavoro resta visibile il report precedente. La cartella di uscita (`OUT`, obbligatoria) e l'indirizzo pubblico del report (`URL`, facoltativo) si scrivono in `run_validazione.conf` accanto allo script, che resta fuori dalla repo (`.gitignore`) come il file Telegram.

### Validatore nel browser

`tools/validatore-web/` contiene la stessa validazione come pagina web: si
carica un file (Turtle, RDF/XML, N-Triples, JSON-LD), si scelgono i profili e
si ottiene l'elenco delle segnalazioni raggruppate per regola, con esempi ed
esportazione in JSON o CSV. Tutto avviene nel browser, il file non viene inviato
a nessun server. Nella scheda CKAN l'opzione «Tutte le pagine del catalogo»
scarica e valida una dopo l'altra tutte le pagine del `catalog.ttl` (si puo'
interrompere a meta') e restituisce un unico report. Le shape EDP sono incluse nella pagina (licenza Apache 2.0,
Fraunhofer FOKUS) invece di essere scaricate.

Il manuale d'uso e di interpretazione dei risultati (bozza, in attesa di approvazione), con l'elenco dei messaggi e
il modo di correggerli, e' in [`tools/docs/Manuale_Validatore_DCAT-AP_IT.pdf`](tools/docs/Manuale_Validatore_DCAT-AP_IT.pdf).

La pagina e' pubblicata su GitHub Pages dal workflow
`.github/workflows/validatore-pages.yml`, che riparte a ogni modifica della
pagina o delle shape. Per costruirla in locale:

```bash
cd tools/validatore-web
npm ci
npm run build          # produce dist/index.html, un file unico
node test/run.mjs catalog.ttl   # stessa validazione da riga di comando
```

La scheda "CKAN" scarica direttamente `catalog.ttl` da un portale, ma funziona
solo se il server permette la lettura da altre pagine (CORS). Con i portali che
non lo permettono, `dati.gov.it` compreso, si scarica il file e lo si carica
dalla scheda "File".

Sugli stessi file la pagina e lo script Python danno gli stessi conteggi, per
profilo e per gravita'.

## Produzione (dominio reale + Let's Encrypt)

Il certificato resta gestito da certbot **sull'host** (`/etc/letsencrypt`); NGINX lo
monta in sola lettura tramite l'override `docker-compose.prod.yml`:

```sh
cp nginx/prod/default.conf.example nginx/prod/default.conf
sed -i 's/DOMINIO/dati.miocomune.it/g' nginx/prod/default.conf
# nel .env:
#   CKAN_SITE_URL=https://dati.miocomune.it
#   CKANEXT__DCAT__BASE__URI=https://dati.miocomune.it
#   NGINX_PORT_HOST=80   NGINX_SSLPORT_HOST=443
#   COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
docker compose up -d
```

La porta 80 fa solo redirect a HTTPS (le challenge ACME non servono se certbot usa
un authenticator DNS). Dopo ogni rinnovo del certificato:
`docker compose exec nginx nginx -s reload` (es. come `--deploy-hook` di certbot).

## Migrare da ckan-docker-ita (CKAN 2.10)

Per l'aggiornamento **sul posto** (stessa cartella e stessi volumi, con backup e
rollback) vedere [MIGRAZIONE-2.10-2.12.md](MIGRAZIONE-2.10-2.12.md). Qui sotto la
procedura con i **due stack affiancati**.

Procedura collaudata su un catalogo reale (10.437 dataset, 314k extras, 930 MB), con i
due stack che convivono sulla stessa macchina (`COMPOSE_PROJECT_NAME`, nomi container e
porte diversi). Il vecchio stack **non viene modificato**: solo `pg_dump` in lettura.

1. Avviare il nuovo stack vuoto (init: tabelle e vocabolari) e verificarlo.
2. Dump dal vecchio DB e restore nel nuovo (il restore parallelo vuole un file, non stdin):

   ```sh
   docker exec db pg_dump -U postgres -Fc ckandb > ckandb.dump
   docker exec db pg_dump -U postgres -Fc datastore > datastore.dump
   docker compose stop ckan ckan-worker ckan-gather ckan-fetch
   docker compose exec -T db psql -U postgres -c "DROP DATABASE ckandb" -c "CREATE DATABASE ckandb OWNER ckandbuser" \
       -c "DROP DATABASE datastore" -c "CREATE DATABASE datastore OWNER ckandbuser"
   docker cp ckandb.dump db212:/tmp/ && docker cp datastore.dump db212:/tmp/
   docker compose exec -T db pg_restore -U postgres -d ckandb --no-owner --role=ckandbuser --no-privileges -j 4 /tmp/ckandb.dump
   docker compose exec -T db pg_restore -U postgres -d datastore --no-owner --role=ckandbuser --no-privileges -j 4 /tmp/datastore.dump
   ```

3. `docker compose up -d`: `prerun.py` esegue `ckan db upgrade` (schema 2.10 → 2.12:
   extras in JSONB, `package_extra` rimossa, migrazioni dei plugin), poi
   `ckan datastore set-permissions`. Verifica: `select version_num from alembic_version`
   → `9445ce34fc23`.
4. Reindex Solr (~1,5 ore per 10k dataset, in background):

   ```sh
   docker compose exec -d ckan sh -c "ckan search-index rebuild -e > /var/lib/ckan/reindex.log 2>&1"
   ```

5. Copiare i file caricati dal vecchio volume `ckan_storage` (`storage/ e /resources`) nel nuovo,
   con owner `503:502` (utente `ckan`).
6. Confrontare `dataset.ttl` e `catalog.ttl` fra i due stack (stessi predicati, stesse URI).
7. Switch: `docker compose stop` sul vecchio stack, `.env` di produzione (sezione sopra),
   `docker compose up -d --force-recreate ckan ckan-worker ckan-gather ckan-fetch nginx`.
   Rollback: fermare nginx/ckan nuovi e `docker compose start` sul vecchio.

## Note sulle regole per l'harvesting dei cataloghi federati

Le regole nate dall'analisi degli harvesting dei cataloghi nazionali, regionali e
comunali su [dati.gov.it](https://dati.gov.it) (metadati incompleti o non conformi
dei cataloghi remoti) non sono più patch a `ckanext-dcat` ma vivono in
[`ckan/ckanext-dcatita`](ckan/ckanext-dcatita/README.md): plugin `dcatita_harvest`
(normalizzazione), `dcatita_uri` (URI dei subcatalog) e profilo `dcat_ita`. Le
mappe per ente stanno in `subcatalogs.json`. Per un'installazione **stand-alone**
(senza harvesting di cataloghi terzi) si possono lasciare attivi: non incidono.

## Disattivare l'integrazione OpenAIRE / MQA

1. rimuovere `dcat_ap_edp_mqa` e/o `oai_pmh_server` da `CKAN__PLUGINS` nel `.env`;
2. impostare `CKANEXT__DCAT__RDF__PROFILES=euro_dcat_ap_3 it_dcat_ap dcat_ita`.

## Licenza

Il repository e `ckan/ckanext-dcatita` sono rilasciati sotto **GNU AGPL-3.0-or-later**
(la stessa di CKAN, ckanext-dcat, ckanext-harvest, ckanext-dcatapit e ckanext-multilang,
di cui questo repository contiene fork che ne conservano la licenza).
`ckan/ckanext-oai-pmh-server` e `ckan/ckanext-dcat-ap-edp-mqa` restano LGPL-3.0
(vedi i rispettivi `LICENSE`).

## Crediti

- Estensione DCAT-AP_IT: [Geosolutions — ckanext-dcatapit](https://github.com/geosolutions-it/ckanext-dcatapit)
- Multilingua: [Geosolutions — ckanext-multilang](https://github.com/geosolutions-it/ckanext-multilang)
- DCAT: [ckan/ckanext-dcat](https://github.com/ckan/ckanext-dcat), harvest: [ckan/ckanext-harvest](https://github.com/ckan/ckanext-harvest)
- MQA: [tlmat-unican — ckanext-dcat-ap-edp-mqa](https://github.com/tlmat-unican/ckanext-dcat-ap-edp-mqa)
- OAI-PMH: [tlmat-unican — ckanext-oai-pmh-server](https://github.com/tlmat-unican/ckanext-oai-pmh-server)
- Immagini base CKAN: [ckan/ckan-docker-base](https://github.com/ckan/ckan-docker-base)

- Progetto e personalizzazione a cura di @piersoft (Francesco Piero Paolicelli)
