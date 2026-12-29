# Radicale

Agendas et contacts du foyer, sur la box : CalDAV et CardDAV, lus par les téléphones, les ordinateurs et Home Assistant.
Posée et réglée par `box` (projet ha_natif). Le port 5232 n'est pas publié : l'accès se fait par Traefik, en
`https://agenda.<sous-domaine>`.

Chaque personne trouve chez elle :

- **Agenda familial**, partagé : tout le monde y lit et y écrit. Personne ne peut l'effacer en entier.
- **Personnel** et **Contacts**, à elle seule.

Le nom et la couleur que chacun donne à l'agenda familial sur son téléphone ne valent que pour lui.

## Options

| Option | Rôle |
|---|---|
| `utilisateurs` | `identifiant` (minuscules, chiffres, `.`, `_`, `-`) et `mot_de_passe` (72 octets au plus) |
| `mot_de_passe_famille` | Facultatif : ouvre le compte `famille`, qui ne voit que l'agenda familial. C'est celui de Home Assistant (intégration CalDAV) |
| `niveau_journal` | `debug`, `info`, `warning` ou `error` |

- **Mot de passe vide** : celui déjà en place est gardé. On peut donc vider les mots de passe des options après le premier
  démarrage : l'App n'en garde que l'empreinte (bcrypt).
- **Personne retirée de la liste** : son compte est fermé, ses agendas restent dans les données de l'App.
- **Personne sans mot de passe connu** : compte fermé, dit au journal ; les autres ne sont pas touchés.
- `famille` est réservé : il ne peut pas servir d'identifiant.

## Se connecter

| Client | Adresse |
|---|---|
| iPhone (Compte CalDAV, puis Compte CardDAV), DAVx⁵ | `https://agenda.<sous-domaine>/`, identifiant et mot de passe : tout est trouvé seul |
| Home Assistant (intégration CalDAV) | `http://<nom d'hôte de l'App>:5232/`, compte `famille` |

## Données et limites

- Tout est dans le dossier de données de l'App, donc dans la sauvegarde de Home Assistant.
- Un agenda ou un carnet d'origine effacé est recréé vide au démarrage suivant.
- Pas de tâches (les agendas créés n'acceptent que des événements), pas d'invitation envoyée par courriel.
- Page web de Radicale en anglais ; on y crée d'autres agendas personnels, pas de partages.
- Le mot de passe se change dans les options de l'App, pas depuis le téléphone.
