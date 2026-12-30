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

# Jamais sur l'entrée publique, même si l'option le demande : Home Assistant (racine), le coffre, le DNS, l'accès de
# l'assistant. Reconnus à leur hôte et à leur cible : une route renommée ne passe pas non plus.
INTERDITS='^(@|coffre|adguard|dns|wireguard|ha-mcp)$'
CIBLES_INTERDITES='homeassistant|bitwarden|vaultwarden|adguard|wireguard|ha[-_]mcp|supervisor|hassio'
jq --arg h "$INTERDITS" --arg c "$CIBLES_INTERDITES" '
  .routes |= map(. + {interdite: ((.hote | test($h)) or (.cible | test($c; "i")))})
  | .publiques = [.routes[] | select(.publique == true and (.interdite | not))]
  | .refusees = [.routes[] | select(.publique == true and .interdite)]' "$O" > /tmp/options.json
O=/tmp/options.json
for nom in $(opt '.refusees[].nom'); do
  echo "Route « $nom » : jamais publique, elle reste interne (réseau de la maison et tunnel)." >&2
done

PLUGIN=github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin

# Configuration statique (JSON, que le lecteur YAML de Traefik accepte tel quel).
jq -n --slurpfile o "$O" --arg ca "$CA" --arg stockage "$STOCKAGE" --arg plugin "$PLUGIN" '$o[0] as $o | {
  global: {checkNewVersion: false, sendAnonymousUsage: false},
  log: {level: $o.niveau_journal},
  # Journal d accès au format commun, sur la sortie standard : il part dans le journal de
  # l hôte, que CrowdSec lit (parseur crowdsecurity/traefik-logs). En-têtes jamais journalisés.
  accessLog: {fields: {headers: {defaultMode: "drop"}}},
  # Entrée interne (443) : la maison et le tunnel, toutes les routes. Sans `reseaux_internes`, elle est ouverte à
  # Internet et passe alors par CrowdSec.
  entryPoints: ({websecure: {
    address: ":443",
    # WebSocket de HA : pas de délai de lecture (majordomo, vérifié sur 3.7.15).
    transport: {respondingTimeouts: {readTimeout: "0s", writeTimeout: "0s", idleTimeout: "180s"}},
    # Traefik est en bordure : les X-Forwarded-* reçus d Internet ne sont jamais crus.
    forwardedHeaders: {insecure: false},
    http: {
      middlewares: [if ($o.reseaux_internes | length) > 0 then "interne@file" else "crowdsec@file" end],
      tls: {certResolver: "dynu", domains: [{main: $o.domaine, sans: ["*." + $o.domaine]}]}
    }
  }}
  # Entrée publique (8443) : elle n écoute que si une route au moins est publique. CrowdSec y est obligatoire.
  + if ($o.publiques | length) > 0 then {public: {
    address: ":8443",
    # Un délai de lecture ici : un visiteur d Internet ne garde pas une connexion ouverte sans rien envoyer.
    transport: {respondingTimeouts: {readTimeout: "300s", writeTimeout: "0s", idleTimeout: "180s"}},
    forwardedHeaders: {insecure: false},
    http: {
      middlewares: ["crowdsec-public@file", "debit@file"],
      tls: {certResolver: "dynu", domains: [{main: $o.domaine, sans: ["*." + $o.domaine]}]}
    }
  }} else {} end),
  certificatesResolvers: {dynu: {acme: {
    caServer: $ca, storage: $stockage, keyType: "EC256",
    dnsChallenge: {provider: "dynu", resolvers: ["1.1.1.1:53", "9.9.9.9:53"],
                   propagation: {delayBeforeChecks: "90s"}}
  }}},
  experimental: {localPlugins: {bouncer: {moduleName: $plugin}}},
  providers: {file: {filename: "/data/dynamique.yml"}}
}' > /data/traefik.yml

# Configuration dynamique : les filtres de chaque entrée, puis un routeur et un service par route ; une route publique
# a un second routeur, sur l'entrée publique seulement.
jq -n --slurpfile o "$O" --arg plugin "$PLUGIN" '$o[0] as $o
  | def bouncer($panne): {plugin: {bouncer: {
      enabled: true,
      crowdsecMode: "stream",
      crowdsecLapiScheme: "http",
      crowdsecLapiHost: $o.crowdsec_lapi,
      crowdsecLapiKey: $o.crowdsec_cle,
      updateIntervalSeconds: 15,
      # -1 : LAPI injoignable, on laisse passer ; le signal « App de l accès arrêtée » prévient. 0 : tout est bloqué.
      updateMaxFailure: (if $panne == "laisser" then -1 else 0 end),
      banHTMLFilePath: ("/plugins-local/src/" + $plugin + "/ban.html")
    }}};
  def routeur($entree): {
    rule: ("Host(`" + (if .hote == "@" then $o.domaine else .hote + "." + $o.domaine end) + "`)"),
    # Le joker ici, sur chaque routeur : un `tls` de routeur remplace celui du point d entrée,
    # domaines compris (constaté le 2026-11-07 : certificat du seul sous-domaine sinon).
    service: .nom, entryPoints: [$entree],
    tls: {certResolver: "dynu", domains: [{main: $o.domaine, sans: ["*." + $o.domaine]}]}
  };
  {http: {
    middlewares: (
      (if ($o.reseaux_internes | length) > 0 then {interne: {ipAllowList: {sourceRange: $o.reseaux_internes}}}
       else {crowdsec: bouncer($o.crowdsec_panne)} end)
      + (if ($o.publiques | length) > 0 then {
          "crowdsec-public": bouncer("bloquer"),
          debit: {rateLimit: {average: 50, burst: 200}}} else {} end)),
    routers: (
      ($o.routes | map({key: .nom, value: routeur("websecure")}) | from_entries)
      + ($o.publiques | map({key: (.nom + "-public"), value: routeur("public")}) | from_entries)),
    services: ($o.routes | map({key: .nom, value: {loadBalancer: {servers: [{url: .cible}]}}}) | from_entries)
  }}' > /data/dynamique.yml

[ -f "$STOCKAGE" ] || install -m 600 /dev/null "$STOCKAGE"

echo "Traefik : $(opt .domaine) et *.$(opt .domaine), $(opt '.routes | length') route(s) ; entrée interne $(opt 'if (.reseaux_internes | length) > 0 then "réservée à " + (.reseaux_internes | join(", ")) else "ouverte à Internet (CrowdSec)" end') ; entrée publique : $(opt 'if (.publiques | length) > 0 then [.publiques[].nom] | join(", ") else "fermée" end')"
exec traefik --configFile=/data/traefik.yml
