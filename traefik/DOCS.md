# Traefik

Reverse proxy HTTPS de la box : un certificat joker Let's Encrypt (`<sous-domaine>` et
`*.<sous-domaine>`) obtenu par défi DNS chez Dynu, et chaque requête vérifiée par CrowdSec
(plugin `crowdsec-bouncer-traefik-plugin`, embarqué dans l'image : rien n'est téléchargé au
démarrage).

Posée et réglée par `box acces` (projet ha_natif). Seul le port 443 est publié ; le routeur du
foyer le redirige vers la box. Home Assistant n'est jamais exposé directement.

## Options

| Option | Rôle |
|---|---|
| `domaine` | Sous-domaine Dynu ; HA à la racine, les autres services en `<hôte>.<domaine>` |
| `dynu_cle_api` | Clé API du compte Dynu du client (défi DNS du certificat) |
| `routes` | `nom`, `hote` (`@` = racine), `cible` (adresse interne, ex. `http://homeassistant:80`) |
| `crowdsec_lapi`, `crowdsec_cle` | API locale de l'App CrowdSec et clé du bouncer |
| `crowdsec_panne` | `laisser` : CrowdSec injoignable, le trafic passe (l'administrateur est prévenu) ; `bloquer` : tout est refusé |
| `acme_essai` | Autorité d'essai de Let's Encrypt, pour les tests |

Une option obligatoire vide arrête l'App avec un message dans le journal.

Un nom qui ne correspond à aucune route reçoit un 404 de Traefik, jamais Home Assistant.

Home Assistant doit faire confiance au réseau des Apps (`172.30.32.0/23`) comme proxy :
`box acces` le pose (`http/config`).
