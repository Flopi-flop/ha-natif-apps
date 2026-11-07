# Construit par le Supervisor sur la box, sans registre : image officielle + plugin figé + run.sh.
FROM traefik:3.7.17

# Plugin CrowdSec en mode local : rien n'est téléchargé au démarrage. Avec le catalogue de
# plugins, un catalogue injoignable désactive le plugin et toutes ses routes répondent 404
# (constaté par majordomo le 2026-10-16).
# renovate: datasource=github-tags depName=maxlerebourg/crowdsec-bouncer-traefik-plugin
ARG PLUGIN_VERSION=v1.8.1
ARG PLUGIN_DIR=/plugins-local/src/github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin

RUN apk add --no-cache jq \
 && mkdir -p "${PLUGIN_DIR}" \
 && wget -qO- "https://github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin/archive/refs/tags/${PLUGIN_VERSION}.tar.gz" \
    | tar xz --strip-components=1 -C "${PLUGIN_DIR}" \
 && test -f "${PLUGIN_DIR}/.traefik.yml"

COPY run.sh /run.sh
# Traefik cherche ses plugins locaux sous ./plugins-local : le dossier de travail compte.
WORKDIR /
ENTRYPOINT ["/bin/sh", "/run.sh"]
