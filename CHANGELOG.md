# Changelog

## `2026-12-31` — validatore: errore esplicito se il catalogo non contiene dataset
- Un catalogo senza risorse `dcat:Dataset` o `dcat:DataService` (per esempio con i soli tipi `dcatapit:`) risultava «Conforme» perche' le regole non trovavano nulla da controllare. Ora l'esito e' un errore, con l'indicazione di aggiungere i tipi `dcat:` quando ci sono solo quelli `dcatapit:`.
- `tools/validate_edp_shacl.py`: esito `NON VALIDABILE`, codice di uscita 2, `conforms: false` e nuovo campo `error` nel JSON.
- `tools/validatore-web`: messaggio di errore al posto dell'esito, sia per un file sia con «Tutte le pagine». Chi ospita una copia della pagina deve ripubblicarla.
- `tools/report_settimanale.py`: una PA il cui catalogo non contiene dataset ne' servizi compare fra i cataloghi non validabili e non piu' come conforme; con piu' sorgenti le altre si validano comunque. Va rigenerato `report_settimanale.pyz` (`tools/build_report_pyz.sh`).

## `2026-12-29` — harvest: aggiornamento dei dataset privati
- Nuova patch `patches/ckanext-dcat-patches/16_existing_dataset_private.patch` (`harvesters/base.py`): la lettura del dataset gia' harvestato usa `ignore_auth`. Prima avveniva senza utente: se il dataset era stato reso privato, `package_show` sollevava `NotAuthorized` e il fetch consumer si fermava, bloccando anche gli harvest delle altre sorgenti. Il difetto e' presente in ckanext-dcat 2.4.4 upstream, quindi la patch va tenuta anche aggiornando l'estensione.
- `ckanext-dcatapit` (`dcat/harvester.py`): stessa correzione nella rilettura del dataset che collega le traduzioni delle risorse.
- La visibilita' non cambia: i dataset privati restano privati.
- Aggiornamento: `docker compose build ckan`, poi `docker compose up -d`.

## `2026-12-15` — xloader: tabelle DataStore cancellate e configurazione dei worker
- Su CKAN 2.12 con il plugin `activity`, xloader 2.5.0 poteva cancellare la tabella di una risorsa senza ricrearla: `delete_datastore_resource` chiamava `datastore_delete` senza utente e l'aggiornamento della risorsa falliva con `User not found` a tabella gia' eliminata. Succedeva quando al ricaricamento le colonne risultavano diverse: file con colonne aggiunte, tolte o rinominate, oppure colonne `numeric`/`timestamp` senza `type_override` nel Data Dictionary (possibile nelle tabelle create con la 2.10).
- Nuova patch `patches/ckanext-xloader-patches/0002-...`: `datastore_delete` e `datastore_create` usano il site user. Il difetto e' presente anche in xloader 2.8.0, quindi la patch va tenuta anche aggiornando xloader. Corregge anche il primo caricamento con i tipi attivi, che falliva e ripiegava sul `COPY`.
- `ckan-worker`, `ckan-gather` e `ckan-fetch` ricevono ora la configurazione di xloader, prima scritta solo nel `ckan.ini` del servizio web: `jobs_db.uri` e `site_url` sono in `setup/ckan-ita-settings.sh` (comune a tutti i servizi), il token e' salvato nel volume `ckan_storage`. Prima il worker registrava i job in un SQLite interno al container, perso a ogni ricreazione, e gli invii a xloader partiti dall'harvest venivano scartati per mancanza del token.
- Le variabili `CKANEXT__XLOADER__JOBS_DB__URI`, `CKANEXT__XLOADER__SITE_URL` e `CKANEXT__XLOADER__API_TOKEN`, se gia' presenti nel `.env`, hanno la precedenza.
- Aggiornamento: `docker compose build ckan`, poi `docker compose up -d`. Le risorse rimaste senza tabella si recuperano con `docker compose exec ckan ckan -c /srv/app/ckan.ini xloader submit <dataset>`.
- Problemi segnalati da un fornitore che usa lo stack in produzione.

## `2026-12-13` — pulizia della cronologia attivita'
- `scripts/maintenance.sh weekly`: cancella le attivita' (tabella `activity`) piu' vecchie di `ACTIVITY_KEEP_DAYS` giorni (default 90), tenendo per ogni dataset/organizzazione almeno le `ACTIVITY_KEEP` piu' recenti (default 5), poi `VACUUM (ANALYZE) activity`. Ogni harvest registra un'attivita' per dataset aggiornato: su un catalogo di circa 10.000 dataset harvestati la tabella era arrivata a 24 GB su 32 GB di database.
- La pulizia non usa `ckan clean activities`: in CKAN 2.12 con `--keep` la soglia dei giorni viene ignorata (restano solo le ultime N attivita' per oggetto, anche se recenti) e la cancellazione avviene in un'unica transazione. `maintenance.sh` calcola una volta l'elenco delle attivita' piu' vecchie di `ACTIVITY_KEEP_DAYS` giorni e non tra le `ACTIVITY_KEEP` piu' recenti del loro oggetto, poi le cancella a blocchi da 50.000 con commit e avanzamento nel log.
- Nuovo `scripts/maintenance.sh activity-shrink` (una tantum): stessa pulizia seguita da `VACUUM (FULL, ANALYZE) activity`, che restituisce lo spazio al disco. Durante il VACUUM FULL la tabella e' bloccata (harvest e modifiche ai dataset attendono): eseguirlo fuori orario.

## `2026-12-13` — immagine PostgreSQL: versione fissa 16.16
- `postgresql/Dockerfile`: l'immagine di base passa dal tag mobile `postgres:16-alpine` a `postgres:16.16-alpine` (10/12/2026, ultima minore della serie 16, supportata fino a novembre 2028). Con il tag mobile la versione dipendeva da quando era stata scaricata la base; ora gli aggiornamenti minori arrivano come modifica di questa riga.
- Aggiornamento minore, stesso formato dei dati e nessuna migrazione: `docker compose build --pull db` e poi `docker compose up -d --no-deps db` (pochi secondi di fermo del database). Verifica: `docker compose exec db postgres --version` deve rispondere `16.16`.

## `2026-12-13` — repository senza riferimenti a istanze e servizi personali
- Tolti dal repository i file per le immagini pronte su Docker Hub (`docker-compose.hub.yml`, `.env.hub.example`, `README-dockerhub.md`, `scripts/build-push.sh`) e la relativa sezione del README: lo stack si costruisce dai sorgenti con `docker compose build`.
- `ckanext-dcatita`: nuova opzione `ckanext.dcatita.subcatalogs_extra_file` (variabile `CKANEXT__DCATITA__SUBCATALOGS_EXTRA_FILE`): file JSON locale dell'istanza con voci di subcatalog aggiuntive, messe in testa a quelle di `subcatalogs.json`. Serve per mappare i cataloghi propri dell'istanza senza modificare il file distribuito; tolta da `subcatalogs.json` la voce di un catalogo dimostrativo.
- Tolti il file di esempio `ckan/patches/cataloghvd.ttl` (copiato nell'immagine ma non usato) e l'attribuzione fissa nel footer del template di `ckanext-dcatapit` (il footer effettivo e' quello di `ckanext-dcatita`, configurabile con `CKANEXT__DCATITA__FOOTER_REBUILT_BY`).
- Indirizzi degli shape in `tools/validate_edp_shacl.py` e riferimenti nel CHANGELOG puntati al repository `AgID/ckan-docker-ita` o resi generici.

## `2026-12-11` — preparazione al passaggio del repository principale alla 2.12
- Il repository principale `ckan-docker-ita` passa a CKAN 2.12. La versione con CKAN 2.10 resta nella storia del repository al commit `a3b44f1` (`git checkout a3b44f1`); il suo changelog e' in `CHANGELOG-2.10.md`. Per aggiornare un'installazione esistente: `MIGRAZIONE-2.10-2.12.md`.
- Protezione contro la migrazione involontaria: all'avvio del servizio web l'entrypoint controlla il database e, se trova la tabella `package_extra` (database CKAN 2.10/2.11, la 2.12 la rimuove), si ferma con un messaggio invece di lasciare che `ckan db upgrade` migri lo schema in modo non reversibile. Si procede solo con `CKAN_MIGRATE_FROM_210=true` nel `.env`, dopo il backup. Database vuoti o gia' 2.12: nessun effetto. I worker dipendono dal servizio web sano, quindi non partono neppure loro.
- Nuova guida `MIGRAZIONE-2.10-2.12.md`: aggiornamento sul posto da uno stack CKAN 2.10 (backup, nome del progetto Compose per riusare i volumi, `.env` con le variabili rinominate, indice Solr nuovo, pulizia delle viste `recline_view`, reindex, controlli) con procedura di rollback dal backup. Il README rimanda alla guida; resta la procedura con i due stack affiancati.
- `.env.example`: default pensati per un'installazione unica (`COMPOSE_PROJECT_NAME=ckan-docker-ita`, porte 8080/8443, container `nginx`, `db`, `solr`, `redis`, `ckan`, `ckan-worker`), cioè gli stessi nomi dello stack 2.10, così un aggiornamento sul posto riusa i volumi. Per la convivenza con uno stack 2.10 i commenti indicano di cambiarli (es. `ckan212`, 8090/8453).
- Portati dallo stack 2.10 gli strumenti di validazione: validatore web (`tools/validatore-web`, pubblicato su GitHub Pages dal workflow `.github/workflows/validatore-pages.yml`), report settimanale per PA (`tools/report_settimanale.py`, `build_report_pyz.sh`, `script_validazione/`), shape EDP (`tools/shapes/edp/`) e la versione aggiornata di `validate_edp_shacl.py` (`--pages tutte`, codici IPA mancanti). README: sezioni «Sicurezza e aggiornamenti» e «Validazione SHACL».
- Riferimenti al repository sorgente (README, README-dockerhub, `scripts/build-push.sh`, `scripts/crontab.example`) puntati a `AgID/ckan-docker-ita`.

## `2026-12-11` — CKAN 2.12.1 (aggiornamento di sicurezza), priorita' tra sorgenti, media type zip
- Immagine di base da `ckan/ckan-base:2.12.0-py3.14` a `ckan/ckan-base:2.12.1-py3.14` (28/10/2026). La patch release corregge sei advisory GHSA e una CVE, tra cui una SQL injection non autenticata in `datastore_search` (il plugin `datastore` e' attivo in questo stack), un XSS riflesso non autenticato in `webpage_view`, un XSS memorizzato nella vista DataTables, l'esposizione di identificativi di dataset privati (`member_list`, parametri Solr) e un aggiramento dei permessi in `resource_view_update`.
- Le quattro patch del core (`ckan/patches/ckan-core-patches/`) si applicano senza modifiche alla 2.12.1. Schema Solr invariato. Nessuna migrazione del database per i plugin attivi (l'unica nuova migrazione della 2.12.1 riguarda `tracking`, non attivo). `CKAN_VERSION=2.12.1` in `.env.example` e `.env.hub.example`.
- Nuova opzione `ckan.harvest.source_priority` (variabile `CKAN__HARVEST__SOURCE_PRIORITY`), portata dallo stack 2.10 come patch `15_source_priority.patch` a `ckanext-dcat` (`harvesters/rdf.py`): slug delle sorgenti separati da spazio o virgola, dalla priorita' piu' alta. Nell'import di `dcat_rdf`, se esiste un dataset attivo con lo stesso `dct:identifier` posseduto da un'altra sorgente:
  - la sorgente corrente ha priorita' piu' alta → il dataset dell'altra sorgente viene staccato dai suoi harvest object, eliminato (`dataset_purge`, con pulizia dell'indice Solr) e ricreato da zero con i metadati della sorgente prioritaria;
  - la sorgente proprietaria ha priorita' piu' alta → il dataset non viene creato e il job report mostra `identifier ... gia' presente dalla sorgente prioritaria <slug>`;
  - nessuna delle due in lista, o dataset non harvestato → comportamento invariato. Senza l'opzione non cambia nulla.
  - Per le sorgenti in lista, se il `name` e' gia' usato da un altro dataset si usa un name univoco con suffisso numerico.
- `dcat_ita` (ultimo profilo della catena): i media type non registrati IANA `application/x-zip-compressed` e `application/x-zip` (tipici di browser e Windows) vengono pubblicati come `application/zip`, mantenendo la forma dell'URI IANA gia' scelta dai profili precedenti.
- Nuovo script di avvio `docker-entrypoint.d/05_webassets.sh`: dopo il passaggio a 2.12.1 le pagine `/harvest` davano `BundleError: Cannot find version of <Bundle output=ckanext-harvest/%(version)s_harvest_css.css>`, perche' gli asset compilati sul volume di storage restavano quelli dell'immagine precedente. Ora all'avvio del container web si calcola un'impronta dei file `assets/` dei sorgenti e dei plugin attivi: se e' cambiata rispetto a quella salvata sul volume si esegue `ckan asset clean` + `ckan asset build` una sola volta. Variabile `CKAN_WEBASSETS_REBUILD` (`true` predefinito, `false` disattiva, `force` ricompila sempre).
- Aggiornamento: `docker compose build --pull ckan` e poi `docker compose up -d`. Verifica: `docker compose exec ckan python3 -c "import ckan; print(ckan.__version__)"` deve rispondere `2.12.1`.

## `2026-11-20` — immagine nginx: versione fissa 1.30.7
- `nginx/Dockerfile`: l'immagine di base passa da `nginx:stable-alpine` a `nginx:1.30.7-alpine`. Con il tag mobile la versione dipendeva da quando era stata scaricata la base: un'immagine costruita prima del 18/11/2026 restava su una versione affetta dalle vulnerabilita' NGINX2Root (CVE-2026-123007, CVE-2026-123633, CVE-2026-123634, CVE-2026-121810, CVE-2026-113425) finche' non veniva ricostruita con `--pull`.
- La configurazione fornita usa `resolver` e `proxy_pass` con variabile ma non sottorichieste: chi ha aggiunto `auth_request`, `mirror` o SSI alla propria configurazione era esposto a CVE-2026-123634 e deve ricostruire l'immagine; lo stesso vale per chi ha aggiunto `http2` alle direttive `listen` (CVE-2026-123007).
- I prossimi aggiornamenti di nginx arriveranno come modifica di questa riga.
- Aggiornamento: `docker compose build --pull nginx` e poi `docker compose up -d --no-deps nginx`. Verifica: `docker compose exec nginx nginx -v` deve rispondere `nginx/1.30.7`.

## `2026-11-18` — immagine nginx: aggiornamento di sicurezza a nginx 1.30.7
- nginx 1.30.7 (18/11/2026) corregge nove vulnerabilita'. Per questo stack conta CVE-2026-118899: i worker potevano restare in un ciclo infinito leggendo il corpo di una richiesta su SSL (NGINX qui termina l'HTTPS). Le altre riguardano funzioni non attive nella configurazione fornita: `try_files` con `alias`, HTTP/2, HTTP/3, moduli mail e stream, `resolver` con sottorichieste.
- Nessuna modifica ai file: `nginx/Dockerfile` parte da `nginx:stable-alpine`, basta ricostruire l'immagine riscaricando la base: `docker compose build --pull nginx` e poi `docker compose up -d --no-deps nginx` (pochi secondi di fermo del solo proxy). Verifica: `docker compose exec nginx nginx -v`.
- Docker Hub: immagini ripubblicate come `2.12-dcatapit-1.5.0` (con le modifiche del 3, 4 e 14 novembre). Chi usa `docker-compose.hub.yml`: `docker compose pull` e `docker compose up -d`.

## `2026-11-14` — form risorsa: elenco ristretto di licenze
- La select «Licenza» del form risorsa proponeva tutte le ~60 voci del vocabolario licenze. Nuova impostazione `ckanext.dcatapit.form_licenses` (dal `.env`: `CKANEXT__DCATAPIT__FORM_LICENSES`, codici separati da spazi): default `A21_CCBY40 A31_CCBYSA40 A11_CCO10 A310_ODBL A29_IODL20` (CC BY 4.0, CC BY-SA 4.0, CC0 1.0, ODbL, IODL 2.0), in elenco piatto.
- Se la risorsa ha gia' una licenza fuori elenco (harvest, dati precedenti) questa resta in fondo alla select e selezionata: salvando dal form non si perde.
- Solo il form: vocabolario nel DB, mappatura delle licenze in harvest, export DCAT e MQA restano sull'elenco completo. Variabile vuota = comportamento precedente.

## `2026-11-04` — harvest: errore `Resource was not found` da xloader
- Su CKAN 2.12 l'harvest falliva nel commit (`ckan.logic.NotFound: Resource was not found.` da `ckanext/xloader/plugin.py` `notify`): quando un dataset harvestato sostituisce le risorse, quelle vecchie passano a `deleted` e l'observer `IDomainObjectModification` di xloader chiamava `resource_show` su di esse; dalla 2.12 `resource_show` non trova le risorse cancellate e l'eccezione nel `before_commit` annullava l'intero salvataggio.
- Nuova patch `patches/ckanext-xloader-patches/0001-...`: backport del fix upstream (commit 4572304, xloader 2.6.0) — `notify` salta le risorse `deleted` e usa `entity.as_dict()` invece di `resource_show`. Si resta su xloader 2.5.0; patch da togliere passando a >= 2.6.0.
- Richiede rebuild dell'immagine (`ckan` e `ckan-worker`).

## `2026-11-03` — harvest: si conserva la `dct:provenance` del catalogo d'origine
- Il parser di base legge `dct:provenance` solo come letterale: con la forma DCAT-AP (`[ a dct:ProvenanceStatement ; rdfs:label "..." ]`) il testo d'origine si perdeva e `set_provenance()` componeva il proprio («Dataset pubblicato da {titolare} nel catalogo ...»), che con piu' titolari ne citava uno solo, diverso da un harvest all'altro.
- dcatita: `DCATItaProfile.parse_dataset` usa la nuova `rules.source_provenance()` (letterale o `rdfs:label`, preferenza per la lingua di default del portale). Se il nodo non ha label si scarta l'id del nodo e resta il testo composto, come prima.
- Vale dal prossimo harvest delle sorgenti RDF.

## `2026-10-26` — regola ACI con confronto esatto
- `subcatalogs.json`: la voce ACI scattava su qualunque titolare che contenesse "aci" (su dati.gov.it, ad esempio, i "Consiglio di bacino ..." del Veneto). Nuova opzione `match_exact` per voce (confronto esatto, maiuscole e spazi esclusi), attiva per ACI.

## `2026-10-26` — cache dei dati dell'organizzazione con scadenza
- dcat patch 10: i dati dell'organizzazione usati per il sottocatalogo (titolo, descrizione, editore) erano in una cache di classe, valida per tutta la vita del processo: una modifica dell'organizzazione non compariva nel catalogo fino al riavvio. Ora la cache vale per un singolo export.
- dcatita: il `site` dell'organizzazione usato da `_entry_for` (harvest e URI) ora scade dopo 10 minuti invece di restare fisso fino al riavvio di web e consumer.

## `2026-10-25` — form del dataset: piu' titolari e piu' categorie HVD
- **Campo Tag** (CKAN 2.12, select2 v4): la larghezza veniva calcolata all'avvio (`width: 'resolve'`) mentre il campo era in una scheda nascosta, quindi il riquadro e il menu dei suggerimenti restavano stretti. Ora occupano tutta la larghezza del campo (`dcatapit.css`).
- **Titolare** (`dct:rightsHolder`, 1..N): nel form era in sola lettura e il campo `holder` (lista JSON dei titolari) non veniva mostrato. Per i dataset inseriti a mano l'organizzazione resta sempre il primo titolare e compare come riga fissa (in un dataset nuovo segue la scelta nel menu dell'organizzazione); con «Aggiungi titolare» se ne indicano altri, con nome e codice IPA/IVA per riga. Nel campo `holder` si salvano solo i titolari aggiuntivi: l'organizzazione la aggiunge l'export del profilo `it_dcat_ap` (`_add_right_holder`), cosi' se il dataset cambia organizzazione il titolare la segue; un titolare con lo stesso codice dell'organizzazione non viene ripetuto. La pagina del dataset mostra l'organizzazione seguita dai titolari aggiuntivi. Dal form ogni riga deve avere nome e codice; harvest e API non sono toccati da questo controllo.
- Dataset harvestati: titolari in sola lettura (vengono riscritti dall'harvest successivo). La lista `holder` e i campi `holder_name`/`holder_identifier` restano come campi nascosti: prima, salvando dal form un dataset harvestato con piu' titolari, la lista andava persa.
- **Categoria HVD** (`dcatap:hvdCategory`, 1..N): il menu a tendina ammetteva una sola categoria e, sui dataset harvestati con piu' categorie (`uri1, uri2`), non ne mostrava nessuna: un salvataggio dal form le cancellava. Ora sono caselle di spunta (gruppo con `role="group"`); le categorie non in elenco arrivate dall'harvest restano visibili e selezionate. Nuovo validatore `dcatapit_hvd_category`: salva sempre `uri1, uri2`, lo stesso formato dell'harvest, e toglie il campo se non ce ne sono.
- Il filtro «Categorie HVD» della ricerca mostra ancora una combinazione di piu' categorie come voce unica (campo Solr a valore singolo), come gia' per i dataset harvestati.

## `2026-10-25` — export: `dcatap:applicableLegislation` dei dataset HVD senza ELI
- Il profilo `dcat_ita` aggiunge `dcatap:applicableLegislation` ai dataset che non ne hanno una (indicatore MQA): ai dataset con `dcatap:hvdCategory` arrivati senza ELI metteva la Direttiva Open Data 2019/1024. Ora mette il Regolamento di esecuzione (UE) 2023/138; DGA (Reg. 2022/868) e Direttiva 2019/1024 restano per gli altri casi (`rules.default_legislation(access_rights, is_hvd)`).
- Per i dataset HVD l'ELI 2023/138 viene aggiunto anche alle distribuzioni che non lo hanno, come richiede la shape HVD. Solo in serializzazione, dove manca.

## `2026-10-24` — harvest: ordine dei job creati da `job-all`
- `ckan harvester job-all` crea i job seguendo la data di creazione delle sorgenti, dalla più recente: i job partono nella coda gather in quell'ordine e non c'era modo di cambiarlo. Nuova patch `05_job_all_order.patch` con l'opzione `ckan.harvest.job_all_order` (variabile `CKAN__HARVEST__JOB_ALL_ORDER`): `created_desc` (default, comportamento invariato), `created_asc`, `title_asc` (alfabetico per titolo, senza distinzione tra maiuscole e minuscole), `title_desc`.
- Cambia solo l'ordine di creazione dei job di `job-all` (`harvest_job_create_all`): `harvest_source_list` e le API restano identiche, e le date di creazione delle sorgenti non vengono toccate. Con più worker gather/fetch in parallelo è garantito l'ordine di partenza, non quello di completamento.

## `2026-10-23` — Solr 9.10 e pulizia dei moduli non usati
- `solr/Dockerfile`: base `solr:9.10.1` ufficiale al posto di `ckan/ckan-solr:2.12-solr9` (fermo a Solr 9.9), con gli stessi passi dell'immagine CKAN. Corregge le vulnerabilita' di jetty, netty, jackson, zookeeper e solr-core segnalate da Trivy sulla 9.9. Indice compatibile: i volumi `solr_data` esistenti non vanno ricreati.
- Rimossi i moduli opzionali di Solr non usati da CKAN (`/opt/solr/modules`: Tika, OpenNLP, Kafka/cross-dc, Hadoop, repository cloud) e `prometheus-exporter`, con le loro librerie vulnerabili. Aggiunto `apt-get upgrade` (openssl).
- Su Solr restano alcune segnalazioni nelle librerie del nucleo (jetty, netty, jackson, zookeeper, commons-beanutils), corrette solo da un rilascio di Solr successivo alla 9.10.1. Solr sta sulla rete interna `solrnet`, non esposta; zookeeper serve solo in modalita' SolrCloud, non usata.
- Immagine `ckan-db`: le segnalazioni restanti sono nel binario `gosu` dell'immagine ufficiale `postgres:16-alpine` (compilato con una versione di Go non aggiornata). Si usa solo all'avvio per passare all'utente postgres e il database sta su una rete interna; si chiudera' con l'aggiornamento dell'immagine ufficiale.

## `2026-10-23` — immagini Docker: aggiornamenti di sicurezza
- Immagine CKAN: `apt-get upgrade` in fase di build, per gli aggiornamenti di sicurezza Debian non ancora presenti in `ckan/ckan-base:2.12.0` (perl, libexpat1, libpcre2, libssh2: 3 vulnerabilita' critiche e varie alte segnalate da Docker Scout sulla 1.0.0).
- Librerie Python portate alle versioni corrette: `certifi>=2026.10.19`, `PyJWT>=2.14.0`, `urllib3>=2.8.0`, `msgpack>=1.2.1`, `setuptools>=78.1.1` (sotto la 81, che rimuove `pkg_resources` usato dai namespace `ckanext`).
- Restano segnalate da Trivy/Docker Scout solo le copie interne di pip (`pip/_vendor`: certifi, msgpack, urllib3, pkg_resources di setuptools): CKAN non le usa e si aggiornano solo con una nuova versione di pip (gia' l'ultima, 26.2.1).
- `scripts/build-push.sh`: con il push la build e' senza cache e con `--pull`, cosi' ogni versione pubblicata prende gli ultimi aggiornamenti; con `--no-push` resta la cache.

## `2026-10-23` — attribuzione del footer configurabile
- Il testo «rebuilt by …» del footer si imposta con `CKANEXT__DCATITA__FOOTER_REBUILT_BY`; vuoto (default) = `AgID`. Prima era fisso.

## `2026-10-23` — CSS accessibile predefinito
- Il tema accessibile (WCAG 2.1 AA) è ora predefinito: `css.example` si sposta in `ckan/css.example`, viene copiato nell'immagine e all'avvio lo script `docker-entrypoint.d/04_custom_css.sh` lo imposta come «Custom CSS» (chiave `ckan.site_custom_css`) se l'admin non ne ha uno proprio. Alle versioni successive viene aggiornato finché l'admin non lo modifica; un CSS modificato dall'admin non viene mai sovrascritto.
- Variabili `CKAN_CUSTOM_CSS_DEFAULT` (default `true`; `false` disattiva) e `CKAN_CUSTOM_CSS_FORCE` (`true` sovrascrive col predefinito al prossimo avvio).
- Il logo CKAN del footer usa un URL assoluto (`/base/images/ckan_logo_col.png`): con quello relativo, nel CSS inserito nella pagina, l'immagine non si caricava nelle pagine annidate (es. pagina risorsa).

## `2026-10-23` — accessibilita' WCAG 2.1 AA del front end
- **Traduzioni**: `ckanext-dcatita` porta un catalogo italiano con le stringhe del core rimaste vuote (skip link «Salta al contenuto principale», ricerca, «Apri o chiudi il menu di navigazione», etichette `aria-label` di dataset, risorse e filtri) e corregge «Linguaggio» in «Lingua» e «Data e Risorse» in «Dati e risorse».
- **Homepage**: `h1` con il titolo del sito quando c'e' il testo introduttivo; titoli di gruppi e organizzazioni in evidenza h2 e dataset h3 (prima h3 con dentro h2); immagini decorative fuori dal tab; tolta la «sezione in evidenza» d'esempio con immagine segnaposto e link a `#`.
- **Paginazione** (patch 04 al core): `<nav>` con etichetta, frecce con testo per i lettori di schermo, `aria-current` sulla pagina corrente, puntini non piu' link.
- **Filtri di ricerca**: l'etichetta dice nome completo e numero di dataset (prima nome troncato e nome tecnico del campo); filtro attivo annunciato come tale.
- **Risorse**: «Esplora» e' un `<button>` con id univoco (prima `dropdownExplorer` ripetuto); l'etichetta del link dice nome e formato della risorsa.
- **Footer**: link «Dichiarazione di accessibilita'» se e' impostato `CKANEXT__DCATITA__ACCESSIBILITY_STATEMENT_URL`.
- **`css.example`**: revisione completa (focus visibile nell'header, contrasto del menu, link del footer sottolineati, campi dei form piu' grandi, pulizia delle regole duplicate); tolto il titolo d'esempio dell'ente aggiunto via CSS.

## `2026-10-22` — immagini pronte su Docker Hub
- Quattro immagini da pubblicare su Docker Hub: `ckan` (anche per i worker), `ckan-solr` (schema DCAT-AP_IT incluso), `ckan-db` (creazione database CKAN e DataStore), `ckan-nginx`. Tag `2.12-dcatapit-X.Y.Z`, `2.12` e `latest`.
- Nuovo `docker-compose.hub.yml`: avvio senza build e senza clonare il repository, solo con il compose e il `.env` (`.env.hub.example`, con porte 8080/8443 e nomi senza suffisso). Versione delle immagini in `CKAN_ITA_TAG`.
- Nuovo `scripts/build-push.sh <versione>`: build (linux/amd64) e push delle quattro immagini con le label OCI. Da lanciare dopo `docker login`.
- Nuovo `README-dockerhub.md`: descrizione per la pagina Docker Hub.
- Immagine CKAN: nuovo entrypoint `ckan/setup/ckan-ita-entrypoint.sh`. Se nel `.env` i segreti (`SECRET_KEY`, `WTF_CSRF_SECRET_KEY`, JWT) mancano o sono `CHANGE_ME`, li genera una volta e li conserva nel volume `ckan_storage`, condiviso con i worker. Con segreti reali nel `.env` non cambia nulla.
- Nuovo `ckan/docker-entrypoint.d/03_setup_groups.sh`: con `CKAN_SETUP_GROUPS=true` i gruppi tematici vengono creati da soli al primo avvio (in background, appena il web server risponde; marker nel volume). Default spento: resta valido il comando manuale `setup_groups.sh`.
- OAI-PMH: `Identify` su un catalogo vuoto (installazione nuova) dava errore 500, perche' la data del primo dataset non esisteva. Ora usa la data corrente finche' non ci sono dataset.
- OAI-PMH: l'email nella risposta Identify non e' piu' fissa nel codice; viene da `CKAN_OAIPMH_ADMIN_EMAIL` o, se vuota, da `CKAN_SYSADMIN_EMAIL`. **Istanze esistenti**: per mantenere l'indirizzo attuale impostare `CKAN_OAIPMH_ADMIN_EMAIL` nel `.env`.

## `2026-10-22` — validatore: «raccomandata» e «obbligatoria» secondo la gravita'; parole chiave tra le indicazioni AgID
- Le regole piveau usano lo stesso vincolo (`sh:minCount`) per le proprieta' obbligatorie (Violation) e per quelle raccomandate (Warning, profilo «EDP · raccomandate»). Il messaggio tradotto diceva sempre «Proprieta' obbligatoria assente»; ora dice «Proprieta' raccomandata assente» quando la gravita' e' Warning. Vale per il validatore web e il report settimanale.
- Nuova indicazione AgID (Info): dataset senza parole chiave (`dcat:keyword`), richieste per l'harvesting su dati.gov.it e valutate dall'MQA.

## `2026-10-21` — indicazione AgID: prefisso dell'editore invece che del titolare
- Quando il prefisso dell'identificativo del dataset non e' il codice IPA del titolare ma quello dell'editore (`dct:publisher`), l'indicazione ha un messaggio proprio: «il prefisso e' il codice IPA dell'editore, non quello del titolare: l'identificativo va costruito con il codice IPA del titolare», con i due codici nel valore. Caso tipico: un comune che pubblica nel proprio catalogo dataset di cui e' titolare una societa' partecipata. Resta un'indicazione (Info) e la regola resta sul titolare.

## `2026-10-21` — validatore: dataset con piu' titolari (DCAT 3)
- DCAT-AP_IT: `dct:rightsHolder` del dataset ora e' 1..N, come previsto con DCAT 3 (dataset aggregati con piu' enti titolari). Prima la regola ne ammetteva uno solo e segnalava una violazione per ogni dataset con piu' titolari.
- Indicazione AgID sul prefisso dell'identificativo: con piu' titolari basta che il prefisso coincida con il codice IPA di uno di loro (prima si guardava solo il primo letto).

## `2026-10-21` — dcatapit: il vocabolario licenze non viene piu' alterato dall'harvest
- Nella lettura della licenza (parse della distribuzione) il codice modificava `document_uri` e `uri` della riga del vocabolario licenze restituita da `get_license_from_dcat()`. Quella riga e' un oggetto SQLAlchemy della sessione: al commit dell'harvest la modifica restava nel database e valeva da quel momento per tutti i dataset con quella licenza. Esempi visti: su dati.puglia.it CC BY-SA esce come `http://creativecommons.org/licenses/by/4.0/` (con tipo e nomi BY-SA); su dati.gov.it lo stesso indirizzo descrive insieme CC BY e IODL 1.0. Il ramo DGA poteva trasformare in OtherRestrictiveClauses la licenza di tutti i dataset.
- Ora le sostituzioni si fanno su variabili locali (`lic_uri`, `doc_uri`); il risultato per il singolo dataset non cambia.
- **Da fare una volta su ogni istanza gia' in esercizio**, per ripulire il vocabolario: `ckan dcatapit load --filename <ckanext-dcatapit>/vocabularies/licences.rdf` (svuota e ricarica le licenze; le risorse conservano la loro licenza, salvata come URI). Il catalogo esposto si corregge subito, senza nuovo harvest.

## `2026-10-20` — IRI relativi mostrati come scritti nel catalogo
- Un IRI relativo nel catalogo (es. `vcard:hasEmail <opendatamilano@comune.milano.it>`, senza `mailto:`) veniva completato con la cartella di chi esegue lo script: nel report compariva `file:///home/.../opendatamilano@comune.milano.it`, un percorso del server che non c'entra con l'ente. Ora i dati si leggono con una base fittizia (`https://iri-relativo.invalid/`) e il valore si mostra com'e' scritto, con la nota "(IRI relativo: manca lo schema, es. mailto: o https://)".
- Vale per il validatore web, `validate_edp_shacl.py` e il report settimanale.

## `2026-10-20` — indicazioni AgID: temi e formati segnaposto
- Script di validazione: nuove indicazioni (Info) per tema e formato `OP_DATPRO` («dati provvisori», segnaposto) e per il formato `ARC` (quasi sempre scelto per errore).

## `2026-10-20` — validatore: punto ammesso nell'identificativo del dataset
- L'indicazione AgID sull'identificativo `codiceIPA:identificativo` ora accetta anche il punto dopo i due punti (es. `c_e506:scuole.2026`): CKAN e dcatapit non limitano i caratteri dell'identificativo (lo richiedono solo non vuoto e unico). Restano esclusi spazi, accenti, barre e altri caratteri; il codice IPA prima dei due punti resta lettere, cifre e `_`.

## `2026-10-20` — script di validazione: codice IPA con maiuscole e minuscole
- Nel profilo `agid` il codice IPA del titolare deve essere scritto come in IndicePA (`UNITO`, non `unito`), e il prefisso dell'identificativo deve coincidere esattamente. Allineato allo stack 2.10.

## `2026-10-20` — script di validazione: codice IPA del titolare su IndicePA
- Nel profilo `agid` di `tools/validate_edp_shacl.py` il codice IPA del titolare viene cercato nel dataset "enti" di IndicePA; se e' il codice di un'unita' organizzativa o un codice fiscale, l'indicazione riporta il codice IPA da usare. `--no-ipa` salta la verifica. Allineato allo stack 2.10.

## `2026-10-20` — script di validazione: formati e media type sugli elenchi di data.europa.eu
- `tools/validate_edp_shacl.py --profile vocabolari` controlla `dct:format` sul vocabolario EU `file-type` e `dcat:mediaType` sul registro IANA, con gli elenchi di data.europa.eu in `tools/shapes/vocabolari-elenchi.ttl`. Il file si rigenera a mano con il nuovo `tools/aggiorna_vocabolari.py`. Allineato allo stack 2.10.

## `2026-10-19` — script di validazione: regole AgID come indicazioni
- Nel profilo `agid` di `tools/validate_edp_shacl.py` tutte le segnalazioni sono ora `Info`: sono indicazioni operative AgID, non regole DCAT, e non cambiano l'esito ne' il codice di uscita. Allineato allo stack 2.10.

## `2026-10-19` — script di validazione: regole operative AgID
- `tools/validate_edp_shacl.py` e `tools/shapes/agid.ttl` allineati allo stack 2.10: nuovo profilo `agid` (identificativo `codiceIPA:identificativo` con prefisso uguale al codice IPA del titolare, email dell'editore del catalogo non PEC) e percorsi a sequenza mostrati per intero. Dettagli nel CHANGELOG di ckan-docker-ita.

## `2026-10-17` — `dct:relation`: ricerca per titolare invece dell'organizzazione
- Il ripiego di `dct:relation` (metrica MQA `relationAvailability`) puntava a `<site_url>/organization/<org>`. Su un portale federato come dati.gov.it le organizzazioni sono i cataloghi, non i titolari: il dataset di ASSET Puglia sta sotto `regione-puglia`.
- Inoltre lo stack 2.10 scriveva `https://www.dati.gov.it/view-dataset?organization=<org>` con l'organizzazione del portale di origine (es. `asset-puglia` da dati.puglia.it), che su dati.gov.it non esiste: il valore arrivava con l'harvest nell'extra `related_resource` e veniva ri-esposto.
- Correzione in `ckanext-dcatita` (`profile.py`, `rules.holder_relation_url`):
  - i valori `...view-dataset?organization=...` vengono scartati in serializzazione, anche se arrivano dall'harvest;
  - il ripiego punta alla ricerca dei dataset dello stesso titolare (`holder_name`; se manca, il titolo dell'organizzazione). Formato con `CKANEXT__DCATITA__RELATION_URL`; vuoto = `{site_url}/dataset/?holder_name=<titolare>`; per dati.gov.it `https://www.dati.gov.it/view-dataset?holder_name={qholder}`.
  - il titolare si legge prima dagli extra: nei risultati di `package_search`, che alimentano `catalog.ttl`, `holder_name` di primo livello vale il titolo dell'organizzazione (verificato su `synthetic-photovoltaic-data`: primo livello "Master class", titolare vero "Università del Salento").

## `2026-10-17` — publisher dei sottocataloghi con valori vuoti
- Il `dct:publisher` dei sottocataloghi usciva con `foaf:mbox ""` e, quando mancavano, con `foaf:homepage <>` e `dct:type <>`: i campi `email`, `url` e `type` vuoti dell'extra `source_catalog_publisher` (o del publisher di ripiego) venivano scritti lo stesso. Il ciclo saltava solo i valori assenti, non le stringhe vuote.
- Correzione nella nuova `patches/ckanext-dcat-patches/08_publisher_empty.patch` (su `processors.py` di ckanext-dcat v2.4.4, ciclo `publisher_sources`): anche i valori vuoti vengono saltati. `foaf:name` non cambia, perche' viene ricavato prima se manca.

## `2026-10-16` — landing page dei dataset delle Camere di Commercio verso mistralportal.it
- I dataset con `cci` nell'identificativo del titolare (Camere di Commercio) uscivano con `dcat:landingPage` su `https://www.mistralportal.it/...`. Il portale MISTRAL non esiste piu': il dominio rimanda alla home di MeteoHub (Agenzia ItaliaMeteo), quindi quelle landing page non portano al dataset. Su dati.gov.it erano circa 500 dataset, tra cui quelli della Camera di Commercio di Lecce pubblicati su dati.puglia.it.
- Correzione: tolta la regola in `ckanext-dcatita/.../subcatalogs.json`. Questi dataset ora hanno la landing page del portale che li pubblica, come gli altri.
- I dataset harvestati si correggono al successivo harvest del portale di origine.

## `2026-10-16` — lingua dei sottocataloghi harvestati scelta a caso tra quelle della sorgente
- I cataloghi sorgente possono dichiarare piu' lingue: per esempio Crispiano e Copertino dichiarano DEU, ENG, FRA, ITA e il letterale `"it"`. In fase di harvest l'extra `source_catalog_language` ne prendeva una qualsiasi (`_object_value`), quindi i sottocataloghi uscivano con `DEU`, `FRA` o `ENG` invece di `ITA`, e il valore poteva cambiare da un harvest all'altro.
- Correzione nella nuova `patches/ckanext-dcat-patches/07_catalog_language.patch` (su `profiles/base.py` di ckanext-dcat v2.4.4, `_extract_catalog_dict`): si sceglie l'italiano; altrimenti la prima lingua in ordine alfabetico. Una lingua impostata in `subcatalogs.json` continua ad avere la precedenza.
- Verificato che le sette patch si applichino in sequenza su ckanext-dcat v2.4.4. L'extra viene scritto al momento dell'harvest: i sottocataloghi gia' importati si correggono al successivo harvest.

## `2026-10-16` — `dcatap:availability` con `https://`
- `dcatap:availability` usciva con `https://publications.europa.eu/resource/authority/planned-availability/...`: le authority table EU usano `http://`, quindi il valore non corrispondeva ad alcun concetto del vocabolario. Lo generavano le opzioni del modulo in `ckanext-dcatapit/.../schema.py`, e arriva uguale anche da alcuni cataloghi harvestati.
- Correzione: il profilo `dcat_ita`, ultimo della catena, riporta a `http://` i valori di `dcatap:availability` delle distribuzioni, compresi quelli gia' salvati e quelli harvestati; nel modulo di `ckanext-dcatapit` le due opzioni ora hanno il valore `http://`.
- `tools/shapes/vocabolari.ttl`: media type IANA accettati con `http`/`https` e con o senza `www`, come fa EDP.

## `2026-10-16` — `spdx:checksum` doppio sulle distribuzioni
- Con il profilo `dcat_ap_edp_mqa` attivo ogni distribuzione con un hash usciva con due nodi `spdx:checksum` identici: una Violation EDP (`sh:maxCount 1`) per distribuzione.
- Causa: `MqaEuropeanDCATAP2Profile` eredita da `euro_dcat_ap_3` e richiama `super().graph_from_dataset()`, quindi il codice europeo delle distribuzioni gira due volte. Il checksum e' un nodo anonimo creato con un `BNode()` nuovo, quindi restava doppio; le triple con URI invece si fondono da sole.
- Correzione nella nuova `patches/ckanext-dcat-patches/06_checksum.patch` (su `profiles/euro_dcat_ap_base.py` di ckanext-dcat v2.4.4): il checksum non viene aggiunto se la distribuzione ne ha gia' uno con lo stesso valore. Senza `hash_algorithm` l'algoritmo si ricava dalla lunghezza dell'hash (32 MD5, 40 SHA-1, 64 SHA-256); prima mancava del tutto.
- Verificato che le sei patch si applichino in sequenza su ckanext-dcat v2.4.4. Stessa correzione dello stack CKAN 2.10.

## `2026-10-16` — lingua dei sottocataloghi emessa come testo
- Nei sottocataloghi `dct:language` usciva come stringa (`"http://publications.europa.eu/resource/authority/language/ITA"`): Violation EDP `sh:BlankNodeOrIRI`, una per sottocatalogo. Il `processors.py` upstream di ckanext-dcat v2.4.4 aggiunge l'extra `source_catalog_language` sempre come `Literal`.
- Correzione in `patches/ckanext-dcat-patches/01_processors.patch`: nuova funzione `_catalog_language`. Un URI resta URI (`https://publications.europa.eu/` riportato a `http://`), un codice a 3 lettere diventa `.../language/ITA`, uno a 2 lettere (`it`, `en`, `de`, `fr`, `es`) viene convertito; ogni altro valore resta letterale.
- Verificato che le cinque patch si applichino ancora in sequenza su ckanext-dcat v2.4.4. Stessa correzione dello stack CKAN 2.10.

## `2026-10-16` — `tools/validate_edp_shacl.py`: profili italiani
- Allineato alla versione dello stack CKAN 2.10. Nuova opzione `--profile`: oltre al profilo EDP (default, invariato) valida con `dcatapit` (Linee guida AgID per i cataloghi dati), `vocabolari` (authority table EU) e `hvd` (dati di elevato valore, Reg. UE 2023/138); `it` li attiva tutti e tre, `tutti` aggiunge anche EDP.
- Le shape italiane stanno in `tools/shapes/`. `--file` accetta anche RDF/XML e JSON-LD.

## `2026-10-13` — licenze harvestate trasformate in CC BY 4.0
- Su ogni dataset harvestato la licenza finiva in CC BY 4.0 anche quando il catalogo sorgente dichiarava altro (es. IODL 2.0 con `A29_IODL20`). Unica eccezione: le licenze CC0, salvate dal controllo `publicdomain`.
- Causa, in `ckanext-dcatapit/.../dcat/profiles.py`: le `license.replace(...)` trasformano il nodo `URIRef` della licenza in una `str` semplice. Le letture successive dal grafo (`dct:type`, `foaf:name`, `versionInfo`) usavano quella `str`, e rdflib non la riconosce come URI: zero risultati. Con `names` vuoto si entrava nel ramo di ripiego, che imposta `license_name` = CC BY 4.0, `license_type` = `A21_CCBY40` e `document_uri` = creativecommons by/4.0. Per lo stesso motivo la toppa per `r_lazio` veniva sovrascritta subito dopo.
- Correzione: il nodo originale viene salvato in `license_node` prima delle sostituzioni, e le tre letture dal grafo usano `license_node`. Le sostituzioni restano invariate e continuano a valere per la ricerca nel vocabolario.
- Corretta anche `names.values()[0]` (sintassi Python 2, `TypeError` su Python 3) in `list(names.values())[0]`.
- Verificato sul `catalog.ttl` del Ministero della Salute: prima `A21_CCBY40` / "CC BY 4.0", dopo `A29_IODL20` / "Italian Open Data License 2.0 (IODL 2.0)".
- Stessa correzione del repo `ckan-docker-ita` (CKAN 2.10), commit `23ae1c4`.
- Effetto atteso al prossimo harvest: le sorgenti che dichiarano licenze diverse da CC BY 4.0 e CC0 (IODL, CC BY-SA, ODbL…) mostreranno la licenza reale invece di CC BY 4.0.

## `2026-10-11` — `foaf:page` tipizzato in ogni caso, non solo dove lo imposta il fallback
- La shape DCAT-AP 3.0 impone `sh:class foaf:Document` su `foaf:page` e il validatore non dereferenzia l'URI: il tipo va dichiarato nel grafo. Finora veniva dichiarato solo sul valore che il fallback imposta di sua iniziativa.
- Caso scoperto: l'extra `documentation` della risorsa, che alcuni cataloghi sorgente pubblicano e che il mapping generico di `euro_dcat_ap` riemette come `foaf:page` senza tipo. Il fallback lo salta per la guardia `if not any(g.objects(dist, FOAF.page))`, quindi quel `foaf:page` restava senza tipo.
- Ora vengono tipizzati tutti gli oggetti di `foaf:page` del dataset e delle sue distribuzioni, con un ciclo limitato al dataset corrente: in `catalog.ttl` il grafo contiene tutti i dataset della pagina, quindi una scansione globale per ogni dataset sarebbe quadratica.
- Il difetto del doppio `##` sulle landing page riguarda solo lo stack 2.10: qui la `dcat:landingPage` viene emessa cosi' com'e', senza appendere il separatore.
- Nessun effetto sul punteggio MQA: `documentationAvailability` verifica la sola presenza del predicato.

## `2026-10-10` — `dcat:landingPage` non sempre tipizzata `foaf:Document`
- `dcat:DatasetShape` di DCAT-AP 3.0 impone `sh:class foaf:Document` su `dcat:landingPage`, e il validatore non dereferenzia: il tipo va dichiarato nel grafo. Nel profilo `dcat_ita` non esisteva un blocco dedicato, quindi la landingPage veniva tipizzata solo **per effetto collaterale**, quando il fallback di `foaf:page` capitava di usarla.
- Conseguenza: sui dataset la cui sorgente fornisce gia' `foaf:page` il fallback non scatta, la landingPage resta un IRI nudo e la shape e' violata. Verificato su un dataset harvestato da Cruscotto Italia, che emette `foaf:page` di suo (`about.html#fonti`): la `dcat:landingPage` del dataset risultava non tipizzata.
- Aggiunto il blocco di tipizzazione subito dopo la pulizia delle landingPage. Sta nel profilo `dcat_ita`, che e' l'ultimo della catena, quindi copre anche le landingPage aggiunte da `it_dcat_ap`.

## `2026-10-09` — foaf:page puntava al dataset stesso (difetto introdotto in giornata)
- Verificato sul grafo in produzione: su dati.gov.it l'URI del dataset e' **esattamente** `https://www.dati.gov.it/view-dataset/dataset?id=<name>`, lo stesso URL che il fallback di `foaf:page` costruiva. Risultato: la distribuzione documentava il dataset stesso e il nodo del dataset si portava dietro un `rdf:type foaf:Document`.
- `foaf:page` ora usa, in ordine: `documentation`/`describedBy` della risorsa, altrimenti una `dcat:landingPage` gia' presente nel grafo. Piu' una guardia: il valore non puo' mai coincidere con `dataset_ref` ne' con la distribuzione.
- Conseguenza da accettare: i dataset senza landingPage e senza documentazione sulla risorsa non espongono `foaf:page`, quindi restano a 0 su `documentationAvailability`. Preferibile a un grafo sbagliato.
- Corretto anche un difetto preesistente: su dati.gov.it `dcat:landingPage` era un IRI nudo, mentre la shape `dcat:DatasetShape` impone `sh:class foaf:Document`. Ora il tipo e' dichiarato nel grafo, nel profilo `it_dcat_ap` che gira per ultimo, cosi' copre anche le landingPage aggiunte da dcatapit. Lo stack 2.12 le tipizzava gia'.

## `2026-10-09` — organization_list?all_fields=true: il campo era `identifier` (fix in dcatapit)
- Il campo che lasciava il sentinella `missing` in output e' **`identifier`**, confermato dalla risposta ora che l'endpoint torna 200: `[k for k,v in r.items() if v is None]` -> `['identifier']`.
- Meccanismo completo: `organization_list?all_fields=true` chiama `organization_show` per ogni organizzazione forzando `include_extras=False`; `convert_from_extras` non trova extras da convertire e la chiave resta a `missing`. Nella catena di `identifier` c'e' **solo** `not_empty`, che registra l'errore ma **non rimuove la chiave** (a differenza di `ignore_missing` e `ignore_empty`, che fanno `data.pop(key)`); `group_show` poi **scarta** gli errori (`group_dict, _errors = plugin_validate(...)`) e il sentinella finisce in `json.dumps`.
- Correzione: in `show_group_schema()` (2.12) / `db_to_form_schema()` (2.10) la catena diventa `[convert_from_extras, ignore_missing] + validator`. Messo qui e non in `get_custom_organization_schema()`, perche' quella lista serve anche a `create_group_schema`/`update_group_schema`: anteporre `ignore_missing` la' renderebbe `identifier` opzionale in scrittura.
- Nota: `hvd_category` NON era a rischio, come avevo ipotizzato in un primo momento: `ignore_empty` rimuove la chiave esattamente come `ignore_missing`. Solo le catene che iniziano con `not_empty` perdono il sentinella.
- La patch al core su `_json_serial` resta come rete di sicurezza per casi analoghi in altri schemi, non e' piu' la correzione.

## `2026-10-09` — organization_list?all_fields=true restituiva 500: _json_serial muto
- Nei log di produzione: `ERROR [ckan.config.middleware.flask_app] Unhandled Object` seguito da `500 /api/3/action/organization_list render time 0.295 seconds`. Il traceback finisce in `ckan/views/api.py` `_json_serial`, che per qualsiasi tipo diverso da `datetime`/`date` solleva `TypeError("Unhandled Object")` **senza dire quale oggetto**.
- Riscontri sul campo: `organization_list?all_fields=true` -> 500 su **entrambi** gli stack (2.10 su EKS e 2.12), `group_list?all_fields=true` -> 200, `organization_show` -> 200. Quindi il problema e' nelle sole organizzazioni e in una parte di codice comune ai due stack, non nell'immagine nuova.
- `limit` e `offset` non isolano il colpevole (provati 0, 1, 2, 5, 20, 100, 300: tutti 500): CKAN dictizza e ordina tutte le organizzazioni e applica il limite dopo, quindi basta un singolo valore non serializzabile per far cadere ogni chiamata. `organization_show` funziona perche' applica `db_to_form_schema()` di dcatapit, che passa gli extra per `convert_from_extras`; in modalita' `all_fields` nessuno schema viene applicato e il dict grezzo va diritto a `json.dumps`.
- Nuova patch al core `patches/ckan-core-patches/03_json_serial_diagnostica.patch`: `_json_serial` gestisce anche `time`, `timedelta`, `set`/`frozenset` e `bytes`, e per tutto il resto **logga tipo e repr** e degrada a stringa invece di far cadere la risposta. `Decimal` e `UUID` cadono di proposito nel ramo loggato, per vedere il campo responsabile.
- **Oggetto individuato**: `type=Missing` (`ckan.lib.navl.dictization_functions.Missing`), il sentinella che navl usa per le chiavi assenti. Non e' un dato sporco: e' una catena di validator che non rimuove la chiave.
- `Missing.__str__` **solleva** `Invalid('Missing value')`, quindi il fallback generico a stringa non bastava: il sentinella va intercettato prima. La patch ora lo mappa a `None`, come fa gia' CKAN in `MissingNullEncoder` ("json encoder that treats missing objects as null").
- Da dove arriva: in CKAN 2.12 `_group_or_org_list` con `all_fields=true` chiama `organization_show` per ogni organizzazione forzando `include_extras=False`. Gli schemi custom di dcatapit (`db_to_form_schema`) antepongono `convert_from_extras` a ogni campo: senza `extras` nel dict non c'e' nulla da convertire e la chiave resta a `missing`. Resta aperto quale campo: `identifier` ha `['not_empty']` e `hvd_category` ha `['ignore_empty']`, cioe' catene senza `ignore_missing` in testa. Si identifica dalla chiave a `null` nella risposta ora che l'endpoint torna 200.

## `2026-10-09` — le ultime 3 metriche MQA a zero: adms:identifier, dct:relation, foaf:page
- Rilevate sull'API MQA di data.europa.eu (`metricsVersion 2.0.0`): dataset **7,0/7,5**, distribuzioni **7,25/7,5**, `datasetFinal` **7,125**. Gli unici `result=0` erano `admsIdentifierAvailability`, `relationAvailability` (dataset) e `documentationAvailability` (distribuzione), 0,25 ciascuna.
- Il mapping in `euro_dcat_ap` esiste (extra `alternate_identifier`, `related_resource`, `documentation`): mancano i **valori**, perche' nessuno popola quegli extra. Aggiunti fallback deterministici in `profile.py`, coerenti con quanto fatto per `adms:status`, `dct:provenance` e `byteSize`.
- `adms:identifier`: nodo `adms:Identifier` con una sola `skos:notation` (id CKAN) — `dct:identifier` porta gia' quello DCAT-AP_IT.
- `dct:relation`: pagina dell'organizzazione sul portale (`<site_url>/organization/<name>`).
- `foaf:page` sulla distribuzione: `documentation`/`describedBy` della risorsa, altrimenti la pagina del dataset, **con `rdf:type foaf:Document` nel grafo** (la shape impone `sh:class foaf:Document` e il validatore non dereferenzia).
- Nessun valore passa da `URIRefOrLiteral`: le shape di `adms:identifier` e `dct:relation` impongono `sh:nodeKind sh:BlankNodeOrIRI`, un Literal genererebbe un warning nuovo.
- Sullo stack 2.10 lo stesso fix e' spezzato in due file: `adms:identifier` deve stare in `ckanext-dcatapit` perche' il profilo `it_dcat_ap` esegue `g.remove((dataset_ref, ADMS.identifier, None))` dopo `euro_dcat_ap`. Qui no: `dcat_ita` e' l'ultimo profilo della catena, quindi i tre blocchi stanno insieme.
- Atteso: dataset 7,5/7,5, distribuzioni 7,5/7,5, `datasetFinal` **7,5**.

## `2026-10-09` — adms:status: il warning SHACL di EDP non dipendeva dal vocabolario
- Il validatore di data.europa.eu (shape `dcatap300level1`, `:StatusRestriction`) segnalava `StatusRestrictionADMS` sulle distribuzioni. Verificato sull'endpoint SPARQL di EDP: il warning scatta con **entrambi** i vocabolari — 205.860 risultati con `purl.org/adms/status/Completed` e 17.216 con l'URI EU `distribution-status/COMPLETED` usato "nudo". Cambiare valore non bastava.
- La shape richiede `skos:inScheme <...distribution-status>` **sul grafo pubblicato**: il validatore non dereferenzia il NAL. Le uniche distribuzioni senza warning (circa 3.600 su EDP) usano l'URI EU **e** dichiarano il concetto nel grafo.
- Quindi: valore riportato al vocabolario EU (`DISTRIBUTION_STATUS_SCHEME + "/COMPLETED"`) e aggiunte le due triple `a skos:Concept` / `skos:inScheme` accanto a ogni `adms:status`.
- Nota: il punteggio MQA non era comunque intaccato — `statusAvailability` risulta 0,25 assegnato anche con l'URI ADMS, perche' quella metrica misura solo la presenza della proprieta'.

## `2026-10-03` — MQA: punteggio della copia giusta su data.europa.eu
- `edp_mqa` sceglieva fra le copie EDP dello stesso `dct:identifier` quella con `quality_meas.scoring` piu' alto: per i dataset presenti anche nell'RNDT finiva per mostrare il voto del record RNDT. Ora risolve la copia che appartiene al catalogo del portale (`ckanext.dcatita.edp_catalog`, default `dati-gov-it`), interrogando `/datasets/<id>` anche per le varianti `~~N` che la ricerca testuale non restituisce. Prefisso di cache portato a `v3`.
- Il controllo delle varianti fa piu' chiamate in sequenza: un singolo read timeout non fa piu' scattare il circuit breaker (si prova la variante successiva, l'errore si propaga solo se nessuna chiamata riesce) e il timeout di lettura passa da 5 a 8 secondi.
- Allineamento della stessa correzione fatta sullo stack 2.10 (commit `d7ea2a1`).

## `2026-09-28` — dct:provenance sui dataset harvestati
- `dcatita_harvest` compila `provenance` quando manca, con i soli dati certi del dataset (ente titolare, catalogo d'origine, URL della harvest source); se non bastano, il campo resta vuoto. Copre l'indicatore MQA "Origine" (Riutilizzabilita', 0,25). Testo configurabile con `ckanext.dcatita.provenance_template`.
- Nuovo plugin autonomo `dcatita_provenance` (solo questa regola), per gli stack dove non si attiva l'intero `dcatita_harvest`.
- `ckanext-dcatita` reso importabile anche con ckanext-dcat 1.x (import condizionale di `IDCATURIGenerator`). Sullo stack 2.10, dove le estensioni sono vendorizzate in `patches/`, la stessa regola e' implementata in-place nel profilo `it_dcat_ap` di dcatapit: le due copie vanno tenute allineate.

## `2026-09-23` — adms:status sulle distribuzioni (modello MQA 0-7,5)
- Il profilo `dcat_ita` aggiunge `adms:status` = `.../distribution-status/COMPLETED` alle distribuzioni con un URL reale, senza sovrascrivere uno status gia' dichiarato dalla sorgente. Su CKAN 2.10 era una patch a `euro_dcat_ap.py` di ckanext-dcat; qui non serve toccare upstream, che mappa gia' `status` -> `adms:status` (`euro_dcat_ap_base.py`): bastava valorizzarlo.

## `2026-09-19` — Campi multilingua stampati come dict
- Alcuni cataloghi harvestati valorizzano i campi multilingua (es. `holder_name`) con un dict `{'en': '...'}`: la scheda dataset mostrava letteralmente `Nome: {'en': 'ATS della Montagna'}`. Aggiunto `helpers.localize_field_value()` (lingua corrente → it → en → primo valore), applicato in `couple_to_dict` e `couple_to_html`, cioe' in tutti i campi "accoppiati" della scheda (titolare, creatore, publisher…). Gestisce dict, JSON e repr Python; le stringhe normali restano invariate.

## `2026-09-19` — Etichetta DGA sui dataset ad accesso limitato
- I dataset con `dct:accessRights` RESTRICTED mostrano un badge **DGA** accanto al titolo (risultati di ricerca e pagina dataset), che linka alla ricerca filtrata. Helper `dcatita_is_restricted` / `dcatita_restricted_search_url` e snippet `snippets/dcatita_dga_badge.html` in ckanext-dcatita; override di `snippets/package_item.html` (blocco `heading_meta`) e `package/read.html` (blocco `page_heading`).

## `2026-09-13` — DataStore con tipi delle colonne
- Attivato `ckanext.xloader.use_type_guessing` (con `strict_type_guessing=false`: una colonna con celle sporche diventa `text` invece di far fallire l'intero typing) e alzato `ckan.max_resource_size`, da cui dipende `max_type_guessing_length` (default: 1/10). Il Data Dictionary non e' piu' tutto `text`: sul catalogo di collaudo 32 colonne `numeric` e 1 `timestamp` su 70.
- `use_type_guessing` agisce **solo alla creazione** della tabella DataStore: `xloader submit` su una risorsa gia' caricata non ritipizza. Per il pregresso c'e' `scripts/maintenance.sh xloader-retype [N]` (datastore_delete + submit, a scaglioni).
- Il percorso con tipi (tabulator) e' molto piu' lento del `COPY` diretto e rifiuta i CSV con righe piu' lunghe dell'intestazione: quelle risorse restano senza anteprima.

## `2026-09-13` — Fix post-esercizio
- dcatapit `IGroupForm.create_group_schema`: `default_group_schema` non esiste in 2.12 (`default_create_group_schema`): la creazione di organizzazioni/gruppi dava 500.
- ckanext-harvest: i consumer gather/fetch morivano ogni ~60 s con `redis.exceptions.TimeoutError: Timeout reading from socket` (BLPOP senza timeout) e venivano rilanciati da Compose. Patch `04_queue_redis_timeout.patch`: attesa a blocchi di 30 s e riconnessione automatica sugli errori di rete.

## `2026-09-13` — Badge MQA opzionale
- Il badge "Punteggio qualità dal portale europeo" (nel 2.10 era una copia intera di `package/read.html`) e' ora un override pulito in ckanext-dcatita (`templates/package/read.html`, blocchi `package_notes` e `scripts`), attivabile con `CKANEXT__DCATITA__MQA_BADGE=true`. Sensato solo per cataloghi harvestati da data.europa.eu.

## `2026-09-13` — Fix: commit negli hook (ResourceClosedError su package_update)
- CKAN 2.12 esegue gli hook `after_dataset_*`/`after_resource_*` dentro un SAVEPOINT di `package_update`; multilang (`PackageMultilang/GroupMultilang/ResourceMultilang.persist`) e la localizzazione tag di dcatapit facevano `Session.commit()` nell'hook, chiudendo la transazione esterna: `sqlalchemy.exc.ResourceClosedError: This transaction is closed` su qualunque salvataggio successivo nella stessa action (bulk privato/elimina dell'organizzazione, harvest, API). Ora fanno `flush()`; il commit resta all'action o al comando CLI chiamante (`ckan dcatapit load` committa gia' da solo).
- Stessa causa, altra forma: `DomainObject.save()`/`purge()` di CKAN fanno **commit**; dcatapit (`interfaces.py`) e multilang (`plugin.py`, `logic/package.py`, `logic/resource.py`) li usavano negli hook quando un campo localizzato cambiava. Sostituiti con `add/delete + flush`; i persist di multilang e `TagLocalization.persist` lavorano in un savepoint locale, cosi' un errore (es. chiave duplicata) annulla solo quello e non il salvataggio del dataset. Gli harvester multilang, che girano fuori dalle action, restano invariati.

## `2026-09-12` — Pulizia dei residui 2.10
- Rimossi dalla repo `ckan/Dockerfile.legacy-2.10` e i file di `ckan/patches` non piu' usati (copie intere di moduli CKAN/Pylons: `base.py`, `core.py`, `xmlrpc.py`, `jsonrpc.py`, `supervisord.conf`, `command.py`, `model_dictize.py`, `validators.py`, `util.py`, template ecc.). Restano nella history.
- Le due patch core ancora necessarie sono riportate come `.patch` contro CKAN 2.12.0 in `ckan/patches/ckan-core-patches/`: selettore lingua con campo `redirect_url` (un campo `url` nel form dataset sovrascriveva l'extra `landingpage`). La patch `resource_id_validator` min 5 non serve piu': il validator non esiste in 2.12.
- **Attenzione (CKAN >= 2.11)**: gli `id` di risorse devono essere UUID v4. La patch al CKAN harvester (`03_ckanharvester.patch`) non allunga piu' gli id corti con cifre casuali (oggi invalidi) ma rimuove gli id non-UUID lasciandoli generare a CKAN. Gli id dei dataset remoti restano ammessi (schema sostituito dall'harvester).

## `2026-09-12` — Post-switch: landingPage in subcatalogs.json, cache organizzazioni, log
- Le ~200 righe di mapping `holder_identifier -> landingPage` di `dcatapit/dcat/profiles.py` (e la riscrittura per ente delle URI delle distribuzioni, ormai doppia) sono sostituite da `rules.landing_page()` di ckanext-dcatita, guidata dalla chiave `landing` di `subcatalogs.json` (45 voci). Unico posto per le regole per ente.
- `organization_show` in dcatapit (indicizzazione, `package_search`, profilo RDF) passa da una cache per processo con TTL 120 s, invalidata alla modifica di un'organizzazione: `catalog.ttl` non interroga piu' il DB per l'organizzazione di ogni dataset.
- Log delle estensioni a INFO (`CKAN_LOG_LEVEL_EXTENSIONS`, default INFO): multilang a DEBUG scriveva centinaia di righe per pagina di catalogo.
- Profilo `dcat_ap_edp_mqa`: i cicli su spatial/language/accessRights/theme/format scorrevano l'intero grafo a ogni dataset (O(n²): 44 s su 64 per una pagina di 100 dataset); ora limitati al dataset corrente e alle sue distribuzioni. Cache del vocabolario licenze in dcatapit (2.500+ query per pagina). Risultato: `catalog.ttl` **10-12 s/pagina** contro 25-30 prima e ~18 s del 2.10.
- certbot: deploy hook in `/etc/letsencrypt/renewal-hooks/deploy/` che ricarica NGINX del nuovo stack; `certbot renew --dry-run` OK per il certificato del catalogo.

## `2026-09-12` — Fase 6: migrazione del catalogo reale e switch in produzione
- Restore del DB del 2.10 (10.437 dataset, 8 harvest source, 204k risorse, 314k extras, 44k righe multilang) nel nuovo stack: `ckan db upgrade` porta lo schema a `9445ce34fc23` (2.12), converte gli extras in JSONB e rimuove `package_extra`; le migrazioni Alembic di harvest/dcatapit/multilang sono compatibili (solo `DROP ... IF EXISTS`).
- Reindex Solr di 10.437 dataset senza errori (~1,6 dataset/s con dcatapit + multilang).
- Confronto `dataset.ttl` 2.10 vs 2.12: stesse URI, identificatori, landingPage e cardinalita' dei predicati. Differenze volute: date solo-giorno come `xsd:date`, `dcat:byteSize` come `xsd:nonNegativeInteger` (DCAT-AP 3), landingPage tipizzata `foaf:Document`, downloadURL `rdfs:Resource`, nessun nodo `vcard:Organization` orfano.
- Fix emersi sul catalogo reale: `before_dataset_index` senza `theme`, `organization_show` mancante in `package_search`, `Group._extras` in multilang `group_list`, byteSize decimal che rompeva il profilo DCAT-AP 3 sulle pagine del catalogo, `UnknownIPR` ridondante sulle licenze, nodo distribuzione sdoppiato (`resource_uri()` ora riscritto per tutti i profili via cache dataset→subcatalog), `//` nella landingPage di dcatapit.
- Produzione: `docker-compose.prod.yml` + `nginx/prod/default.conf` (Let's Encrypt dell'host, redirect 80→443). Switch dell'istanza di collaudo dal 2.10 al 2.12 con il vecchio stack fermato ma intatto (rollback = `docker compose start`).
- Tempi di `catalog.ttl`: ~20-27 s/pagina contro ~18 s del 2.10 (ereditati: `organization_show` per dataset in dcatapit e log DEBUG multilang) — ottimizzazione in una fase successiva.
- Dichiarate le opzioni di configurazione di dcatapit e dcatita (`config_declaration.yaml`): niente piu' warning "Option ... is not declared".

## `2026-09-12` — Fase 5: OAI-PMH server e profilo MQA
- `ckan/ckanext-oai-pmh-server`: `iteritems`->`items`; `pyoai` patchato a build time (`patches/patch_pyoai.py`) perche' importa `pkg_resources`, assente con i setuptools recenti. Configurazione OAI riapplicata a ogni avvio (idempotente), token xloader ricreato quando manca in `ckan.ini`.
- `ckan/ckanext-dcat-ap-edp-mqa`: il profilo `dcat_ap_edp_mqa` ora estende `EuropeanDCATAP3Profile` e va usato **al posto** di `euro_dcat_ap_3` (`dcat_ap_edp_mqa it_dcat_ap dcat_ita`); cache dei vocabolari EDP nel volume `ckan_storage` con fallback ai file bundled (il nome file upstream conteneva una virgoletta tipografica).
- `dcat_ita`: potatura dei nodi-licenza orfani (`dct:type adms:licencetype/UnknownIPR`) lasciati dal profilo EU quando `it_dcat_ap` sostituisce `dct:license`.
- Init: `initdb`/`load` dei vocabolari dcatapit saltati se `dcatapit_vocabulary` e' gia' popolata (controllo sul DB).

## `2026-09-12` — Fase 4: ckanext-dcatapit e ckanext-multilang su CKAN 2.12
- `ckan/ckanext-dcatapit` (fork con le fix DGA/licenze in `profiles.py`) adeguato a CKAN 2.12 / Python 3.14 / SQLAlchemy 2: extras JSONB al posto di `PackageExtra`/`GroupExtra`, `IGroupForm` con `create/update/show_group_schema()`, CSRF nel form thesaurus, import senza Pylons/routes, `map_imperatively` e `has_table` nei modelli, `ConfigParser.read_file`, regex raw, migrazione Alembic tollerante all'ordine con `initdb`, guardie su `holder_identifier`/`frequency`/multilang assenti.
- Autocomplete dei vocabolari (`/api/2/util/vocabulary/autocomplete`) riscritto come blueprint Flask: sul 2.10 la rotta Pylons era gia' morta.
- `ckan/ckanext-multilang` vendorizzato da geosolutions-it (master 2026-05) e portato a SQLAlchemy 2; va caricato **prima** di `dcatapit_pkg`.
- Init una tantum (vocabolari, tabelle) protetto da un marker nel volume `ckan_storage` invece che in `ckan.ini`.
- NGINX: `resolver` Docker dinamico per l'upstream (niente 502 dopo un rebuild di ckan) e timeout 600s.

## `2026-09-12` — Fase 3: ckanext-dcat 2.4.4 (DCAT-AP 3) + ckanext-dcatita
- `ckanext-dcat` upstream **v2.4.4** (DCAT-AP 3, CKAN 2.12, Python 3.14) al posto della copia patchata basata su un master 2024. Profilo di default `euro_dcat_ap_3` (funziona senza ckanext-scheming: il ramo scheming si autodisattiva).
- Le ~1.400 righe di patch storiche sono state riscritte come estensione **`ckan/ckanext-dcatita`** che usa le interfacce ufficiali (`IDCATRDFHarvester`, `IDCATURIGenerator`, `ckan.rdf.profiles`): plugin `dcatita_harvest`, `dcatita_uri`, profilo `dcat_ita`. Le mappe per ente (URI dei subcatalog, publisher, licenze, formati, media type) stanno in `subcatalogs.json`.
- Restano 4 patch minime in `ckan/patches/ckanext-dcat-patches/` (subcatalog dell'organizzazione via `site`, `dcat:service`, `dcatapit:Catalog`/`dct:issued`/`themeTaxonomy`, `fq` multipli ed esclusione RESTRICTED per l'harvest EDP, file-type nel JSON harvester).
- Differenze volute: `access_rights` non viene piu' forzato a PUBLIC se la sorgente dichiara RESTRICTED (DGA); gli errori di validazione in creazione non vengono piu' nascosti.

## `2026-09-12` — Fase 2: ckanext-harvest 1.6.3
- `ckanext-harvest` upstream **v1.6.3** (supporto ufficiale CKAN 2.12) installato in editable + 2 patch locali in `ckan/patches/ckanext-harvest-patches/` (normalizzazione cataloghi federati in `ckanharvester.py`; harvest source con URL duplicato non bloccante). La copia vendorizzata e' stata rimossa: gli upgrade futuri sono `@vX.Y.Z` nel Dockerfile + riapplicazione patch.
- Consumer `gather` e `fetch` come servizi Compose (`ckan-gather`, `ckan-fetch`) al posto di supervisord.

## `2026-09-12` — Fase 1: CKAN 2.12.0 su Python 3.14
- Nuova repo `ckan-docker-ita-212`: base `ckan/ckan-base:2.12.0-py3.14`, solo core + `ckanext-xloader` 2.5.0 (editable sotto `/srv/app/src`, altrimenti il namespace `ckanext` non lo vede).
- Solr `ckan/ckan-solr:2.12-solr9` con `managed-schema` = schema ufficiale 2.12.0 + campi custom dcatapit/multilang (`dcat_theme`, `dcat_subtheme`, `resource_license`, dynamicField `dcat_subtheme_*`, `organization_region_*`, `resource_license_*`, `package_multilang_localized_*`).
- `SECRET_KEY` al posto di `beaker.session.secret`; `recline_view` rimosso (non esiste da 2.11); worker `ckan jobs worker` come servizio Compose; `EXTRA_UWSGI_OPTS` gestito nativamente dall'immagine base (patch `04_patch_uwsgi.sh` rimossa).
- `.env.example` con `COMPOSE_PROJECT_NAME=ckan212`, nomi container `*212` e porte `8090/8453` per convivere con uno stack 2.10 sulla stessa macchina.
- Pylons/routes e `patches/base.py` non sono piu' installabili su Python 3.14: le estensioni che li usavano (dcatapit, oai-pmh, edp-mqa) verranno riportate su `ckan.plugins.toolkit` nelle fasi 3-5.

---
## Storico della repo di origine (ckan-docker-ita, CKAN 2.10)


## `2026-06-01`
Pulizia e robustezza del setup Docker (versione demo):
- **Nessun dominio hardcoded**: `ckan.oaipmh.base_url` e `ckanext.dcat.base_uri` sono derivati da `CKAN_SITE_URL`; aggiunta variabile opzionale `CKAN_OAIPMH_BASE_URL`. GeoNames parametrizzato via `GEONAMES_USERNAME`.
- **`.env.example` riscritto**: rimossi gli spazi attorno agli `=` (causa di valori con spazi spuri), blocco iniziale "DA MODIFICARE", `CKAN_VERSION=2.10.9`, `TZ=Europe/Rome`.
- **`docker-compose.yml`**: rimossa la chiave obsoleta `version`; eliminati gli override `environment:` sugli URL DB che divergevano dal `.env` sul `?sslmode=disable` (sorgente unica = `.env`); healthcheck CKAN con `start_period: 300s` per evitare lo stato `unhealthy` durante il caricamento dei vocabolari; healthcheck db/solr/redis con intervalli espliciti.
- **NGINX**: espone sia HTTP (`NGINX_PORT_HOST`) sia HTTPS (`NGINX_SSLPORT_HOST`); corretto l'ENTRYPOINT con `openssl` malformato (doppio `-keyout` verso directory inesistente); certificato self-signed generato una sola volta in `certs/`.
- **Setup gruppi**: lo script `03_ckan_groups.end` (estensione non eseguita dall'entrypoint) sostituito da `setup_groups.sh`, idempotente, copiato in `/srv/app/setup_groups.sh` ed eseguibile con `docker compose exec ckan bash /srv/app/setup_groups.sh`.
- **Dockerfile CKAN**: `apt-get update && apt-get install -y nano curl` (prima `apt install nano` falliva); corretto `chmod` che puntava al file sbagliato (`topics.json` -> `regions.rdf`).
- **Repo ripulito**: rimossi `__pycache__/`, `*.pyc`, file `*.orig`/`*.old`/`*.pyintermedio` e la chiave TLS privata committata in `nginx/setup/`.


## `2026-03-15`
E' stato inserito il file bash `04_patch_uwsgi.sh` che estende lo star_ckan.sh con  gli EXTRAS di uSWGI. Nel file .env è stato inserito EXTRA_UWSGI_OPTS=--http-timeout 600 --socket-timeout 600 --ignore-sigpipe --ignore-write-errors --disable-write-exception che estende il time out del CKAN nella creazione dei catalog.rdf/ttl, da 60 secondi a 600 per i cataloghi molto grossi o CKAN sottodimensionati

## `2026-02-19`
Estensione patchata per OAI-PMH per l'interfacciamento con OPENAIRE. Configurare lo script /docker-entrypoint.d/01_setup_xloader.sh con l'url del proprio server. Esempio https://<dominio-del-portale>/oai?verb=ListMetadataFormats oppure https://<dominio-del-portale>/oai?verb=Identify o. Per elenco totale da una data --> https://<dominio-del-portale>/oai?verb=ListRecords&metadataPrefix=oai_datacite&from=2026-01-01.
## SE NON  SERVE OpenAIRE cancellare dcat_ap_edp_mqa in 01_setup_xloader.sh in ckanext.dcat.rdf.profiles e nel file .env nella sezione plugin

## `2026-02-13`
Migrazione al CKAN 2.10.9 e fix vari

## `2026-02-10`
Fix docker-compose.yml per errore primo avvio

## `2026-01-27`
Inserito file css.example con il css da inserire nel Front End dell'Admin, nel caso si voglia avere un layout diverso.

## `2026-01-07`
Patch per hasPart come subcatalog per le organizzazioni create in locale
dovete sempre e solo accertarvi che quando create una organizzazione il campo URL sia sempre valorizzato (diventa il site e quindi la URI del subcatalog).

## `2025-12-24`
Eliminato il Datapusher ed inserito di Xloader

## `2025-12-22`
Patch del 2025-04-09 disattivata e abilitato il recepimento automatico della url tramite ckan_site_url

## `2025-12-20`
Risolto bug per HVD non valorizzati nelle modifiche manuali e che generavano extras hvd_category: "" al posto di non creare proprio la proprietà

## `2025-09-15`
test per Postgres16 nativamente supportato. Modificati i files Docker e .yml. Beta

**DATA.EUROPA.EU** richiede che le accessURL e i downloadURL siano raggiunbili in HEAD con risposta 200. Testare le proprie risorse con CURL -I URL 

Versione beta, stabile

~~## `2025-04-09`~~
OBSOLETA: ~~nel file __euro_dcat_ap.py__ è inserita una patch delicata. l'accessURL viene sostituito con la landingpage della risorsa sul CKAN e il downloadURL viene popolato con il valore di download della risorsa (ex accessURL). Sostituire il path del dominio con il proprio portale CKAN:~~

	    if dataset_dict.get('id'):
               resource_dict['access_url']='https://<dominio-del-portale>/dataset/'+dataset_dict['id']+'/resource/'+resource_dict['id']

~~Se NON si vuole tale trasformazione, commentare le due righe di codice precedenti. il downloadURL, in tal caso, verrà impostato identico all'accessURL~~

## `2024-09-27`
Il codice è al 99,999% pronto per una installazione stand alone. le patch che ogni tanto aggiorno sono per harvesting di cataloghi remoti. Se non è il vostro caso, credo che si possa considerare stabile.

## `2024-06-27`
La mappatura automatica dei GRUPPI durante gli harvesting, è settata manualmente nel file `mapping.py` (estensione DCATAPIT) e non in nella variabile ckanext.dcatapit.theme_group_mapping.file in ckan.ini. Punta a /srv/app/patches/theme_to_group.ini . Questo file viene copiato automaticamente in quella posizione, non bisogna fare nulla nella compilazione da Docker proposta. Se si fanno configurazioni differenti, va modificato il path.

## `2024-06-20`
RISOLTO HARVESTING SIA IN RDF/TTL CHE CON DCAT JSON. ESEGUIRE 2 VOLTE L'HARVESTING PER ATTIVARE PATCH SUCCESSIVE SU FORMATI,ACCESS_RIGHTS ect

## `2024-06-19`
SE SI VUOLE AVERE IL FILTRO HVD CATEGORY modificare in ckan.ini -> search.facets = organization groups tags res_format license_id hvd_category

## `2024-06-18`
PRESENTI ANCORA ALCUNI BUG IN HARVESTING JSON. 

## `2024-06-07`
AGGIORNATO FRONTEND DI CKAN CON HVD, ACCESS SERVICE E APPLICABLE LEGISLATION. 

## `2024-06-01`
VERSIONE NON STABILE E CON MOLTI ERRORI: DA NON USARE IN PRODUZIONE. 















