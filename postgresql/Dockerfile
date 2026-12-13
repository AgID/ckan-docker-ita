#FROM postgres:12-alpine
#se si usa PG16 serve ?sslmode=disable nel docker yml

# Versione fissa (non il tag mobile 16-alpine): l'immagine non dipende da quando
# e' stata scaricata la base. Gli aggiornamenti minori 16.x (stesso formato dei
# dati, nessuna migrazione) si fanno cambiando questa riga. Il passaggio a una
# versione maggiore (17, 18) richiede invece dump e ripristino del volume pg_data.
FROM postgres:16.16-alpine
# Include extra setup scripts (eg datastore)
COPY --chown=postgres:postgres docker-entrypoint-initdb.d /docker-entrypoint-initdb.d
