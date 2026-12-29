# Apps des box HA natif

Dépôt d'Apps Home Assistant des box du projet `ha_natif` (liste fermée, versionnée). À ajouter
dans Paramètres › Apps › Boutique › Dépôts : `https://github.com/Flopi-flop/ha-natif-apps`
(`box acces` le fait).

| App | Rôle |
|---|---|
| [`traefik`](traefik/DOCS.md) | Reverse proxy HTTPS, certificat joker Dynu, bouncer CrowdSec |
| [`cohere_transcribe`](cohere_transcribe/DOCS.md) | Reconnaissance vocale en français sur la puce graphique (Wyoming) |
| [`tinyasr`](tinyasr/DOCS.md) | Reconnaissance vocale légère en français sur le processeur, avec les noms de la maison (Wyoming) |
| [`synthese_vocale`](synthese_vocale/DOCS.md) | Voix de l'assistant en français (NeuTTS, ou Phonon pour un usage personnel) (Wyoming) |

Les Apps sont construites par le Supervisor sur la box (image officielle + ce dépôt). Renovate
monte les versions : correctifs fusionnés seuls, mineures et majeures en PR.
