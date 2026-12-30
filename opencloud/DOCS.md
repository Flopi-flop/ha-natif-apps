# OpenCloud

Les fichiers du foyer dans le navigateur et l'application OpenCloud, rangés **en clair** sur le disque de données : les
mêmes dossiers que ceux du partage réseau (Samba). Posée et réglée par `box fichiers` (projet ha_natif). Le port 9200 n'est
pas publié : l'accès se fait par Traefik, en `https://fichiers.<sous-domaine>`.

## Options

| Option | Rôle |
|---|---|
| `adresse` | Adresse ouverte dans le navigateur, sans `/` final. Fausse, la connexion tourne en boucle |
| `mot_de_passe_admin` | Compte `admin`. Lu **au premier démarrage seulement** |
| `personnes` | `identifiant`, `nom` affiché, `mot_de_passe`. Lu à la création du compte seulement |
| `niveau_journal` | `debug`, `info`, `warn` ou `error` |

Une fois le journal à « prêt », les mots de passe peuvent être vidés des options : ils ne sont plus relus.

## Ce que l'App crée

- un compte et un dossier privé par personne : `/share/donnees/fichiers/personnes/<identifiant>` ;
- un dossier commun à tous : `/share/donnees/fichiers/espaces/commun`.

Une seule fois : un compte supprimé, un mot de passe changé ou une personne retirée de « Commun » dans OpenCloud le restent.
Retirer une personne des options ne supprime rien. Ligne `[box]` au journal pour chaque étape ; ce qui a échoué est repris au
démarrage suivant.

**Dossier déjà rempli** (par Samba, ou par une instance dont la base est perdue) : mis de côté dans
`/share/donnees/.opencloud-adoption`, puis remis dans l'espace neuf. Rien n'est supprimé ni écrasé. L'ancienne corbeille et
les anciennes métadonnées y restent ; les partages entre personnes et les liens sont à refaire.

## Disque de données

- **ext4 obligatoire**, monté en `/share/donnees` avec le témoin `.box-donnees` (posés par `box disque`).
- Disque absent ou débranché : OpenCloud s'arrête et l'App attend son retour, sans rien écrire ailleurs.
- Disque remplacé par un neuf (témoin posé par `box disque`) : les comptes restent, les espaces sont recréés vides.
- Ne pas supprimer les dossiers cachés `.oc-nodes`, `.oc-tmp`, `.Trash`, ni `indexes` et `uploads`.

## Sauvegarde et limites

- La sauvegarde de Home Assistant prend les comptes et les réglages (App arrêtée pendant ce temps), **pas les fichiers** : il
  leur faut leur propre copie.
- L'App s'exécute en root dans son conteneur, comme Samba NAS : sinon chacune refuserait les fichiers de l'autre.
- Liens publics : OpenCloud ne sait pas les couper ; ils exigent un mot de passe, et ne marchent que là où l'adresse répond.
- Compter environ 400 Mo de mémoire.
