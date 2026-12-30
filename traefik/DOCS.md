# Traefik

Reverse proxy HTTPS de la box : un certificat joker Let's Encrypt (`<sous-domaine>` et `*.<sous-domaine>`) obtenu par
défi DNS chez Dynu, et **deux entrées séparées**.

| Entrée | Port | Pour qui | Routes | Protection |
|---|---|---|---|---|
| Interne | 443 | la maison et le tunnel (`reseaux_internes`) ; toute autre adresse reçoit un 403 | toutes | connexion de chaque service |
| Publique | 8443 | Internet, si le routeur y redirige son 443 | celles marquées `publique: true` ; tout le reste reçoit un 404 | CrowdSec obligatoire (arrêté : tout est refusé), débit limité par adresse |

Sans route publique, l'entrée publique n'écoute pas. Home Assistant, le coffre, le DNS et l'accès de l'assistant n'y sont jamais
inscrits, même si l'option le demande : le journal le dit. **Rendre publique une application sans page de connexion l'ouvre à
tous** : le contrôler d'abord.

Posée et réglée par `box acces` (projet ha_natif). Le plugin `crowdsec-bouncer-traefik-plugin` est embarqué dans l'image : rien
n'est téléchargé au démarrage.

## Options

| Option | Rôle |
|---|---|
| `domaine` | Sous-domaine Dynu ; HA à la racine, les autres services en `<hôte>.<domaine>` |
| `dynu_cle_api` | Clé API du compte Dynu du client (défi DNS du certificat) |
| `routes` | `nom`, `hote` (`@` = racine), `cible` (adresse interne, ex. `http://homeassistant:80`), `publique` (facultatif, faux) |
| `reseaux_internes` | Adresses admises sur le 443. Vide : entrée ouverte à Internet, chaque requête vérifiée par CrowdSec (ancien mode, déconseillé) |
| `crowdsec_lapi`, `crowdsec_cle` | API locale de l'App CrowdSec et clé du bouncer |
| `crowdsec_panne` | Entrée interne ouverte à Internet seulement. `laisser` : CrowdSec injoignable, le trafic passe (l'administrateur est prévenu) ; `bloquer` : tout est refusé |
| `acme_essai` | Autorité d'essai de Let's Encrypt, pour les tests |

Une option obligatoire vide arrête l'App avec un message dans le journal.

Un nom qui ne correspond à aucune route reçoit un 404 de Traefik, jamais Home Assistant.

Home Assistant doit faire confiance au réseau des Apps (`172.30.32.0/23`) comme proxy :
`box acces` le pose (`http/config`).
