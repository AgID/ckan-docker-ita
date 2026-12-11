# Changelog — serie CKAN 2.10 (ultima versione: commit `a3b44f1`)

## `2026-11-20` — immagine nginx: versione fissa 1.30.7 (aggiornamento di sicurezza)
- `nginx/Dockerfile`: l'immagine di base passa da `nginx:stable-alpine` a `nginx:1.30.7-alpine`. nginx 1.30.7 (18/11/2026) corregge le vulnerabilita' note come NGINX2Root (CVE-2026-123007, CVE-2026-123633, CVE-2026-123634, CVE-2026-121810, CVE-2026-113425); sono affette tutte le versioni fino alla 1.30.6.
- La configurazione fornita non attiva le funzioni coinvolte (HTTP/2, HTTP/3, proxy mail, `resolver` con sottorichieste), ma l'aggiornamento va fatto comunque. Chi ha aggiunto `http2` alle direttive `listen` e' esposto a CVE-2026-123007 finche' non ricostruisce l'immagine.
- Con il tag fisso la versione non dipende piu' da quando e' stata scaricata l'immagine di base: i prossimi aggiornamenti di nginx arriveranno come modifica di questa riga.
- Aggiornamento: `docker compose build --pull nginx` e poi `docker compose up -d --no-deps nginx` (pochi secondi di fermo del solo proxy). Verifica: `docker compose exec nginx nginx -v` deve rispondere `nginx/1.30.7`.
- Attenzione: se certificati o `default.conf` sono stati copiati a mano dentro il container (senza volume), vanno salvati prima con `docker cp` e rimessi dopo, perche' la ricostruzione ricrea il container.

## `2026-11-14` — form risorsa: elenco ristretto di licenze
- La select «Licenza» del form risorsa proponeva tutte le ~60 voci del vocabolario licenze. Nuova impostazione `ckanext.dcatapit.form_licenses` (dal `.env`: `CKANEXT__DCATAPIT__FORM_LICENSES`, codici separati da spazi): default `A21_CCBY40 A31_CCBYSA40 A11_CCO10 A310_ODBL A29_IODL20` (CC BY 4.0, CC BY-SA 4.0, CC0 1.0, ODbL, IODL 2.0), in elenco piatto.
- **Se non serve un elenco ristretto, lasciare la variabile vuota** (`CKANEXT__DCATAPIT__FORM_LICENSES=`): il form torna a proporre tutte le licenze.
- Se la risorsa ha gia' una licenza fuori elenco (harvest, dati precedenti) questa resta in fondo alla select e selezionata: salvando dal form non si perde.
- Solo il form: vocabolario nel DB, mappatura delle licenze in harvest, export DCAT e MQA restano sull'elenco completo.

## `2026-11-14` — validatore: shape EDP DCAT-AP 3.0.1
- data.europa.eu valida dal 07/11/2026 con il profilo piveau `dcatap301level1` (prima `dcatap300level1`). Nelle shape 3.0.1 `dcat:byteSize` deve essere `xsd:nonNegativeInteger`, non piu' `xsd:decimal`.
- `tools/shapes/edp/shapes.ttl` aggiornato alla 3.0.1 di piveau-metrics-validating-shacl (unica riga cambiata); `shapes_recommended.ttl` e `deprecateduris.ttl` invariati.
- `validate_edp_shacl.py`: default `--dcatap 3.0.1`; validatore web: etichette DCAT-AP 3.0.1.

## `2026-11-10` — harvest RDF: priorita' tra sorgenti con lo stesso identificativo
- Quando due sorgenti harvestano lo stesso dataset (stesso `dct:identifier`, URI diversi: es. una PA che pubblica sia sul geoportale nazionale sia sul portale regionale) vinceva la sorgente harvestata per prima; l'altra dava a ogni giro `Create validation Error: {'Identifier': 'Another package exists with the same identifier'}` (e spesso anche `'Name': 'That URL is already in use.'`). Per cambiare proprietario bisognava svuotare il database e rifare l'harvest di tutto.
- Nuova opzione `ckan.harvest.source_priority` (variabile `CKAN__HARVEST__SOURCE_PRIORITY`): slug delle sorgenti separati da spazio o virgola, dalla priorita' piu' alta. Nell'import di `dcat_rdf`, se il dataset non e' gia' della sorgente (guid) ma esiste un dataset attivo con lo stesso identificativo posseduto da un'altra sorgente:
  - la sorgente corrente ha priorita' piu' alta → **sostituisce il dataset**: quello dell'altra sorgente viene staccato dai suoi harvest object ed eliminato definitivamente (`dataset_purge`), poi la sorgente prioritaria lo crea da zero con i propri metadati, come dopo un database pulito e un reharvest (id e name nuovi, quelli della sorgente prioritaria);
  - la sorgente proprietaria ha priorita' piu' alta → il dataset non viene creato e il job report della sorgente non prioritaria mostra l'errore `identifier ... gia' presente dalla sorgente prioritaria <slug>` (al posto del generico «Another package exists with the same identifier»);
  - nessuna delle due in lista, oppure dataset non harvestato (inserito a mano) → comportamento invariato.
- Senza l'opzione non cambia nulla. Basta un reharvest della sola sorgente prioritaria per sostituire i dataset gia' presi dall'altra, senza svuotare il database.
- Con una sola sorgente in lista (es. `geodati-hvd`) quella vince su tutte le altre.
- Per le sorgenti in lista, se al momento della creazione il `name` e' gia' usato da un altro dataset attivo (titolo omonimo, identificativo diverso), si usa un name univoco con suffisso numerico invece di dare `'Name': 'That URL is already in use.'`.
- Dopo il purge il documento viene tolto esplicitamente dall'indice Solr: l'indicizzazione automatica del purge lasciava nei log un `NotFound` di `package_show`.
- Le sorgenti non in lista contano come priorita' piu' bassa di tutte quelle elencate.

## `2026-11-03` — harvest RDF: errore SSL nel gather con Python 3.10 e urllib3 2.x
- `ckanext-dcat/harvesters/base.py` (`CustomSslContextHttpAdapter`): le richieste del gather partono con `verify=False`, ma il contesto SSL dell'adattatore lasciava `check_hostname` attivo. Con Python 3.10 e urllib3 2.x questo da' `ValueError: Cannot set verify_mode to CERT_NONE when check_hostname is enabled`: il gather consumer va in errore e il job resta in `Running` senza oggetti. Ora il contesto ha `check_hostname = False` e `verify_mode = CERT_NONE`, coerente con `verify=False`.

## `2026-11-03` — harvest: si conserva la `dct:provenance` del catalogo d'origine
- Il parser di base legge `dct:provenance` solo come letterale: quando il catalogo d'origine la pubblica nella forma DCAT-AP (`[ a dct:ProvenanceStatement ; rdfs:label "..." ]`) il testo si perdeva e l'export usava sempre il testo composto («Dataset pubblicato da {titolare} nel catalogo ...»). Con piu' titolari (`dct:rightsHolder` 1..N) il testo citava uno solo di loro, diverso da un harvest all'altro.
- `dcatapit/dcat/profiles.py` (`_parse_source_provenance`, in `parse_dataset` prima di `_set_provenance`): si prende il letterale o l'`rdfs:label` del ProvenanceStatement (preferenza: lingua di default del portale, poi senza lingua, poi la prima disponibile). Se il nodo non ha label, si scarta l'id del nodo lasciato dal parser di base e resta il testo composto, come prima.
- Vale dal prossimo harvest delle sorgenti RDF (che rielabora tutti i dataset).

## `2026-10-26` — regole sul titolare senza errori se il titolare manca
- `_add_source_catalog`: le regole `'...' in dataset_dict.get('holder_identifier')` davano TypeError (500 sulla pagina del catalogo) su un dataset senza titolare; ora usano una stringa vuota. Stessa protezione per la regola BDAP su `holder_name`.

## `2026-10-26` — nome dell'editore del sottocatalogo dall'organizzazione
- Con l'organizzazione che ha un `site`, anche il nome (`foaf:name`) dell'editore del sottocatalogo e' ora il titolo dell'organizzazione, come gia' identificativo e tipo. Prima veniva dal catalogo d'origine del primo dataset della pagina e cambiava da una pagina all'altra (es. "ARPAT - Agenzia regionale per la protezione ambientale della Toscana" sul sottocatalogo di Regione Toscana, con identificativo `r_toscan`).
- La funzione `_get_org_identifier_if_site` diventa `_get_org_info_if_site` e restituisce codice IPA e titolo.

## `2026-10-26` — editore del sottocatalogo dall'organizzazione; regola ACI esatta
- **Editore del sottocatalogo** (`processors.py`, `_add_source_catalog`): `dct:identifier` e tipo ADMS dell'editore venivano presi dal titolare del primo dataset della pagina. Con un catalogo aggregatore (Regione Veneto, Marche, Lombardia, Toscana...) l'identificativo cambiava da una pagina all'altra ed era quello di un comune qualsiasi, a volte un nome invece del codice IPA (su lod.dati.gov.it il sottocatalogo di dati.veneto.it ne aveva 62 diversi). Ora, se l'organizzazione ha un `site` (il sottocatalogo e' il suo), si usano il suo codice IPA (`identifier` dell'organizzazione) e il tipo ADMS che ne deriva; altrimenti, come prima, il titolare. I dataset inseriti dal front end Drupal restano con editore AgID. Il codice IPA dell'organizzazione viene scritto in minuscolo (nel campo puo' essere in maiuscolo, es. `C_D171`) e il tipo ADMS si calcola senza distinguere maiuscole e minuscole (prima `C_D171`, `M_ef`, `PCM` restavano senza tipo).
- **Regola ACI**: `'aci' in holder_identifier` scattava su qualunque titolare che contenesse "aci" (es. "Consiglio di bacino Laguna di Venezia", 24 dataset su dati.gov.it): URI del dataset, catalogo `lod.aci.it` ed editore "OpenData Aci" potevano finire su dataset non di ACI. Ora il confronto e' esatto (`aci`, maiuscole e spazi esclusi), nei 5 punti in cui compariva.

## `2026-10-26` — copertura e licenza del catalogo d'origine sul sottocatalogo
- Dall'harvest RDF del catalogo d'origine si salvavano solo titolo, descrizione, homepage, lingua, data di modifica ed editore: `dct:spatial` e `dct:license` si perdevano, e il sottocatalogo esportato ne restava privo (es. CCIAA Marche: il catalogo d'origine dichiara ITA e CC BY 4.0).
- `profiles/base.py` (`_extract_catalog_dict`): nuovi extra `source_catalog_spatial` e `source_catalog_license` (solo IRI; piu' valori come lista JSON).
- `processors.py` (`_add_source_catalog`): li scrive sul sottocatalogo (`dct:spatial`, `dct:license` con `dct:LicenseDocument`). La copertura non viene tipizzata `dct:Location`, perche' e' un IRI di vocabolario e la shape chiederebbe bbox/centroid.
- Valgono dal prossimo harvest delle sorgenti RDF (che rielabora tutti i dataset); le sorgenti CKAN via API non portano il catalogo d'origine.

## `2026-10-25` — sottocatalogo: editore AgID con codice e tipo di AgID
- Per i dataset inseriti dal front end Drupal di dati.gov.it l'editore del sottocatalogo è AgID («Agenzia per l'Italia digitale - Portale nazionale dei dati aperti», da `source_catalog_publisher`), ma `dct:identifier` e `dct:type` venivano dal titolare del dataset (es. `c_d810`, `LocalAuthority`). Ora, quando l'editore è il Portale nazionale dei dati aperti, l'editore del catalogo ha `dct:identifier "agid"` e `dct:type` NationalAuthority. Il titolare del dataset (`dct:rightsHolder`) non cambia.

## `2026-10-25` — form del dataset: piu' titolari e piu' categorie HVD
- **Titolare** (`dct:rightsHolder`, 1..N): nel form era in sola lettura e il campo `holder` (lista JSON dei titolari) non veniva mostrato. Per i dataset inseriti a mano l'organizzazione resta sempre il primo titolare e compare come riga fissa (in un dataset nuovo segue la scelta nel menu dell'organizzazione); con «Aggiungi titolare» se ne indicano altri, con nome e codice IPA/IVA per riga. Nel campo `holder` si salvano solo i titolari aggiuntivi: l'organizzazione la aggiunge l'export (`_add_right_holder`), cosi' se il dataset cambia organizzazione il titolare la segue; un titolare con lo stesso codice dell'organizzazione non viene ripetuto. La pagina del dataset mostra l'organizzazione seguita dai titolari aggiuntivi. Dal form ogni riga deve avere nome e codice; harvest e API non sono toccati da questo controllo.
- Dataset harvestati: titolari in sola lettura (vengono riscritti dall'harvest successivo). La lista `holder` e i campi `holder_name`/`holder_identifier` restano come campi nascosti: prima, salvando dal form un dataset harvestato con piu' titolari, la lista andava persa.
- **Categoria HVD** (`dcatap:hvdCategory`, 1..N): il menu a tendina ammetteva una sola categoria e, sui dataset harvestati con piu' categorie (`uri1, uri2`), non ne mostrava nessuna: un salvataggio dal form le cancellava. Ora sono caselle di spunta (gruppo con `role="group"`); le categorie non in elenco arrivate dall'harvest restano visibili e selezionate. Nuovo validatore `dcatapit_hvd_category`: salva sempre `uri1, uri2`, lo stesso formato dell'harvest, e toglie il campo se non ce ne sono.
- Il filtro «Categorie HVD» della ricerca mostra ancora una combinazione di piu' categorie come voce unica (campo Solr a valore singolo), come gia' per i dataset harvestati.

## `2026-10-25` — export: `dcatap:applicableLegislation` dei dataset HVD senza ELI
- La regola di export che aggiunge `dcatap:applicableLegislation` ai dataset che non ne hanno una (indicatore MQA di data.europa.eu) metteva la Direttiva Open Data 2019/1024 anche ai dataset con `dcatap:hvdCategory` arrivati senza ELI: un HVD usciva dichiarato come dataset ordinario. Ora, se il dataset ha una categoria HVD, si aggiunge il Regolamento di esecuzione (UE) 2023/138; DGA (Reg. 2022/868) e Direttiva 2019/1024 restano per gli altri casi.
- Per i dataset HVD l'ELI 2023/138 viene aggiunto anche alle distribuzioni che non lo hanno, come richiede la shape HVD. Si aggiunge solo dove manca e solo in serializzazione: il database non cambia e i valori dichiarati dalla fonte restano.

## `2026-10-24` — distribuzioni: `dct:rights` come `dct:RightsStatement`
- Il campo `rights` della risorsa veniva scritto nel catalogo con `URIRefOrLiteral`: un testo (per esempio arrivato da un harvest, dove si conserva solo l'`rdfs:label` del `dct:RightsStatement` di origine) usciva come letterale, che il profilo EDP L1 segnala come violazione (`dct:rights` deve essere URI o nodo). Ora si usa `_add_statement_to_graph`, come per `dct:accessRights` del dataset e come in ckanext-dcat 2.x: il testo diventa `[ a dct:RightsStatement ; rdfs:label "..." ]`, l'URI resta URI. Caso emerso con il catalogo di Cruscotto Italia; le altre distribuzioni hanno già l'URI `access-right/PUBLIC`.

## `2026-10-24` — harvest: ordine dei job creati da `job-all`
- `ckan harvester job-all` crea i job seguendo la data di creazione delle sorgenti, dalla più recente: i job partono nella coda gather in quell'ordine e non c'era modo di cambiarlo. Nuova opzione `ckan.harvest.job_all_order` (variabile `CKAN__HARVEST__JOB_ALL_ORDER`): `created_desc` (default, comportamento invariato), `created_asc`, `title_asc` (alfabetico per titolo, senza distinzione tra maiuscole e minuscole), `title_desc`.
- Cambia solo l'ordine di creazione dei job di `job-all` (`harvest_job_create_all`): `harvest_source_list` e le API restano identiche, e le date di creazione delle sorgenti non vengono toccate. Con più worker gather/fetch in parallelo è garantito l'ordine di partenza, non quello di completamento.

## `2026-10-24` — validatore: descrizioni dei profili EDP raccomandate e DCAT-AP_IT
- «EDP · raccomandate» riguarda solo le raccomandate di DCAT-AP europeo (livello 2 di data.europa.eu); le raccomandate del profilo italiano (per esempio sottotema e descrizione della distribuzione) sono avvisi del profilo DCAT-AP_IT. Le due descrizioni ora lo dicono, perché con «EDP · raccomandate» spento gli avvisi «raccomandato» di DCAT-AP_IT sembravano un errore.

## `2026-10-24` — validatore e report: messaggi EDP con l'entità e il nome della proprietà
- Le regole EDP (piveau) non hanno messaggi propri e molte proprietà sono controllate su più entità (`dct:title` su catalogo, dataset, distribuzione, servizio...; `dct:license` su catalogo e distribuzione). Le righe si fondevano e non dicevano a cosa si riferivano: ora il messaggio comincia con l'entità ricavata dalla `sh:targetClass` della regola («Catalogo:», «Dataset:», «Distribuzione:», «Soggetto:», «Luogo:»...), e righe di entità diverse restano separate.
- Le proprietà mancanti indicano il nome in italiano: «Catalogo: proprietà raccomandata assente (licenza)», «Soggetto: proprietà raccomandata assente (tipo di soggetto, vocabolario ADMS publisher type, es. LocalAuthority)».
- Vale per il validatore web (EDP L1 e raccomandate) e per il report settimanale (EDP L1).

## `2026-10-24` — validatore: avviso sul catalogo federato spiegato
- La regola raccomandata EDP `:Catalog_Shape2` (un `sh:or` senza proprietà: ogni catalogo deve elencare direttamente almeno un `dcat:dataset` o un `dcat:service`) compariva come «Il valore non rispetta nessuna delle forme ammesse», senza proprietà. Ora indica `dcat:dataset / dcat:service` e spiega il caso.
- Se il catalogo ha sottocataloghi (`dct:hasPart`), come il catalogo radice di un portale regionale federato, la riga è un «Avviso atteso» («Catalogo federato») con una nota: è la struttura prevista da DCAT-AP_IT e non richiede correzioni.
- Gli altri `sh:or` delle regole EDP riportano il nome della regola.

## `2026-10-24` — modifiche al core di CKAN come patch, Solr 9.10
- Le modifiche al core di CKAN che sostituivano interi file (`model_dictize.py`, `ckan/lib/base.py`, `logic/validators.py`, `snippets/language_selector.html`) sono ora patch in `ckan/patches/ckan/` (02-05). Verificato che le copie erano basate sulla 2.10.11 e non annullavano correzioni di sicurezza; con le patch, se una versione futura di CKAN cambia quei file la build si ferma invece di sovrascriverli in silenzio. Il risultato e' identico byte per byte.
- Il ciclo che applica le patch ora interrompe la build se una patch non si applica (prima proseguiva).
- `solr/Dockerfile`: base `solr:9.10.1` ufficiale al posto di `ckan/ckan-solr:2.10-solr9`, con gli stessi passi; rimossi i moduli opzionali non usati da CKAN (Tika, OpenNLP, Kafka, Hadoop...) e `prometheus-exporter`. Indice compatibile: i volumi `solr_data` esistenti non vanno ricreati.

## `2026-10-24` — README: sicurezza e aggiornamenti
- Nuova sezione «Sicurezza e aggiornamenti»: fine del supporto della serie CKAN 2.10, aggiornamento periodico delle immagini (`docker compose build --pull`), esposizione del solo NGINX, gestione dei segreti e permessi del `.env`.
- Avviso di fine supporto in testa al README; tabella della configurazione con i segreti generati al primo avvio.

## `2026-10-23` — aggiornamenti di sicurezza delle immagini
- Immagine CKAN: `apt-get upgrade` in fase di build (perl, expat, pcre2, gnutls, libpq, Python 3.11 di sistema) e rimozione degli header del kernel Linux lasciati da `ckan/ckan-base:2.10.11` (`linux-headers`, `linux-kbuild`, `linux-compiler`): nel container il kernel e' quello dell'host, ma contavano oltre 1600 segnalazioni. Resta `linux-libc-dev`, richiesto da `libc6-dev` (le sue segnalazioni riguardano il kernel e non hanno effetto nel container).
- Librerie Python portate alle versioni corrette: `certifi>=2026.10.19`, `PyJWT>=2.14.0`, `urllib3>=2.8.0` (compatibile con requests 2.32 su Python 3.10), `sqlparse>=0.5.5`.
- Solr, NGINX e PostgreSQL: aggiornamenti dei pacchetti di sistema in fase di build (`apt-get upgrade` / `apk upgrade`). Per prenderli serve `docker compose build --pull`.
- **Segreti**: `.env.example` non contiene piu' `CHANGE_ME`. Con le righe commentate, `beaker.session.secret` e i segreti JWT vengono generati al primo avvio e conservati nel volume `ckan_storage` (nuovo entrypoint `ckan/setup/ckan-ita-entrypoint.sh`). **Istanze esistenti con `CHANGE_ME` nel `.env`**: chiunque conosca il valore puo' fabbricare cookie di sessione validi. Sostituire i valori con segreti casuali (o commentare le righe); dopo il riavvio gli utenti rifanno il login e i token API vanno rigenerati.

## `2026-10-23` — attribuzione del footer configurabile
- Il testo «rebuilt by …» del footer si imposta con `CKANEXT__DCATAPIT__FOOTER_REBUILT_BY`; vuoto (default) = `AgID`. Prima era fisso «rebuilt by Piersoft for AgID».

## `2026-10-23` — CSS accessibile predefinito
- Il tema accessibile (WCAG 2.1 AA) è ora predefinito: `css.example` si sposta in `ckan/css.example`, viene copiato nell'immagine e all'avvio lo script `docker-entrypoint.d/05_custom_css.sh` lo imposta come «Custom CSS» (chiave `ckan.site_custom_css`) se l'admin non ne ha uno proprio. Alle versioni successive viene aggiornato finché l'admin non lo modifica; un CSS modificato dall'admin non viene mai sovrascritto.
- Variabili `CKAN_CUSTOM_CSS_DEFAULT` (default `true`; `false` disattiva) e `CKAN_CUSTOM_CSS_FORCE` (`true` sovrascrive col predefinito al prossimo avvio).
- Il logo CKAN del footer usa un URL assoluto (`/base/images/ckan_logo_col.png`): con quello relativo, nel CSS inserito nella pagina, l'immagine non si caricava nelle pagine annidate (es. pagina risorsa).

## `2026-10-23` — etichetta DGA sui dataset ad accesso limitato
- I dataset con `dct:accessRights` RESTRICTED (dati ad accesso limitato ai sensi del Regolamento UE 2022/868, Data Governance Act) mostrano un'etichetta **DGA** accanto al titolo, nei risultati di ricerca e nella pagina del dataset. L'etichetta porta alla ricerca filtrata sui soli dataset ad accesso limitato.
- Helper `dcatapit_is_restricted` e `dcatapit_restricted_search_url`, snippet `snippets/dcatapit_dga_badge.html`; override dei blocchi `heading_meta` (`snippets/package_item.html`) e `page_heading` (`package/read.html`). Stile in `css.example` (contrasto 8.9:1).

## `2026-10-23` — accessibilità WCAG 2.1 AA dei template
- **Traduzioni**: il catalogo italiano di `ckanext-dcatapit` aggiunge le stringhe del core rimaste vuote (skip link «Salta al contenuto principale», ricerca, «Apri o chiudi il menu di navigazione», etichette `aria-label`) e corregge «Linguaggio» in «Lingua» e «Data e Risorse» in «Dati e risorse». Le traduzioni delle estensioni sono unite dopo quelle del core e le sovrascrivono.
- **Homepage**: `h1` con il titolo del sito quando c'è il testo introduttivo; titoli di gruppi e organizzazioni in evidenza h2 e dataset h3 (prima h3 con dentro h2); immagini decorative fuori dal tab; tolta la «sezione in evidenza» d'esempio con immagine segnaposto e link a `#`.
- **Paginazione** (`patches/ckan/01_pagination_accessibilita.patch`, applicata al core in fase di build): `<nav>` con etichetta, frecce con testo per i lettori di schermo, `aria-current` sulla pagina corrente, puntini non più link.
- **Filtri di ricerca**: l'etichetta dice nome completo e numero di dataset; filtro attivo annunciato come tale.
- **Risorse**: «Esplora» è un `<button>` con id univoco (prima `dropdownExplorer` ripetuto); l'etichetta del link dice nome e formato della risorsa.
- **Footer**: link «Dichiarazione di accessibilità» se è impostato `CKANEXT__DCATAPIT__ACCESSIBILITY_STATEMENT_URL`.

## `2026-10-23` — `css.example`: revisione accessibilità WCAG 2.1 AA
- Focus visibile anche nell'header: l'anello blu sulla barra blu era quasi invisibile (1.3:1), ora è bianco (4.6:1). Stile visibile al focus per lo skip link nativo di CKAN (`.visually-hidden-focusable`); la vecchia classe `.skip-link` non era usata dal template.
- Hover e voce attiva del menu desktop: contrasto da 3.6:1 a 9.3:1, con sottolineatura come indicatore non solo cromatico.
- Pulsanti in hover/focus con bordo, per restare riconoscibili quando diventano bianchi su bianco.
- Link del footer sottolineati: blu del link e blu del testo differivano solo per colore (1.9:1).
- Campi dei form alti almeno 38px e testo a 1rem (era 0.7em); bordo dei campi a 4.7:1.
- Separatore per lettori di schermo tra nome e formato della risorsa (prima veniva letto «datiCSVCSV»).
- Rientro ripristinato per le liste nelle descrizioni dei dataset; il sottotitolo dell'header va a capo su mobile; rispetto di `prefers-reduced-motion`.
- Pulizia: rimosso il blocco footer duplicato e le regole di colore dei link in conflitto; corretti i rapporti di contrasto nei commenti; l'immagine di sfondo della homepage è ora un esempio commentato; tolto il titolo d'esempio dell'ente aggiunto via CSS (resta il sottotitolo).
- In fondo al file l'elenco dei punti che richiedono modifiche ai template o alle traduzioni (h1 in homepage, paginazione, facet troncati, stringhe in inglese, dichiarazione di accessibilità).

## `2026-10-23` — validatore: nota sull'«Avviso atteso» dello stato della distribuzione
- Aprendo la riga «Avviso atteso» (regola piveau `StatusRestrictionADMS`) una nota spiega che le regole di data.europa.eu contengono due vincoli incompatibili sullo stato: il profilo level1 chiede il vocabolario ADMS (`deprecateduris.ttl`), mentre `mdr-vocabularies.shape.ttl` e DCAT-AP 3 prevedono distribution-status. Link alle segnalazioni [piveau #124](https://gitlab.com/piveau/community/issues/-/work_items/124) e [SEMICeu/DCAT-AP#490](https://github.com/SEMICeu/DCAT-AP/issues/490).

## `2026-10-22` — manuale del validatore impaginato sul modello AgID
- `tools/docs/Manuale_Validatore_DCAT-AP_IT.pdf` ora usa l'impaginazione dei documenti AgID: copertina, licenza CC BY 4.0, frontespizio, scheda del documento (autore, riferimenti normativi, stato, scopo, campo di applicazione), indice e piè di pagina con il capitolo corrente. Contenuto invariato (versione 1.1), sempre in bozza con filigrana «BOZZA».

## `2026-10-22` — manuale del validatore in PDF (bozza)
- Nuovo `tools/docs/Manuale_Validatore_DCAT-AP_IT.pdf` (versione 1.1, bozza in attesa di approvazione, con filigrana «BOZZA» in copertina): uso del validatore web, lettura dei risultati, significato e correzione di ogni segnalazione per profilo (EDP, DCAT-AP_IT, Vocabolari, HVD, Indicazioni AgID), report CSV/JSON, messaggi di errore e uso da riga di comando di `tools/validate_edp_shacl.py`.

## `2026-10-22` — validatore: «raccomandata» e «obbligatoria» secondo la gravita'; parole chiave tra le indicazioni AgID
- Le regole piveau usano lo stesso vincolo (`sh:minCount`) per le proprieta' obbligatorie (Violation) e per quelle raccomandate (Warning, profilo «EDP · raccomandate»). Il messaggio tradotto diceva sempre «Proprieta' obbligatoria assente»; ora dice «Proprieta' raccomandata assente» quando la gravita' e' Warning. Vale per il validatore web e il report settimanale.
- Nuova indicazione AgID (Info): dataset senza parole chiave (`dcat:keyword`), richieste per l'harvesting su dati.gov.it e valutate dall'MQA.

## `2026-10-21` — servizi dati: proprieta' dei criteri MQA
- Il servizio (`dcat:DataService`) conserva all'harvest e scrive nel catalogo anche le proprieta' valutate dall'MQA di data.europa.eu sui servizi: `keyword` (`dcat:keyword`), `theme` (`dcat:theme`), `landing_page` (`dcat:landingPage`, tipizzata `foaf:Document`), `format` (`dct:format`), `conforms_to` (`dct:conformsTo`) e `publisher` (`dct:publisher`: URI, oppure `{"uri", "name", "identifier"}`). Prima andavano perse, anche quando la fonte le dichiarava.

## `2026-10-21` — servizi dati HVD: categoria, ELI, documentazione e punto di contatto
- Il campo `access_services` delle risorse accetta quattro nuove chiavi, scritte nel catalogo sul `dcat:DataService` e rilette all'harvest:
  - `hvd_category`: lista di URI delle categorie HVD (`dcatap:hvdCategory`);
  - `applicable_legislation`: lista di URI (`dcatap:applicableLegislation`). Se c'e' una categoria HVD e manca, si aggiunge l'ELI 2023/138;
  - `page`: lista di URL della documentazione (`foaf:page`, tipizzati `foaf:Document`);
  - `contact_point`: oggetto o lista di oggetti `{"name", "email", "uri"}` (`dcat:contactPoint`, `vcard:Organization` con `vcard:fn` e `vcard:hasEmail`). Scritto una volta sola anche quando il profilo europeo gira due volte.
- Sono le proprieta' obbligatorie per i servizi HVD (Reg. UE 2023/138, DCAT-AP HVD) che prima non si potevano esprimere.

## `2026-10-21` — indicazione AgID: prefisso dell'editore invece che del titolare
- Quando il prefisso dell'identificativo del dataset non e' il codice IPA del titolare ma quello dell'editore (`dct:publisher`), l'indicazione ha un messaggio proprio: «il prefisso e' il codice IPA dell'editore, non quello del titolare: l'identificativo va costruito con il codice IPA del titolare», con i due codici nel valore. Caso tipico: un comune che pubblica nel proprio catalogo dataset di cui e' titolare una societa' partecipata. Resta un'indicazione (Info) e la regola resta sul titolare.

## `2026-10-21` — report settimanale: aggiornamento di singole PA nel report pubblicato
- Nuova opzione `--aggiorna`, da usare con `--org`: rifa solo quelle PA dentro il report gia' pubblicato in `--out`. Sostituisce le loro cartelle e le loro righe in `riepilogo.csv` e rigenera `index.html` con tutte le altre PA invariate. L'intestazione conserva data, durata e nota IndicePA dell'ultima esecuzione completa, con l'aggiunta «aggiornato il …» e l'elenco delle PA rifatte.
- Senza `--aggiorna`, `--org` continua a scrivere un report con le sole PA indicate, adatto alle prove in una cartella a parte.

## `2026-10-21` — report settimanale: secondo tentativo con l'user agent dell'harvester sui 403
- Alcuni server rispondono 403 a chi si presenta come browser senza esserlo (es. il catalogo della Regione FVG: 403 con l'user agent di Chrome, 200 con curl o con l'user agent dell'harvester di dati.gov.it). Su un 403 lo script riprova una volta con `dati.gov.it-harvester/1.0` e, se passa, usa quello per tutte le richieste successive a quel server. Gli altri server restano con l'user agent da browser, che serve per il WAF di dati.gov.it e per IndicePA.

## `2026-10-21` — dcatapit: distribuzione non piu' sdoppiata quando manca l'URI originale
- Se una risorsa harvestata non conserva il proprio URI, l'indirizzo della distribuzione si costruisce come ripiego. Il profilo europeo (`euro_dcat_ap.py`) e il profilo dcatapit applicano pero' due elenchi diversi di sostituzioni di dominio per titolare (es. il Comune di Lecce, `c_e506`, solo nel primo). Il risultato erano due nodi: quello collegato al dataset senza formato, licenza e titolo, e un secondo nodo con quei dati ma non collegato. Il validatore segnalava formato e licenza mancanti.
- Ora il profilo dcatapit, se il proprio indirizzo non e' tra le distribuzioni del dataset, usa il nodo gia' collegato con lo stesso id di risorsa.
- Nello stack 2.12 il problema non c'e': le sostituzioni per ente sono gia' state tolte.

## `2026-10-21` — validatore web: errori in cima e avviso ADMS atteso
- Gli errori di download o lettura (es. CORS, file troppo grande, indirizzo non valido) compaiono anche in un riquadro in cima alla pagina, con il pulsante «Chiudi», e la pagina vi scorre: «Scarica e valida» sta in fondo al pannello e la sola riga di stato poteva passare inosservata.
- L'avviso della regola piveau `StatusRestrictionADMS` resta un Warning, ma si mostra con il badge blu «Avviso atteso» e il titolo «Avviso in fase di verifica con il portale europeo», finche' data.europa.eu non corregge la regola (SEMICeu/DCAT-AP#490).

## `2026-10-21` — validatore: dataset con piu' titolari (DCAT 3)
- DCAT-AP_IT: `dct:rightsHolder` del dataset ora e' 1..N, come previsto con DCAT 3 (dataset aggregati con piu' enti titolari). Prima la regola ne ammetteva uno solo e segnalava una violazione per ogni dataset con piu' titolari.
- Indicazione AgID sul prefisso dell'identificativo: con piu' titolari basta che il prefisso coincida con il codice IPA di uno di loro (prima si guardava solo il primo letto).

## `2026-10-21` — dcatapit: il vocabolario licenze non viene piu' alterato dall'harvest
- Nella lettura della licenza (parse della distribuzione) il codice modificava `document_uri` e `uri` della riga del vocabolario licenze restituita da `get_license_from_dcat()`. Quella riga e' un oggetto SQLAlchemy della sessione: al commit dell'harvest la modifica restava nel database e valeva da quel momento per tutti i dataset con quella licenza. Esempi visti: su dati.puglia.it CC BY-SA esce come `http://creativecommons.org/licenses/by/4.0/` (con tipo e nomi BY-SA); su dati.gov.it lo stesso indirizzo descrive insieme CC BY e IODL 1.0. Il ramo DGA poteva trasformare in OtherRestrictiveClauses la licenza di tutti i dataset.
- Ora le sostituzioni si fanno su variabili locali (`lic_uri`, `doc_uri`); il risultato per il singolo dataset non cambia.
- **Da fare una volta su ogni istanza gia' in esercizio**, per ripulire il vocabolario: `ckan dcatapit load --filename <ckanext-dcatapit>/vocabularies/licences.rdf` (svuota e ricarica le licenze; le risorse conservano la loro licenza, salvata come URI). Il catalogo esposto si corregge subito, senza nuovo harvest.

## `2026-10-21` — validazione di tutto il catalogo
- Validatore web, scheda CKAN: nuova opzione «Tutte le pagine del catalogo». Le pagine del `catalog.ttl` (100 dataset ciascuna) si scaricano e si validano una dopo l'altra seguendo `hydra:lastPage`/`hydra:nextPage`, con l'avanzamento a schermo e il bottone «Interrompi»; il report e le esportazioni JSON/CSV le uniscono. I codici IPA si chiedono a IndicePA una volta sola per tutto il catalogo.
- `validate_edp_shacl.py`: `--pages tutte` (o `all`) legge il numero di pagine dall'`hydra:lastPage` della prima.
- In entrambi, ogni pagina resta validata da sola, come fa data.europa.eu; si conta una volta sola la segnalazione identica ripetuta in ogni pagina su una risorsa con IRI (es. `dct:language` del catalogo radice). Anche il conteggio dei codici IPA verificati non si somma piu' pagina per pagina. Su dati.comune.lecce.it (5 pagine): da 24 a 16 violazioni, 13 ripetizioni fuse, 1 codice IPA invece di 5.

## `2026-10-20` — script cron senza percorsi del server
- `run_validazione.sh` non contiene piu' percorsi di installazione: cartella di uscita (`OUT`, obbligatoria) e indirizzo pubblico del report (`URL`) si leggono da `run_validazione.conf` nella cartella dello script, escluso dalla repo. Senza `OUT` lo script si ferma con un messaggio.

## `2026-10-20` — IRI relativi mostrati come scritti nel catalogo
- Un IRI relativo nel catalogo (es. `vcard:hasEmail <opendatamilano@comune.milano.it>`, senza `mailto:`) veniva completato con la cartella di chi esegue lo script: nel report compariva `file:///home/.../opendatamilano@comune.milano.it`, un percorso del server che non c'entra con l'ente. Ora i dati si leggono con una base fittizia (`https://iri-relativo.invalid/`) e il valore si mostra com'e' scritto, con la nota "(IRI relativo: manca lo schema, es. mailto: o https://)".
- Vale per il validatore web, `validate_edp_shacl.py` e il report settimanale.

## `2026-10-20` — indicazioni AgID: temi e formati segnaposto
- Nuove indicazioni (Info, fuori dalle regole DCAT) nel profilo AgID, contate nel riepilogo:
  - tema `OP_DATPRO` («dati provvisori»): e' valido nel vocabolario data-theme ma e' il valore che CKAN/dcatapit assegnano quando il tema manca;
  - formato `OP_DATPRO`: segnaposto al posto del formato reale;
  - formato `ARC` (archivio dell'Internet Archive): quasi sempre scelto per errore, di solito al posto di ZIP o di un formato geografico.
- Valgono nel validatore web, in `validate_edp_shacl.py` e nel report settimanale.

## `2026-10-20` — validatore: punto ammesso nell'identificativo del dataset
- L'indicazione AgID sull'identificativo `codiceIPA:identificativo` ora accetta anche il punto dopo i due punti (es. `c_e506:scuole.2026`): CKAN e dcatapit non limitano i caratteri dell'identificativo (lo richiedono solo non vuoto e unico). Restano esclusi spazi, accenti, barre e altri caratteri; il codice IPA prima dei due punti resta lettere, cifre e `_`.

## `2026-10-20` — report settimanale: limite di richieste per server
- Nella seconda esecuzione completa 10 comuni su opendata.maggioli.cloud risultavano non validabili per HTTP 503: sullo stesso fornitore ci sono oltre 100 harvest source e le richieste in parallelo lo sovraccaricavano. Ora si fanno al massimo 2 richieste alla volta per server, e sugli errori 429/5xx si riprova dopo 30 e 90 secondi.
- Le PA elaborate in parallelo passano da 4 a 6, cosi' i server diversi continuano a lavorare in contemporanea. Durata attesa dell'esecuzione completa: circa un'ora.

## `2026-10-20` — report settimanale: PA con piu' sorgenti e cataloghi lenti
- Prima esecuzione completa: 406 PA in 40 minuti, 12 cataloghi non validabili. Due casi erano dovuti allo script:
  - **cataloghi lenti**: Comune di Matera ed Emilia-Romagna rispondono in 60-105 secondi, oltre il limite di 90. Il timeout per lo scaricamento del catalogo sale a 240 secondi;
  - **PA con piu' harvest source**: Ministero della Salute e Regione Lombardia hanno due sorgenti; se la prima falliva, la PA risultava non validabile anche se la seconda funziona. Ora l'errore resta sulla singola sorgente, la PA si valida con quelle raggiungibili e il report riporta una nota ("1 sorgente su 2 non validabile"). Una PA conta tra i "non validabili" solo se nessuna sorgente e' validabile.
- Nel report della PA ogni endpoint mostra il proprio errore; nella pagina generale la colonna si chiama «Errore / note».

## `2026-10-20` — report settimanale: log senza traceback di rdflib
- Per ogni letterale non valido nei cataloghi (per esempio una `xsd:date` scritta `20/10/2026`) rdflib scriveva nel log un traceback di parecchie righe. Non e' un errore dello script: il valore viene comunque segnalato dalla validazione. Ora i messaggi di rdflib sotto il livello ERROR non compaiono piu'.

## `2026-10-20` — report settimanale di validazione per PA
- Nuovo `tools/report_settimanale.py`: per ogni organizzazione di dati.gov.it con dataset valida il catalogo sorgente (pagina 1, o un campione di 6 pagine distribuite oltre 2.000 dataset) oppure, per le PA senza sorgente DCAT-RDF, il catalogo esposto da dati.gov.it per l'organizzazione. Profili: EDP, DCAT-AP_IT, Vocabolari, HVD, Indicazioni AgID con verifica su IndicePA.
- Uscita: `index.html` generale, `riepilogo.csv` (una riga per PA) e, per ogni PA, la cartella `<slug>/` con `index.html` e `<slug>.csv`. Ogni report riporta anche la raggiungibilita' dell'endpoint del catalogo e di tre risorse a campione (HTTP 200 a HEAD).
- Riepilogo opzionale su Telegram (`--telegram`), solo con la libreria standard.
- `tools/build_report_pyz.sh` produce `report_settimanale.pyz`, un unico file con script, regole e librerie (rdflib, pyshacl e dipendenze in puro Python) eseguibile con Python 3.9+ senza installare nulla. Provato con Python 3.9 e 3.13.
- `tools/script_validazione/run_validazione.sh`: avvio da cron, con sostituzione atomica della cartella del report.
- Prova su 10 PA (Maggioli, Regione Toscana, Regione Puglia, Regione Lazio con sorgente CKAN, MEF con sorgente SPARQL, ACI con sorgente JSON, PA senza harvest source): circa 2 minuti; il report di Regione Toscana con 600 dataset pesa 190 KB (HTML) e 1,3 MB (CSV).

## `2026-10-20` — validatore: filtro per profilo dopo una nuova validazione
- Se si filtrava l'elenco su un profilo (clic sul suo riquadro) e poi lo si deselezionava e si validava di nuovo, l'elenco restava vuoto senza un riquadro su cui ricliccare. Ora il filtro torna su tutti i profili quando quello filtrato non e' piu' selezionato.

## `2026-10-20` — validatore: nota della scheda CKAN
- La nota sotto «Scarica e valida» diceva che dati.gov.it non permette la lettura da altre pagine: non e' piu' vero. Ora spiega in generale che serve il CORS e cosa fare se manca.

## `2026-10-20` — validatore: codice IPA confrontato con maiuscole e minuscole
- Il confronto con IndicePA non distingueva maiuscole e minuscole, quindi `unito` passava anche se in IndicePA il codice dell'Universita' di Torino e' `UNITO`. Ora il codice deve essere scritto esattamente come in IndicePA; se differisce solo per le maiuscole l'indicazione dice quale e' quello giusto: `"unito" — maiuscole/minuscole diverse da IndicePA: il codice e' UNITO`. Gli altri casi riportano il motivo (unita' organizzativa, codice fiscale, "nessun ente con questo codice").
- Anche il controllo "prefisso dell'identificativo uguale al codice IPA del titolare" ora e' esatto: `unito:dataset` con titolare `UNITO` viene segnalato.
- Su dati.gov.it oggi 21 codici di titolari (444 dataset) differiscono da IndicePA solo per le maiuscole, per esempio `R_SARDEG` (in IndicePA `r_sardeg`), `istat` (`ISTAT`), `pcm` (`PCM`), `avepa` (`AVEPA`).
- Stessa modifica nello script (`validate_edp_shacl.py --profile agid`).

## `2026-10-20` — validatore: codice IPA del titolare verificato su IndicePA
- Nuova indicazione AgID: il codice IPA del titolare (`dct:rightsHolder/dct:identifier`) deve esistere nell'elenco degli enti di IndicePA. Se non c'e': "Il codice IPA del titolare non e' allineato a IndicePA".
- Fonte: dataset "enti" di `https://indicepa.gov.it/ipa-dati` (CKAN, API `datastore_search_sql`, CORS aperto), confronto senza distinguere maiuscole e minuscole. Il dataset "amministrazioni" non si usa: e' nel formato precedente al 31 marzo 2021, il suo datastore e' vuoto e IndicePA stesso consiglia "enti".
- Quando il codice non e' di un ente, la segnalazione dice cosa e' e quale codice usare:
  - codice di un'unita' organizzativa (dataset "unita-organizzative"): `"B25CX1" — e' il codice dell'unita' organizzativa «Lavori Pubblici e Patrimonio» dell'ente c_g480: usare c_g480`;
  - codice fiscale di un ente: `"00514490010" — e' il codice fiscale di «Comune di Torino»: usare il codice IPA c_l219`.
- A IndicePA si inviano solo i codici, a blocchi di 150, e solo quelli gia' nel formato del codice IPA (lettere, cifre e `_`), quindi la query non puo' contenere altro. Se IndicePA non risponde, la verifica viene saltata e il riepilogo lo dice ("IndicePA non raggiungibile"); altrimenti riporta quanti codici sono stati verificati e quanti non trovati.
- Nello script: stessa verifica nel profilo `agid`, con `--no-ipa` per saltarla. Nel workflow delle Pages il test gira senza rete (`IPA=0`).
- Su dati.gov.it oggi: 1.691 codici distinti in `holder_identifier`; 376 fuori formato (per esempio "Comune di Treviso"), 43 nel formato giusto ma assenti da IndicePA (2.645 dataset), tra cui codici di unita' organizzative e codici fiscali.
- Nota: IndicePA risponde 500 alle richieste con User-Agent `HeadlessChrome`; dai browser normali la verifica funziona.

## `2026-10-20` — validatore: formati e media type sugli elenchi di data.europa.eu
- Finora `dct:format` e `dcat:mediaType` erano controllati solo nella forma dell'URI: `file-type/CSVX` o `media-types/text/comma-separated` passavano. Ora il valore deve essere una voce esistente dei vocabolari usati dall'MQA:
  - **formato**: vocabolario EU `file-type` (233 voci), confronto sull'URI esatto; fuori elenco e' una violazione, come prima;
  - **media type**: registro IANA (2.209 voci), confronto su `tipo/sottotipo` senza distinguere `http`/`https`, `www` e maiuscole; fuori elenco e' un avviso, come prima.
- Gli elenchi stanno in `tools/shapes/vocabolari-elenchi.ttl`, generato dal nuovo `tools/aggiorna_vocabolari.py` dalle API `https://data.europa.eu/api/hub/search/vocabularies/{file-type,iana-media-types}` (`--base https://ppe.data.europa.eu` per la pre-produzione). Lo script si lancia a mano; dopo va ricostruita la pagina web (`npm run build`). Il file riporta la data di aggiornamento, che compare anche nel messaggio della segnalazione. Se la risposta delle API e' incompleta o anomala il file non viene toccato.
- Lo usano il validatore web (la pagina cresce di circa 70 KB) e `validate_edp_shacl.py --profile vocabolari`, con lo stesso esito. Su una pagina di dati.puglia.it e una di dati.gov.it tutti i valori sono gia' negli elenchi.
- Nello script il percorso `dcat#mediaType` ora esce come `dcat:mediaType`.

## `2026-10-19` — validatore: le regole AgID diventano indicazioni
- Le regole operative AgID non sono regole DCAT, quindi non devono rendere un catalogo "Non conforme". Tutte le segnalazioni del profilo (formato e prefisso dell'identificativo, codice IPA del titolare, email PEC) ora hanno gravita' `sh:Info`, mostrata come **Indicazione** in viola, distinta da violazioni (rosso) e avvisi (giallo). Il profilo si chiama "Indicazioni AgID".
- Nella pagina: filtro "Indicazioni AgID" attivo per impostazione predefinita, riepilogo del profilo con il numero di indicazioni, conteggio accanto all'esito. Nello script le segnalazioni escono come `[Info]` e non cambiano l'esito ne' il codice di uscita.
- Il riquadro "Prima dell'harvesting", ora dello stesso viola, termina con "I dati aperti devono essere accessibili e interoperabili."; stessa frase nella nota dello script.

## `2026-10-19` — validatore: regole operative AgID per l'harvesting
- Nuovo profilo `agid` ("Regole operative AgID"), nel validatore web e in `tools/validate_edp_shacl.py` (`--profile agid`, compreso in `tutti` ma non in `it`). Sono criteri di gestione di dati.gov.it, non regole DCAT-AP o DCAT-AP_IT:
  - **identificativo del dataset** nel formato `codiceIPA:identificativo`, con solo lettere, cifre, `-` e `_` (violazione);
  - **prefisso uguale al codice IPA del titolare** (`dct:rightsHolder/dct:identifier`): `r_puglia:scuole` con titolare `c_x` e' una violazione. Non e' esprimibile in SHACL Core, quindi e' un controllo in codice (`agidChecks` in `engine.js`, `agid_checks` nello script), con la stessa logica nei due strumenti;
  - **codice IPA del titolare** senza due punti, spazi o altri caratteri (violazione);
  - **email dell'editore del catalogo e dei sottocataloghi** ordinaria e non PEC (avviso). Riconoscimento euristico: `pec` come parte separata dell'indirizzo, `cert.`, `postacert`, gestori PEC noti (`legalmail`, `arubapec`, `postecert`, `sicurezzapostale`...). Non scatta su indirizzi come `comune.specchia.le.it` o `comune.certaldo.fi.it`.
- Nella pagina un riquadro ricorda di verificare che l'endpoint del catalogo e, a campione, le risorse rispondano `200` a `HEAD` (`curl -I`), senza WAF o filtri: dal browser non si puo' controllare, e l'esito dipende da chi fa la richiesta. Lo script stampa la stessa nota.
- I percorsi a sequenza (es. `dct:publisher/foaf:mbox`) ora sono mostrati per intero, nel web e nello script; prima comparivano vuoti.
- Nuovo `test/agid.ttl`, controllato anche dal workflow delle Pages. Su una pagina di dati.puglia.it 70 dataset su 100 non rispettano il formato (es. `c-a893-comune-di-bitonto---...`, `ipres:/consumo-del-suolo...`), su una di dati.gov.it 46.

## `2026-10-18` — validatore: versione per iframe con charset UTF-8
- Su dati.gov.it il validatore e' in un `<iframe>` che carica `frammento.html` come file a se'. Il frammento non ha `<meta charset>` (e' pensato per essere incollato dentro una pagina) e il server lo serve come `text/html` senza charset, quindi il browser lo leggeva come windows-1252 e le lettere accentate uscivano come "ProprietÃ ".
- Nuovo `dist/incorporato.html`: documento completo come `index.html` (charset UTF-8, CSP, referrer), senza il titolo `<h1>`. E' la versione da usare dentro un iframe. `frammento.html` resta per l'incolla nel corpo di una pagina.

## `2026-10-17` — `dct:relation` verso un'organizzazione inesistente su dati.gov.it
- Il ripiego di `dct:relation` (metrica MQA `relationAvailability`) scriveva `https://www.dati.gov.it/view-dataset?organization=<org>`, con il dominio di dati.gov.it fisso e il nome dell'organizzazione locale. Due problemi:
  - su qualunque altra istanza il link puntava a dati.gov.it con un'organizzazione che li' non esiste. Esempio: dati.puglia.it esponeva `?organization=asset-puglia`; dati.gov.it lo salvava nell'extra `related_resource` all'harvest e lo ri-esponeva, e su data.europa.eu il dataset di ASSET Puglia rimandava a un'organizzazione inesistente (su dati.gov.it e' sotto `regione-puglia`);
  - su dati.gov.it le organizzazioni sono i cataloghi, anche federati, non i titolari dei dati.
- Correzione in `ckanext-dcat/.../profiles/euro_dcat_ap.py`:
  - i valori `...view-dataset?organization=...` vengono scartati in serializzazione, anche quando arrivano dall'harvest, quindi i dataset gia' in archivio si correggono senza ri-harvest;
  - il ripiego ora punta alla ricerca dei dataset dello stesso titolare (`holder_name`; se manca, il titolo dell'organizzazione). Il formato si sceglie con `CKANEXT__DCAT__RELATION_URL`; vuoto = ricerca CKAN del portale, `{site_url}/dataset/?holder_name=<titolare>`.
- Su dati.gov.it va impostato `CKANEXT__DCAT__RELATION_URL=https://www.dati.gov.it/view-dataset?holder_name={qholder}`, che produce per esempio `https://www.dati.gov.it/view-dataset?holder_name=%22ASSET%20Puglia%22`.
- Il titolare si legge prima dagli extra: nei risultati di `package_search`, che alimentano `catalog.ttl`, `holder_name` di primo livello vale il titolo dell'organizzazione (per il dataset di ASSET: "Regione Puglia" al primo livello, "ASSET Puglia" negli extra).
- Se il dataset ha gia' un `dct:relation` valido proprio, il ripiego non interviene.
- Le istanze che harvestano da portali non ancora aggiornati sono comunque coperte: il valore sbagliato viene scartato in serializzazione.

## `2026-10-17` — validatore: indirizzi non http nel campo URL
- Con un indirizzo come `javascript:...` nel campo URL (o come base CKAN), il controllo rifiutava il download ma il messaggio d'errore conteneva un link "il file" con quell'indirizzo: cliccandolo, il codice veniva eseguito nella pagina. Era sfruttabile solo da chi scrive l'indirizzo da se' (la pagina non legge indirizzi dalla barra del browser), ma non deve succedere.
- Correzione: l'indirizzo viene verificato con il parser URL del browser e sono ammessi solo `http:` e `https:`; per gli altri compare un messaggio senza link. Il link nel messaggio d'errore viene costruito solo da un indirizzo gia' verificato. Stesso controllo sui link mostrati nei risultati.
- Il download da URL si interrompe dopo 2 minuti, cosi' un server che non risponde non lascia la pagina in attesa.
- Provati nel browser: `javascript:`, `data:`, varianti maiuscole/minuscole, una pagina HTML con `<script>` e un Turtle con `<img onerror>` nei valori: nessuno script eseguito, nessun link non http.

## `2026-10-17` — validatore: indicazione di attesa; frammento senza titolo
- Durante il download e la validazione mancava un segnale visibile: lo stato compariva sotto il bottone "Valida", spesso fuori dallo schermo, e l'esito precedente restava in piena vista. Ora:
  - i bottoni "Valida" e "Scarica e valida" mostrano una rotella con "Attendi…" e sono bloccati;
  - in cima ai risultati compare un avviso con la rotella e la fase in corso ("Scarico …", "Leggo il file…", "Valido N triple…"), che resta visibile scorrendo;
  - l'esito precedente viene attenuato finche' il nuovo non e' pronto.
- `dist/frammento.html`, la versione da incorporare in un'altra pagina, non ha piu' il titolo `<h1>`: la pagina che lo ospita (es. Drupal di dati.gov.it) ha gia' il suo. `index.html` lo mantiene.

## `2026-10-17` — validatore: mitigazioni di sicurezza
- La pagina elabora tutto nel browser e non invia nulla a server propri. Restavano alcuni punti da chiudere:
  - **`@context` JSON-LD remoti**: il parser li scaricava, quindi un file poteva far fare al browser richieste verso indirizzi scelti da chi l'aveva scritto. Ora sono rifiutati con un messaggio chiaro; vale solo il contesto scritto nel file, come nel JSON-LD prodotto da CKAN.
  - **Content-Security-Policy** (solo in `index.html`; il frammento eredita quella del sito che lo ospita): niente script, frame, form o plugin esterni; le uniche richieste ammesse sono i font Google e la lettura dei cataloghi. Aggiunto `Referrer-Policy: no-referrer`.
  - **Dimensione massima** di 100 MB per file, testo incollato e URL; la lettura da URL si ferma appena il limite viene superato.
  - **Richieste da URL** solo `http`/`https`, senza cookie e senza referrer.
  - **Report CSV**: i valori che iniziano con `=`, `+`, `-` o `@` sono preceduti da `'`, per evitare che Excel o LibreOffice li eseguano come formule.
  - In caso di errore di lettura il pannello dell'esito precedente viene nascosto, per non mostrare un "Conforme" che si riferisce a un altro file.
- Verificato nel browser: nessun errore CSP, validazione e download dei report funzionanti, nessuna richiesta verso il contesto remoto, un valore `<img onerror=...>` nel catalogo resta testo.

## `2026-10-17` — publisher dei sottocataloghi con valori vuoti
- Il `dct:publisher` dei sottocataloghi usciva con `foaf:mbox ""` e, quando mancavano, con `foaf:homepage <>` e `dct:type <>`: i campi `email`, `url` e `type` vuoti dell'extra `source_catalog_publisher` (o del publisher di ripiego) venivano scritti lo stesso. Il ciclo saltava solo i valori assenti, non le stringhe vuote.
- Correzione in `ckanext-dcat/.../processors.py`, nel ciclo `publisher_sources`: anche i valori vuoti vengono saltati. `foaf:name` non cambia, perche' viene ricavato prima se manca.

## `2026-10-17` — validatore: nodi anonimi con il loro contenitore
- Per i soggetti senza URI (publisher, punti di contatto, checksum...) il validatore mostrava solo l'etichetta interna `_:b…`, da cui non si capiva a quale catalogo o dataset si riferisse la segnalazione. Ora mostra chi li contiene, per esempio `dct:publisher di <https://www.ipres.it/>`, risalendo fino al primo URI. Il report CSV ha la nuova colonna `contenuta_in`.

## `2026-10-16` — landing page dei dataset delle Camere di Commercio verso mistralportal.it
- I dataset con `cci` nell'identificativo del titolare (Camere di Commercio) uscivano con `dcat:landingPage` su `https://www.mistralportal.it/...`. Il portale MISTRAL non esiste piu': il dominio rimanda alla home di MeteoHub (Agenzia ItaliaMeteo), quindi quelle landing page non portano al dataset. Su dati.gov.it erano circa 500 dataset, tra cui quelli della Camera di Commercio di Lecce pubblicati su dati.puglia.it.
- Correzione: tolta la regola in `ckanext-dcatapit/.../dcat/profiles.py`. Questi dataset ora hanno la landing page del portale che li pubblica, come gli altri.
- I dataset harvestati si correggono al successivo harvest del portale di origine.

## `2026-10-16` — lingua dei sottocataloghi harvestati scelta a caso tra quelle della sorgente
- I cataloghi sorgente possono dichiarare piu' lingue: per esempio Crispiano e Copertino dichiarano DEU, ENG, FRA, ITA e il letterale `"it"`. In fase di harvest l'extra `source_catalog_language` ne prendeva una qualsiasi (`_object_value`), quindi i sottocataloghi uscivano con `DEU`, `FRA` o `ENG` invece di `ITA`, e il valore poteva cambiare da un harvest all'altro.
- Correzione in `ckanext-dcat/.../profiles/base.py`, `_extract_catalog_dict`: tra le lingue del catalogo sorgente si sceglie l'italiano (URI `.../language/ITA` o il letterale `it`/`ita`, preferendo l'URI); se non c'e', la prima in ordine alfabetico, cosi' l'esito e' stabile.
- L'extra viene scritto al momento dell'harvest: i sottocataloghi gia' importati si correggono quando i loro dataset vengono harvestati di nuovo.

## `2026-10-16` — sottocataloghi ricavati dal `site` dell'organizzazione senza homepage e lingua
- Quando l'organizzazione ha il campo `site`, i suoi dataset finiscono in un sottocatalogo con quell'URI. Per i dataset caricati direttamente sul portale (non harvestati) mancano gli extra `source_catalog_*`, quindi il sottocatalogo usciva senza `foaf:homepage` e `dct:language` (raccomandate in DCAT-AP_IT e DCAT-AP) e con titolo e descrizione di ripiego "Portale Dati Aperti".
- Correzione in `ckanext-dcat/.../processors.py`, nel ciclo delle proprieta' del sottocatalogo: se l'extra manca e il sottocatalogo viene dal `site`, i valori si prendono dall'organizzazione. Homepage = `site`, lingua = `ITA` (URI del vocabolario EU), titolo e descrizione = quelli dell'organizzazione; se la descrizione e' vuota resta il ripiego di prima. Gli extra, quando ci sono (dataset harvestati), hanno sempre la precedenza.
- Resta invariato `dct:modified`, che senza extra vale ancora `2024-01-01`: il sottocatalogo viene creato una sola volta per pagina e non c'e' un punto semplice dove calcolare la data piu' recente dei suoi dataset.

## `2026-10-16` — `dcatap:availability` con `https://`; regola dei media type nel validatore
- `dcatap:availability` usciva con `https://publications.europa.eu/resource/authority/planned-availability/...`: le authority table EU usano `http://`, quindi il valore non corrispondeva ad alcun concetto del vocabolario. Lo generavano le opzioni del modulo in `ckanext-dcatapit/.../schema.py`, e arriva uguale anche da alcuni cataloghi harvestati.
- Correzione: in `ckanext-dcat/.../profiles/euro_dcat_ap_2.py` il valore viene riportato a `http://` prima di scriverlo nel grafo, cosi' vale anche per i dataset gia' salvati e per quelli harvestati; nel modulo le due opzioni ora hanno il valore `http://`. Un dataset salvato con il vecchio valore, riaperto in modifica, potrebbe non mostrare l'opzione selezionata: nell'RDF esce comunque corretto.
- Validatore: la regola su `dcat:mediaType` chiedeva la sola forma `http://www.iana.org/...`, piu' severa di EDP, che conta come validi anche i media type `https://iana.org/...` emessi da questo stack. Ora accetta `http`/`https`, con o senza `www`, e segnala solo i valori fuori dal registro IANA. Il messaggio sulla disponibilita' indica il caso `https://`.

## `2026-10-16` — `spdx:checksum` doppio sulle distribuzioni
- Con il profilo `dcat_ap_edp_mqa` attivo ogni distribuzione con un hash usciva con due nodi `spdx:checksum` identici: una Violation EDP (`sh:maxCount 1`) per distribuzione. Senza quel profilo il checksum esce una volta sola.
- Causa: `dcat_ap_edp_mqa` eredita da `euro_dcat_ap_2` e richiama `super().graph_from_dataset()`, quindi il codice europeo delle distribuzioni gira due volte. Le triple con URI si fondono da sole nel grafo; il checksum e' un nodo anonimo creato con un `BNode()` nuovo, quindi restava doppio. Su un catalogo di 100 dataset era l'unico nodo anonimo duplicato.
- Correzione in `ckanext-dcat/.../profiles/euro_dcat_ap.py`: il checksum non viene aggiunto se la distribuzione ne ha gia' uno con lo stesso valore. Funziona qualunque sia la catena dei profili.
- Nello stesso blocco: senza `hash_algorithm` l'algoritmo era sempre `sha1`, anche per hash di 32 caratteri (MD5). Ora si ricava dalla lunghezza: 32 MD5, 40 SHA-1, 64 SHA-256. E il controllo su `holder_identifier` non va piu' in errore quando il campo manca.

## `2026-10-16` — validatore: tema `OP_DATPRO` e elenco completo delle segnalazioni
- Il profilo `vocabolari` segnalava come errato il tema `data-theme/OP_DATPRO` (dati provvisori), che invece fa parte del vocabolario EU data-theme e non e' deprecato. I temi ammessi sono 14, non 13: falso positivo corretto in `tools/shapes/vocabolari.ttl`.
- Validatore web: ogni regola mostrava al massimo 5 risorse. Ora ne mostra 10 e si possono aprire le altre a blocchi di 200 o tutte insieme; la ricerca lavora su tutte.

## `2026-10-16` — lingua dei sottocataloghi emessa come testo
- Nei sottocataloghi (`dct:hasPart` del catalogo radice) `dct:language` usciva come stringa: `dct:language "http://publications.europa.eu/resource/authority/language/ITA"`. La shape EDP chiede un URI o un nodo (`sh:nodeKind sh:BlankNodeOrIRI`): una Violation per ogni sottocatalogo, anche su data.europa.eu.
- Causa, in `ckanext-dcat/.../processors.py`: l'extra `source_catalog_language` veniva sempre aggiunto con `Literal`, anche quando contiene gia' l'URI del vocabolario EU. Lo stesso valeva per il valore `ITA` impostato per un catalogo specifico.
- Correzione: nuova funzione `_catalog_language`. Un URI resta URI (con `https://publications.europa.eu/` riportato a `http://`), un codice a 3 lettere diventa `.../language/ITA`, uno a 2 lettere (`it`, `en`, `de`, `fr`, `es`) viene convertito; ogni altro valore resta letterale come prima.
- Trovato con il validatore web su un catalogo comunale: 4 Violation `dct:language`, una per sottocatalogo. Con la lingua emessa come URI lo stesso catalogo non ha piu' Violation sul profilo EDP.

## `2026-10-16` — validazione con i profili italiani e validatore nel browser
- `tools/validate_edp_shacl.py` ha una nuova opzione `--profile`: oltre al profilo EDP (default, invariato) valida con `dcatapit`, `vocabolari` e `hvd`, oppure `it` per i tre insieme e `tutti` per EDP piu' i tre. Le shape italiane stanno in `tools/shapes/`.
- `dcatapit` traduce in SHACL le Linee guida AgID per i cataloghi dati: obbligatorio diventa `Violation`, raccomandato `Warning`. Copre catalogo, dataset, distribuzione, soggetto (titolare, editore, autore), punto di contatto, licenza, periodo, standard e identificativo alternativo. Il catalogo radice puo' elencare sottocataloghi (`dct:hasPart`) invece di dataset.
- `vocabolari` controlla i valori presi dalle authority table EU: i temi sull'elenco chiuso dei 13 `data-theme`, gli altri sul namespace.
- `hvd` applica i requisiti dei dati di elevato valore (Guida operativa AgID v1.0, azione #hvd14, e DCAT-AP HVD 2.2.0) solo alle risorse che dichiarano l'ELI 2023/138 o una `hvdCategory`, alle loro distribuzioni e ai servizi che le servono.
- `--file` accetta anche RDF/XML e JSON-LD. Il riepilogo JSON riporta il profilo di ogni segnalazione.
- Nuovo `tools/validatore-web/`: la stessa validazione in una pagina web che gira tutta nel browser, pubblicata su GitHub Pages dal workflow `validatore-pages.yml`. Include le shape EDP (Apache 2.0) per non dipendere da `gitlab.com`.
- Verificato su tre pagine di `catalog.ttl` (Turtle e RDF/XML) e su un file di prova costruito per far scattare ogni regola: pagina e script danno gli stessi conteggi per profilo e gravita'; sul profilo EDP coincidono con la validazione precedente regola per regola.
- Nella libreria JS di validazione va disattivato `maxNodeChecks`: con il valore predefinito, dopo 50 controlli dello stesso valore (es. lo status `COMPLETED` ripetuto su ogni distribuzione) il nodo veniva considerato conforme e le segnalazioni successive andavano perse.
- Cosa emerge gia' su una pagina di `catalog.ttl`: distribuzioni di dataset HVD senza l'ELI 2023/138, un servizio dati che serve dataset HVD senza alcuna proprieta' HVD, autori ed editori con `dct:identifier` o `foaf:name` vuoti, `dcat:mediaType` nella forma `https://iana.org/...` invece di `http://www.iana.org/...`.
- README: corretto il default di `--dcatap`, che e' `3.0.0` e non `3.0.1`.

## `2026-10-13` — licenze harvestate trasformate in CC BY 4.0
- Su ogni dataset harvestato la licenza finiva in CC BY 4.0 anche quando il catalogo sorgente dichiarava altro (es. IODL 2.0 con `A29_IODL20`). Unica eccezione: le licenze CC0, salvate dal controllo `publicdomain`.
- Causa, in `ckanext-dcatapit/.../dcat/profiles.py`: le `license.replace(...)` trasformano il nodo `URIRef` della licenza in una `str` semplice. Le letture successive dal grafo (`dct:type`, `foaf:name`, `versionInfo`) usavano quella `str`, e rdflib non la riconosce come URI: zero risultati. Con `names` vuoto si entrava nel ramo di ripiego, che imposta `license_name` = CC BY 4.0, `license_type` = `A21_CCBY40` e `document_uri` = creativecommons by/4.0. Per lo stesso motivo la toppa per `r_lazio` veniva sovrascritta subito dopo.
- Correzione: il nodo originale viene salvato in `license_node` prima delle sostituzioni, e le tre letture dal grafo usano `license_node`. Le sostituzioni restano invariate e continuano a valere per la ricerca nel vocabolario.
- Corretta anche `names.values()[0]` (sintassi Python 2, `TypeError` su Python 3) in `list(names.values())[0]`.
- Verificato sul `catalog.ttl` del Ministero della Salute: prima `A21_CCBY40` / "CC BY 4.0", dopo `A29_IODL20` / "Italian Open Data License 2.0 (IODL 2.0)".
- Effetto atteso al prossimo harvest: le sorgenti che dichiarano licenze diverse da CC BY 4.0 e CC0 (IODL, CC BY-SA, ODbL…) mostreranno la licenza reale invece di CC BY 4.0.

## `2026-10-11` — `tools/validate_edp_shacl.py`: documentato, e cosa ha rivelato
- Lo script era stato aggiunto il 10 ottobre e ora e' documentato nel README, nella sezione "Validazione SHACL con il profilo di data.europa.eu": installazione, esempi d'uso, opzioni, codici di uscita e le due avvertenze pratiche (serve rete verso `gitlab.com` per scaricare le shape; `dati.gov.it` va interrogato senza `www`, perche' il WAF blocca le richieste non-browser).
- Cosa fa: valida il `catalog.ttl` con le shape che usa davvero EDP, cioe' `shapes.ttl` + `deprecateduris.ttl` del progetto piveau-metrics-validating-shacl, profilo "DCAT-AP 3.0.1 Level 1". Non sono le shape SEMIC: piveau aggiunge regole proprie.
- **Usandolo e' emerso che il warning `StatusRestrictionADMS` non si puo' chiudere restando conformi a DCAT-AP 3.0.** La shape di piveau, in `deprecateduris.ttl`, pretende che il valore di `adms:status` dichiari `skos:inScheme <http://purl.org/adms/status/1.0>`, cioe' il codelist **deprecato** di DCAT-AP 2.1. Verificato con pyshacl sulle shape reali: il vocabolario EU `distribution-status` produce il warning, il vocabolario ADMS vecchio con il suo scheme dichiarato no.
- Le shape SEMIC, invece, su `Distribution.status` chiedono soltanto `sh:class skos:Concept`, `sh:maxCount 1` e `sh:nodeKind sh:BlankNodeOrIRI`, e non contengono alcun vincolo `sh:hasValue` (zero occorrenze nell'intero file). L'output attuale le soddisfa.
- Decisione: si resta sul vocabolario EU, conforme a DCAT-AP 3.0, e il warning di piveau si accetta. Correggere la voce del 9 ottobre: la causa del warning non era la mancanza di `skos:inScheme` nel grafo, ma il fatto che piveau pretende lo scheme deprecato. Le triple `a skos:Concept` restano comunque necessarie, perche' le richiede la shape SEMIC.

## `2026-10-11` — `foaf:page` senza tipo e `dcat:landingPage` con doppio `#`
- `foaf:page` veniva tipizzato `foaf:Document` solo quando il suo oggetto coincideva con una `dcat:landingPage`. Misurato su una pagina di `catalog.ttl`: 192 `foaf:page` su 484 senza tipo, e nessuna di esse era una landing page. La shape `sh:class foaf:Document` risultava quindi violata, perche' il validatore non dereferenzia l'URI e il tipo va dichiarato nel grafo.
- Due origini distinte, stessa conseguenza: l'extra `documentation` della risorsa, che alcuni cataloghi sorgente pubblicano e che il mapping generico di `euro_dcat_ap` riemette come `foaf:page` senza tipo; e le landing page che uscivano con un doppio `#`, quindi con un URI diverso da quello tipizzato.
- Ora vengono tipizzati tutti gli oggetti di `foaf:page` del dataset e delle sue distribuzioni. Il ciclo e' limitato al dataset corrente e non esteso a tutto il grafo: durante la generazione di `catalog.ttl` il grafo contiene tutti i dataset della pagina, quindi una scansione globale per ogni dataset sarebbe quadratica.
- Corretta la costruzione dell'URI della landing page: `'#'` non viene piu' aggiunto quando il valore lo contiene gia' in coda. Erano 18.518 `dcat:landingPage` su 65.027 (28,5%) a terminare con `##`, un URI malformato a prescindere dalla tipizzazione.
- Nessun effetto sul punteggio MQA: `documentationAvailability` e `landingPageAvailability` verificano la sola presenza del predicato. L'intervento chiude un warning SHACL.

## `2026-10-10` — `foaf:page` assente sulle distribuzioni dei dataset harvestati
- Sui dataset harvestati il fallback di `foaf:page` in `euro_dcat_ap.py` non produceva nulla. Causa: li' la `dcat:landingPage` deriva dal campo `url` del dataset, che per un dataset harvestato e' vuoto; la landing page vera sta nell'extra `landingpage` e viene emessa dal profilo `it_dcat_ap`, che gira **dopo**. Al momento del fallback il grafo non contiene quindi nessuna landingPage e la distribuzione resta senza `foaf:page`.
- Il completamento e' stato spostato in `ckanext-dcatapit/.../dcat/profiles.py`, accanto alla tipizzazione delle landingPage: li' la landing page e' gia' nel grafo. Restano le due guardie: il valore non puo' coincidere con il dataset ne' con la distribuzione.
- Il fallback in `euro_dcat_ap.py` resta e ha ancora senso per i dataset locali, dove `url` e' valorizzato, e per le risorse che dichiarano `documentation`/`describedBy`.

## `2026-10-10` — upgrade a CKAN 2.10.11
- `ckan/Dockerfile`: immagine base `ckan/ckan-base:2.10.11-py3.10`; `.env.example` allineato a `CKAN_VERSION=2.10.11`.
- 2.10.11 (26 agosto 2026) chiude otto advisory di sicurezza. Due riguardano direttamente questo stack: **GHSA-5r6j-4c43-7mx6**, bypass non autenticato dell'allowlist dei query parser Solr in `package_search`, che e' l'endpoint su cui poggiano tutti gli endpoint DCAT; e **GHSA-8hw7-23gj-5599**, authorization bypass in `datastore_search_sql`. Gli altri sei: SQL injection in `datastore_create`, XSS stored nel Text view, nel DataTables view e via `markdown_extract()`, session fixation nella registrazione, esposizione di metadati privati tramite le API follow.
- Prima dell'upgrade e' stato verificato, file per file, se 2.10.11 modifica qualcuno dei file di CKAN che il Dockerfile sovrascrive. Non modificati, quindi mantenuti: `lib/dictization/model_dictize.py`, `lib/base.py`, `logic/validators.py`, `templates/snippets/language_selector.html`. Modificati da 2.10.11, quindi **gli override sono stati rimossi** per non annullare le correzioni: `logic/__init__.py` e `views/util.py`.
- `patches/util.py` rimosso: la copia era identica al file originale di 2.10.10, quindi l'override non aggiungeva nulla e avrebbe soppresso la gestione di `FlaskRouteBuildError` su `internal_redirect` introdotta in 2.10.11.
- `patches/__init__.py` rimosso: avrebbe soppresso l'aggiunta di `**kwargs` a `fresh_context()`, necessaria a una delle correzioni. Il contenuto dell'override non era piu' utile: riscritture di chiamate a `log.debug` e una condizione che, per come era scritta, non alterava il flusso.
- Da verificare dopo il deploy: la correzione su `datastore_search_sql` irrigidisce `is_single_statement()` in `ckanext/datastore/helpers.py`, che ora rifiuta le query contenenti `#` anche all'interno di una stringa. Eventuali client che generano SQL con quel carattere vanno adeguati.
- Verificato che le estensioni non usino query parser locali ne' campi magici Solr nelle `fq`. I requirements cambiano solo `certifi`, `lxml` 6.0.2 -> 6.1.1 e `PyJWT` 2.12 -> 2.13.

## `2026-10-09` — conformita' DCAT-AP 3.0 e metriche MQA di data.europa.eu
Serie di correzioni al profilo RDF, tutte verificate sul grafo pubblicato e sull'API MQA di data.europa.eu (`metricsVersion 2.0.0`). Punto di partenza: dataset 7,0/7,5, distribuzioni 7,25/7,5, `datasetFinal` 7,125.

**Metriche di disponibilita' rimaste a zero.** Gli unici `result=0` erano `admsIdentifierAvailability`, `relationAvailability` (dataset) e `documentationAvailability` (distribuzione), 0,25 ciascuna. Il mapping esisteva gia' in `euro_dcat_ap.py` per gli extra `alternate_identifier`, `related_resource` e `documentation`: mancavano i valori, perche' nessuno popola quegli extra. Sono stati aggiunti fallback deterministici:
- `adms:identifier`: nodo `adms:Identifier` con una sola `skos:notation` (id CKAN). Sta in `ckanext-dcatapit/.../dcat/profiles.py` e non in `euro_dcat_ap.py`, perche' il profilo `it_dcat_ap` gira dopo ed esegue `g.remove((dataset_ref, ADMS.identifier, None))`.
- `dct:relation`: catalogo dell'ente titolare sul portale.
- `foaf:page` sulla distribuzione: `documentation`/`describedBy` della risorsa, altrimenti una `dcat:landingPage` gia' presente nel grafo, con una guardia che vieta di coincidere con il dataset o con la distribuzione stessa. Senza quella guardia il valore puo' collassare sull'URI del dataset, che in alcune configurazioni ha la stessa forma della pagina del dataset: la distribuzione documenterebbe il dataset e il nodo del dataset si porterebbe dietro un `rdf:type foaf:Document`. Conseguenza accettata: i dataset senza landing page e senza documentazione sulla risorsa non espongono `foaf:page`.

**Tipizzazione dei nodi nel grafo.** Diverse shape di DCAT-AP 3.0 impongono `sh:class`, e il validatore non dereferenzia gli URI: il tipo va dichiarato nel grafo pubblicato.
- `adms:status`: il warning `StatusRestrictionADMS` non dipendeva dal vocabolario usato. Verificato sull'endpoint SPARQL di data.europa.eu che scatta con entrambi — 205.860 occorrenze con `purl.org/adms/status/Completed` e 17.216 con l'URI EU `distribution-status/COMPLETED` usato come IRI nudo. Le sole distribuzioni senza warning (circa 3.600) usano l'URI EU **e** dichiarano il concetto nel grafo. Aggiunte quindi le triple `a skos:Concept` e `skos:inScheme` accanto a ogni `adms:status`.
- `dcat:landingPage`: erano IRI nudi, mentre `dcat:DatasetShape` impone `sh:class foaf:Document`. Il tipo viene ora dichiarato nel profilo `it_dcat_ap`, che gira per ultimo e copre anche le landing page aggiunte da dcatapit.
- Nessuno dei valori passa da `URIRefOrLiteral`: le shape di `adms:identifier` e `dct:relation` impongono `sh:nodeKind sh:BlankNodeOrIRI`, e un literal genererebbe un warning nuovo.

**`dcat:byteSize` con datatype errato.** `dcat:DistributionShape` impone `sh:datatype xsd:nonNegativeInteger` e `sh:maxCount 1`, mentre `euro_dcat_ap.py` emetteva `Literal(float(size), datatype=XSD.decimal)`, cioe' `"1024.0"^^xsd:decimal`, su ogni distribuzione del catalogo. Corretto anche un difetto collaterale: il test era `if resource_dict.get("size")`, falso anche per `size == 0`, quindi una risorsa da 0 byte veniva pubblicata come 1024. Il default 1024 scatta ora solo con valore assente o non numerico non negativo. Aggiunta la guardia su `byteSize` gia' presente nel grafo, per `sh:maxCount 1`.

**`organization_list?all_fields=true` restituiva 500.** `json.dumps` riceveva il sentinella `missing` di navl. Catena completa: `_group_or_org_list` chiama `organization_show` per ogni organizzazione forzando `include_extras=False`; `convert_from_extras` non trova extras da convertire e la chiave resta a `missing`; la catena di validator di `identifier` contiene solo `not_empty`, che registra l'errore ma **non rimuove la chiave**, a differenza di `ignore_missing` e `ignore_empty` che fanno `data.pop(key)`; `group_show` scarta gli errori di validazione e il sentinella arriva alla serializzazione. Correzione in `db_to_form_schema()`: la catena di lettura diventa `[convert_from_extras, ignore_missing] + validator`. Messa li' e non in `get_custom_organization_schema()`, perche' quella lista serve anche a creazione e aggiornamento: anteporre `ignore_missing` renderebbe `identifier` opzionale in scrittura.

## `2026-09-28` — `dct:provenance` sui dataset harvestati
- `patches/ckanext-dcatapit/.../dcat/profiles.py`: a fine `parse_dataset` il profilo `it_dcat_ap` compila `provenance` quando manca, usando solo dati certi del dataset (ente titolare, catalogo d'origine). Se non bastano, il campo resta vuoto: nessun testo generico.
- Copre l'indicatore MQA "Origine" (Riutilizzabilita', 0,25). Testo personalizzabile con `ckanext.dcatapit.provenance_template`.
- La stessa regola e' implementata sullo stack CKAN 2.12 nell'estensione `ckanext-dcatita`; qui l'intervento e' in-place perche' le estensioni sono vendorizzate sotto `patches/`.

## `2026-06-01`
Pulizia e robustezza del setup Docker (versione demo):
- **Nessun dominio hardcoded**: `ckan.oaipmh.base_url` e `ckanext.dcat.base_uri` sono derivati da `CKAN_SITE_URL`; aggiunta variabile opzionale `CKAN_OAIPMH_BASE_URL`. GeoNames parametrizzato via `GEONAMES_USERNAME`.
- **`.env.example` riscritto**: rimossi gli spazi attorno agli `=` (causa di valori con spazi spuri), blocco iniziale "DA MODIFICARE", `CKAN_VERSION=2.10.9`, `TZ=Europe/Rome`.
- **`docker-compose.yml`**: rimossa la chiave obsoleta `version`; eliminati gli override `environment:` sugli URL DB che divergevano dal `.env` sul `?sslmode=disable` (sorgente unica = `.env`); healthcheck CKAN con `start_period: 300s` per evitare lo stato `unhealthy` durante il caricamento dei vocabolari; healthcheck db/solr/redis con intervalli espliciti.
- **NGINX**: espone sia HTTP (`NGINX_PORT_HOST`) sia HTTPS (`NGINX_SSLPORT_HOST`); corretto l'ENTRYPOINT con `openssl` malformato (doppio `-keyout` verso directory inesistente); certificato self-signed generato una sola volta in `certs/`.
- **Setup gruppi**: lo script `03_ckan_groups.end` (estensione non eseguita dall'entrypoint) sostituito da `setup_groups.sh`, idempotente, copiato in `/srv/app/setup_groups.sh` ed eseguibile con `docker compose exec ckan bash /srv/app/setup_groups.sh`.
- **Dockerfile CKAN**: `apt-get update && apt-get install -y nano curl` (prima `apt install nano` falliva); corretto `chmod` che puntava al file sbagliato (`topics.json` -> `regions.rdf`).
- **Repo ripulito**: rimossi `__pycache__/`, `*.pyc`, file `*.orig`/`*.old`/`*.pyintermedio`.


## `2026-03-15`
E' stato inserito il file bash [04_patch_uwsgi.sh](ckan/docker-entrypoint.d/04_patch_uwsgi.sh) che estende lo star_ckan.sh con  gli EXTRAS di uSWGI. Nel file .env è stato inserito EXTRA_UWSGI_OPTS=--http-timeout 600 --socket-timeout 600 --ignore-sigpipe --ignore-write-errors --disable-write-exception che estende il time out del CKAN nella creazione dei catalog.rdf/ttl, da 60 secondi a 600 per i cataloghi molto grossi o CKAN sottodimensionati

## `2026-02-19`
Estensione patchata per OAI-PMH per l'interfacciamento con OPENAIRE. Configurare lo script `/docker-entrypoint.d/01_setup_xloader.sh` con l'URL del proprio server. Endpoint di verifica: `/oai?verb=Identify`, `/oai?verb=ListMetadataFormats`, e per l'elenco completo da una data `/oai?verb=ListRecords&metadataPrefix=oai_datacite&from=2026-01-01`.
- Se OpenAIRE non serve, rimuovere `dcat_ap_edp_mqa` da `ckanext.dcat.rdf.profiles` in `01_setup_xloader.sh` e dalla sezione plugin del file `.env`.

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
OBSOLETA: ~~nel file [__euro_dcat_ap.py__](ckan/patches/ckanext-dcat/ckanext/dcat/profiles/euro_dcat_ap.py) è inserita una patch delicata. l'accessURL viene sostituito con la landingpage della risorsa sul CKAN e il downloadURL viene popolato con il valore di download della risorsa (ex accessURL). Sostituire il path del dominio con il proprio portale CKAN:~~

	    if dataset_dict.get('id'):
               resource_dict['access_url']='<CKAN_SITE_URL>/dataset/'+dataset_dict['id']+'/resource/'+resource_dict['id']

~~Se NON si vuole tale trasformazione, commentare le due righe di codice precedenti. il downloadURL, in tal caso, verrà impostato identico all'accessURL~~

## `2024-09-27`
Il codice è al 99,999% pronto per una installazione stand alone. le patch che ogni tanto aggiorno sono per harvesting di cataloghi remoti. Se non è il vostro caso, credo che si possa considerare stabile.

## `2024-06-27`
La mappatura automatica dei GRUPPI durante gli harvesting, è settata manualmente nel file [mapping.py](ckan/patches/ckanext-dcatapit/ckanext/dcatapit/mapping.py) (estensione DCATAPIT) e non in nella variabile ckanext.dcatapit.theme_group_mapping.file in ckan.ini. Punta a /srv/app/patches/theme_to_group.ini . Questo file viene copiato automaticamente in quella posizione, non bisogna fare nulla nella compilazione da Docker proposta. Se si fanno configurazioni differenti, va modificato il path.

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















