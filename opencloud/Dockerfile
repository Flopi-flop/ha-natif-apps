# Construit par le Supervisor sur la box, sans registre : image officielle d'OpenCloud + jq + run.sh.
FROM opencloudeu/opencloud:9.1.2

# root, et non l'utilisateur 1000 de l'image : l'App Samba NAS écrit en root sur ext4 et OpenCloud crée en 0700. Avec deux
# propriétaires différents, chacun refuserait les fichiers de l'autre.
USER root
RUN apk add --no-cache jq
COPY run.sh /run.sh

# Disque des fichiers débranché : l'App attend son retour, ce n'est pas une panne à relancer sans fin.
HEALTHCHECK --start-period=5m --start-interval=5s --interval=1m --timeout=15s \
  CMD test -f /tmp/en-attente || curl -fsS -o /dev/null http://127.0.0.1:9200/
ENTRYPOINT ["/bin/bash", "/run.sh"]
