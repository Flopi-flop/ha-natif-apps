# Apps des box HA natif

Dépôt d'Apps Home Assistant des box du projet `ha_natif` (liste fermée, versionnée). À ajouter
dans Paramètres › Apps › Boutique › Dépôts : `https://github.com/Flopi-flop/ha-natif-apps`
(`box acces` le fait).

| App | Rôle |
|---|---|
| [`traefik`](traefik/DOCS.md) | Reverse proxy HTTPS, certificat joker Dynu ; entrée interne (maison, tunnel) et entrée publique séparée (CrowdSec) |
| [`cohere_transcribe`](cohere_transcribe/DOCS.md) | Reconnaissance vocale en français sur la puce graphique (Wyoming) |
| [`tinyasr`](tinyasr/DOCS.md) | Reconnaissance vocale légère en français sur le processeur, avec les noms de la maison (Wyoming) |
| [`synthese_vocale`](synthese_vocale/DOCS.md) | Voix de l'assistant en français (NeuTTS, ou Phonon pour un usage personnel) (Wyoming) |
| [`opencloud`](opencloud/DOCS.md) | Fichiers du foyer dans le navigateur, en clair sur le disque de données, un espace par personne et un commun |
| [`radicale`](radicale/DOCS.md) | Agendas et contacts (CalDAV, CardDAV), avec un agenda familial partagé |

Les Apps sont construites par le Supervisor sur la box (image officielle + ce dépôt). Renovate
monte les versions : correctifs fusionnés seuls, mineures et majeures en PR.
