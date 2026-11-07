#!/bin/sh
# Génère la configuration de Traefik depuis les options de l'App, puis lance Traefik.
# Les options sont la seule source : ce qui est généré ici est réécrit à chaque démarrage.
set -eu

O=/data/options.json
opt() { jq -r "$1" "$O"; }

# Une option manquante arrête l'App avec un message clair : jamais une route qui répond
# sans protection ou un certificat qui ne viendra pas, en silence.
for cle in domaine dynu_cle_api crowdsec_cle; do
  if [ -z "$(opt ".$cle")" ]; then
    echo "Option « $cle » vide : la renseigner dans l'onglet Configuration (ou relancer \`box acces\`)." >&2
    exit 1
  fi
done

DYNU_API_KEY=$(opt .dynu_cle_api)
export DYNU_API_KEY

# Un stockage par autorité : un certificat d'essai ne doit jamais être resservi en production.
if [ "$(opt .acme_essai)" = "true" ]; then
  CA=https://acme-staging-v02.api.letsencrypt.org/directory
  STOCKAGE=/data/acme-essai.json
else
  CA=https://acme-v02.api.letsencrypt.org/directory
  STOCKAGE=/data/acme.json
fi

PLUGIN=github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin

# Configuration statique (JSON, que le lecteur YAML de Traefik accepte tel quel).
jq -n --slurpfile o "$O" --arg ca "$CA" --arg stockage "$STOCKAGE" --arg plugin "$PLUGIN" '$o[0] as $o | {
  global: {checkNewVersion: false, sendAnonymousUsage: false},
  log: {level: $o.niveau_journal},
  # Journal d accès au format commun, sur la sortie standard : il part dans le journal de
  # l hôte, que CrowdSec lit (parseur crowdsecurity/traefik-logs). En-têtes jamais journalisés.
  accessLog: {fields: {headers: {defaultMode: "drop"}}},
  entryPoints: {websecure: {
    address: ":443",
    # WebSocket de HA : pas de délai de lecture (majordomo, vérifié sur 3.7.15).
    transport: {respondingTimeouts: {readTimeout: "0s", writeTimeout: "0s", idleTimeout: "180s"}},
    # Traefik est en bordure : les X-Forwarded-* reçus d Internet ne sont jamais crus.
    forwardedHeaders: {insecure: false},
    http: {
      middlewares: ["crowdsec@file"],
      tls: {certResolver: "dynu", domains: [{main: $o.domaine, sans: ["*." + $o.domaine]}]}
    }
  }},
  certificatesResolvers: {dynu: {acme: {
    caServer: $ca, storage: $stockage, keyType: "EC256",
    dnsChallenge: {provider: "dynu", resolvers: ["1.1.1.1:53", "9.9.9.9:53"],
                   propagation: {delayBeforeChecks: "90s"}}
  }}},
  experimental: {localPlugins: {bouncer: {moduleName: $plugin}}},
  providers: {file: {filename: "/data/dynamique.yml"}}
}' > /data/traefik.yml

# Configuration dynamique : le bouncer, puis un routeur et un service par route.
jq -n --slurpfile o "$O" --arg plugin "$PLUGIN" '$o[0] as $o | {http: {
  middlewares: {crowdsec: {plugin: {bouncer: {
    enabled: true,
    crowdsecMode: "stream",
    crowdsecLapiScheme: "http",
    crowdsecLapiHost: $o.crowdsec_lapi,
    crowdsecLapiKey: $o.crowdsec_cle,
    updateIntervalSeconds: 15,
    # -1 : LAPI injoignable, on laisse passer (décision du 2026-11-07) ; le signal
    # « App de l accès arrêtée » prévient l administrateur. 0 : tout est bloqué.
    updateMaxFailure: (if $o.crowdsec_panne == "laisser" then -1 else 0 end),
    banHTMLFilePath: ("/plugins-local/src/" + $plugin + "/ban.html")
  }}}},
  routers: ($o.routes | map({key: .nom, value: {
    rule: ("Host(`" + (if .hote == "@" then $o.domaine else .hote + "." + $o.domaine end) + "`)"),
    # Le joker ici, sur chaque routeur : un `tls` de routeur remplace celui du point d entrée,
    # domaines compris (constaté le 2026-11-07 : certificat du seul sous-domaine sinon).
    service: .nom, entryPoints: ["websecure"],
    tls: {certResolver: "dynu", domains: [{main: $o.domaine, sans: ["*." + $o.domaine]}]}
  }}) | from_entries),
  services: ($o.routes | map({key: .nom, value: {loadBalancer: {servers: [{url: .cible}]}}}) | from_entries)
}}' > /data/dynamique.yml

[ -f "$STOCKAGE" ] || install -m 600 /dev/null "$STOCKAGE"

echo "Traefik : $(opt .domaine) et *.$(opt .domaine), $(opt '.routes | length') route(s), CrowdSec en panne : $(opt .crowdsec_panne)"
exec traefik --configFile=/data/traefik.yml
