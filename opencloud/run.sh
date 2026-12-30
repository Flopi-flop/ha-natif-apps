#!/bin/bash
# Attend le disque de données, lance OpenCloud, puis crée ce qui manque : comptes, espaces privés, espace « Commun ».
# Ce qui a été créé une fois appartient au foyer : l'App n'y revient pas (témoins dans /data/amorces).
set -euo pipefail
umask 077

O=/data/options.json
DISQUE=/share/donnees
TEMOIN=$DISQUE/.box-donnees          # posé par `box disque` : absent = disque absent
RACINE=$DISQUE/fichiers
COTE=$DISQUE/.opencloud-adoption     # hors de la racine d'OpenCloud, sur le même disque : un déplacement y est immédiat
AMORCES=/data/amorces
ATTENTE=/tmp/en-attente              # lu par le contrôle de santé de l'image
API=http://127.0.0.1:9200/graph
ROLE_EDITEUR=58c63c02-1d89-4572-916a-870abc5a1b7d   # « Peut modifier » d'un espace, identifiant fixe d'OpenCloud

opt() { jq -r "$1" "$O"; }
dire() { echo "[box] $*"; }
stop() { echo "[box] ERREUR : $*" >&2; exit 1; }

ADRESSE=$(opt '.adresse // ""')
[ -n "$ADRESSE" ] || stop "option « adresse » vide : la renseigner (ou relancer \`box fichiers\`)."

[ "$(opt '[.personnes[].identifiant] | index("admin")')" = null ] || stop "« admin » est le compte d'administration : choisir un autre identifiant."

export OC_URL=$ADRESSE
export OC_CONFIG_DIR=/data/config OC_BASE_DATA_PATH=/data/opencloud
export OC_LOG_LEVEL=$(opt .niveau_journal) OC_DEFAULT_LANGUAGE=fr
# Traefik termine le HTTPS.
export PROXY_TLS=false PROXY_HTTP_ADDR=0.0.0.0:9200
# Vrais dossiers sur le disque, partagés avec Samba. Choix définitif : aucune migration vers un autre pilote.
export STORAGE_USERS_DRIVER=posix STORAGE_USERS_POSIX_ROOT=$RACINE
export STORAGE_USERS_POSIX_PERSONAL_SPACE_PATH_TEMPLATE='personnes/{{.User.Username}}'
export STORAGE_USERS_POSIX_GENERAL_SPACE_PATH_TEMPLATE='espaces/{{.SpaceName | lower}}'
# Éteint d'origine : un fichier posé par Samba n'apparaîtrait qu'au redémarrage. Le relevé rattrape ce qui a changé App arrêtée.
export STORAGE_USERS_POSIX_WATCH_FS=true STORAGE_USERS_POSIX_SCAN_FS=true
export IDM_CREATE_DEMO_USERS=false
# Jetons d'une heure, pris en local, pour créer comptes et espaces sans ouvrir la connexion par mot de passe à l'API.
export OC_ADD_RUN_SERVICES=auth-app PROXY_ENABLE_APP_AUTH=true
# OpenCloud n'a pas de réglage qui coupe les liens publics : au moins, jamais sans mot de passe.
export OC_SHARING_PUBLIC_SHARE_MUST_HAVE_PASSWORD=true OC_SHARING_PUBLIC_WRITEABLE_SHARE_MUST_HAVE_PASSWORD=true

# --- API locale -------------------------------------------------------------------------------------------------------

# jeton <identifiant> : jeton d'une heure.
jeton() { opencloud auth-app create --user-name "$1" --expiration 1h 2>/dev/null | sed -n 's/^ *token: *//p'; }

# api <identifiant> <jeton> <méthode> <chemin> : corps lu sur l'entrée standard, s'il y en a un. Le jeton passe par un
# descripteur : il n'apparaît ni au journal ni dans la liste des processus.
api() {
  local corps=()
  [ "$3" = GET ] || corps=(-H 'Content-Type: application/json' --data-binary @-)
  curl -fsS --max-time 60 -K <(printf 'user = "%s:%s"\n' "$1" "$2") -X "$3" "${corps[@]}" "$API/$4"
}
admin() { api admin "$JETON_ADMIN" "$@"; }

# --- Adoption : un dossier déjà là, rempli par Samba ou par une instance perdue ---------------------------------------

# OpenCloud refuse de créer un espace là où un dossier existe. On met ce dossier de côté AVANT de lancer le serveur (une
# fois relevé, il garde le dossier en mémoire et refuse encore), on laisse créer l'espace, on remet le contenu. Rien n'est
# supprimé ; interrompue, l'adoption reprend au démarrage suivant.
ECARTE=

verser() { # <source> <cible> : déplace le contenu, sans jamais écraser
  local element nom
  while IFS= read -r -d '' element; do
    nom=$(basename "$element")
    [ "$nom" != .Trash ] || continue
    [ ! -e "$2/$nom" ] || nom="$nom (récupéré $(date +%F-%H%M%S))"
    mv "$element" "$2/$nom"
  done < <(find "$1" -mindepth 1 -maxdepth 1 -print0)
}

ecarter() { # <chemin relatif à la racine>
  [ -d "$RACINE/$1" ] || return 0
  mkdir -p "$COTE/$(dirname "$1")"
  if [ -d "$COTE/$1" ]; then verser "$RACINE/$1" "$COTE/$1"; rm -rf "${RACINE:?}/$1/.oc-nodes" "${RACINE:?}/$1/.oc-tmp"; rmdir "$RACINE/$1" 2>/dev/null || mv "$RACINE/$1" "$COTE/$1 (récupéré $(date +%F-%H%M%S))"
  else mv "$RACINE/$1" "$COTE/$1"; fi
  ECARTE=1
  dire "« $1 » existait déjà : mis de côté, son contenu sera remis."
}

remettre() { # <chemin relatif à la racine>
  local source=$COTE/$1 cible=$RACINE/$1 attribut
  [ -d "$source" ] || return 0
  # L'identité laissée par l'ancienne instance rendrait les dossiers invisibles, sans un mot au journal.
  while read -r attribut; do
    find "$source" -print0 | xargs -0r setfattr -h -x "$attribut" 2>/dev/null || true
  done < <(getfattr -R -h -P --absolute-names -m '^user\.oc\.' "$source" 2>/dev/null | grep '^user\.oc\.' | sort -u)
  find "$source" \( -name .oc-nodes -o -name .oc-tmp \) -prune -exec rm -rf {} +
  verser "$source" "$cible"
  rmdir "$source" 2>/dev/null || dire "« $1 » : l'ancienne corbeille reste dans $source."
  opencloud posixfs scan "$cible" >/dev/null 2>&1 || dire "ATTENTION : relevé de « $1 » en échec, il sera refait au prochain démarrage."
  dire "« $1 » : contenu remis."
}

# --- Amorçage ---------------------------------------------------------------------------------------------------------

premier_demarrage() {
  local mdp i
  mdp=$(opt '.mot_de_passe_admin // ""')
  [ -n "$mdp" ] || stop "option « mot_de_passe_admin » vide au premier démarrage (ou relancer \`box fichiers\`)."
  # Base neuve : l'index et les envois en cours d'une instance perdue ne valent plus rien, mais ne sont pas supprimés.
  for i in indexes uploads; do
    [ ! -d "$RACINE/$i" ] || { mkdir -p "$COTE/anciennes-metadonnees"; mv "$RACINE/$i" "$COTE/anciennes-metadonnees/$i-$(date +%F-%H%M%S)"; }
  done
  rm -rf "$AMORCES" /data/opencloud
  # `--insecure no` : sinon la commande pose la question et échoue en silence. Mot de passe par l'environnement, pas en argument.
  IDM_ADMIN_PASSWORD=$mdp opencloud init --insecure no --quiet >/dev/null || stop "initialisation d'OpenCloud en échec."
  dire "configuration créée."
}

a_mot_de_passe() { jq -e --arg q "$1" 'any(.personnes[]; .identifiant == $q and (.mot_de_passe // "") != "")' "$O" >/dev/null; }

# Disque remplacé par un neuf : les comptes sont dans la base, les espaces étaient sur l'ancien. `indexes` est créé par OpenCloud
# à son premier démarrage : absent, ce disque ne l'a jamais servi. Sans cela, l'App se dirait prête sans espace « Commun ».
disque_neuf() {
  local t i
  [ -f "$AMORCES/.commun" ] && [ ! -d "$RACINE/indexes" ] || return 0
  dire "disque de données neuf : les comptes restent, espaces à recréer."
  # Le partage réseau a pu y refaire des dossiers avant nous.
  ecarter espaces/commun; ecarter personnes/admin
  rm -f "$AMORCES/.commun"; touch "$AMORCES/.commun.en-cours"
  for t in "$AMORCES"/*; do
    [ -f "$t" ] || continue
    i=$(basename "$t"); ecarter "personnes/$i"; mv "$t" "$AMORCES/.$i.en-cours"
  done
}

# Un dossier sans témoin n'a pas été créé par cette instance. « .en-cours » : créé par elle, mais pas terminé.
ecarter_etrangers() {
  local i
  mkdir -p "$AMORCES"
  [ -f "$AMORCES/.commun" ] || [ -f "$AMORCES/.commun.en-cours" ] || { ecarter espaces/commun; ecarter personnes/admin; }
  for i in $(opt '.personnes[].identifiant'); do
    # Sans mot de passe, le compte ne sera pas créé : son dossier reste à sa place, visible par le réseau.
    [ -f "$AMORCES/$i" ] || [ -f "$AMORCES/.$i.en-cours" ] || ! a_mot_de_passe "$i" || ecarter "personnes/$i"
  done
  # Un dossier relevé avant d'être écarté reste dans la table des chemins, et son espace est refusé pour toujours (constaté
  # sur la 9.1.2). Cette table est un cache : le relevé du démarrage la refait depuis le disque.
  if [ -n "$ECARTE" ] || compgen -G "$AMORCES/.*.en-cours" >/dev/null; then
    find /data/opencloud/nats -type d -name 'KV_ids-storage-users*' -prune -exec rm -rf {} + 2>/dev/null || true
  fi
  ECARTE=
}

commun() {
  local id
  touch "$AMORCES/.commun.en-cours"
  id=$(admin GET 'v1.0/drives?$filter=driveType%20eq%20%27project%27' | jq -r '[.value[]? | select(.name == "Commun")][0].id // ""') || return 1
  if [ -z "$id" ]; then
    id=$(jq -n '{name: "Commun", driveType: "project"}' | admin POST v1.0/drives | jq -r '.id // ""')
    [ -n "$id" ] || return 1
  fi
  remettre espaces/commun
  # L'espace de l'administrateur naît tout seul à sa première requête.
  [ ! -d "$RACINE/personnes/admin" ] || remettre personnes/admin
  printf %s "$id" > "$AMORCES/.commun"
  rm -f "$AMORCES/.commun.en-cours"
  dire "espace « Commun » créé."
}

personne() { # <identifiant>
  local qui=$1 uid essai jeton_qui
  uid=$(admin GET v1.0/users | jq -r --arg q "$qui" '[.value[]? | select(.onPremisesSamAccountName == $q)][0].id // ""') || return 1
  # OpenCloud crée le compte, puis pose son mot de passe, puis son rôle : coupé entre deux, le compte est inutilisable et le
  # reste. « .compte » : création commencée par l'App, jamais finie ; rien n'y est encore rangé, elle se refait en entier.
  if [ -z "$uid" ] || [ -f "$AMORCES/.$qui.compte" ]; then
    if ! a_mot_de_passe "$qui"; then
      dire "ERREUR : « $qui » n'a pas de mot de passe, compte non créé (relancer \`box fichiers\`)."; return 1
    fi
    [ -z "$uid" ] || admin DELETE "v1.0/users/$uid" </dev/null >/dev/null || return 1
    touch "$AMORCES/.$qui.compte"
    uid=$(jq --arg q "$qui" '.personnes[] | select(.identifiant == $q) | {onPremisesSamAccountName: .identifiant,
            displayName: .nom, passwordProfile: {password: .mot_de_passe}}' "$O" | admin POST v1.0/users | jq -r '.id // ""')
    [ -n "$uid" ] || return 1
    rm -f "$AMORCES/.$qui.compte"
  fi
  touch "$AMORCES/.$qui.en-cours"
  # L'espace privé ne naît qu'à la première lecture de ses espaces par la personne elle-même.
  jeton_qui=$(jeton "$qui"); [ -n "$jeton_qui" ] || return 1
  for essai in 1 2 3 4 5 6; do
    if api "$qui" "$jeton_qui" GET v1.0/me/drives | jq -e 'any(.value[]?; .driveType == "personal")' >/dev/null && [ -d "$RACINE/personnes/$qui" ]; then break; fi
    [ "$essai" != 6 ] || return 1
    sleep 5
  done
  remettre "personnes/$qui"
  if ! admin GET "v1beta1/drives/$(cat "$AMORCES/.commun")/root/permissions" | jq -e --arg u "$uid" 'any(.value[]?; .grantedToV2.user.id? == $u)' >/dev/null; then
    jq -n --arg u "$uid" --arg r "$ROLE_EDITEUR" '{recipients: [{objectId: $u, "@libre.graph.recipient.type": "user"}], roles: [$r]}' \
      | admin POST "v1beta1/drives/$(cat "$AMORCES/.commun")/root/invite" >/dev/null || return 1
  fi
  mv "$AMORCES/.$qui.en-cours" "$AMORCES/$qui"
  dire "« $qui » : compte, espace privé et accès à « Commun » prêts."
}

a_creer() { local i; [ -f "$AMORCES/.commun" ] || return 0; for i in $(opt '.personnes[].identifiant'); do [ -f "$AMORCES/$i" ] || return 0; done; return 1; }

amorcer() {
  local i echecs=0
  a_creer || return 0
  # La page répond avant que tous les services soient levés.
  for i in $(seq 30); do JETON_ADMIN=$(jeton admin) && [ -n "$JETON_ADMIN" ] && break; sleep 3; done
  [ -n "$JETON_ADMIN" ] || { dire "ERREUR : pas de jeton d'administration, comptes non créés."; return 1; }
  [ -f "$AMORCES/.commun" ] || commun || { dire "ERREUR : espace « Commun » non créé, repris au prochain démarrage."; return 1; }
  for i in $(opt '.personnes[].identifiant'); do
    [ -f "$AMORCES/$i" ] || personne "$i" || { dire "ERREUR : « $i » non terminé, repris au prochain démarrage."; echecs=1; }
  done
  return $echecs
}

surveillance_suffisante() {
  local dossiers limite
  dossiers=$(find "$RACINE" -type d 2>/dev/null | wc -l) limite=$(cat /proc/sys/fs/inotify/max_user_watches)
  [ $((dossiers * 100)) -lt $((limite * 80)) ] || dire "ATTENTION : $dossiers dossiers pour $limite surveillés au plus ; au-delà, un fichier posé par le réseau n'apparaît dans OpenCloud qu'au redémarrage."
}

# --- Vie du serveur ---------------------------------------------------------------------------------------------------

SERVEUR=
arreter_serveur() {
  [ -n "$SERVEUR" ] || return 0
  kill -TERM "$SERVEUR" 2>/dev/null || true
  for _ in $(seq 40); do kill -0 "$SERVEUR" 2>/dev/null || break; sleep 1; done
  kill -KILL "$SERVEUR" 2>/dev/null || true
  wait "$SERVEUR" 2>/dev/null || true
  SERVEUR=
}
trap 'arreter_serveur; exit 0' TERM INT

attendre_disque() {
  [ ! -f "$TEMOIN" ] || return 0
  touch "$ATTENTE"
  dire "disque de données absent ($TEMOIN introuvable) : en attente, rien n'est écrit ailleurs."
  until [ -f "$TEMOIN" ]; do sleep 10 & wait $!; done
  dire "disque de données retrouvé."
}

servir() {
  mkdir -p "$RACINE"
  local sonde; sonde=$(mktemp -p "$RACINE" .essai.XXXXXX)
  setfattr -n user.box.essai -v 1 "$sonde" 2>/dev/null || { rm -f "$sonde"; stop "$DISQUE ne garde pas les attributs étendus : il faut un disque en ext4."; }
  rm -f "$sonde"
  [ -f /data/config/opencloud.yaml ] || premier_demarrage
  disque_neuf
  ecarter_etrangers
  opencloud server & SERVEUR=$!
  rm -f "$ATTENTE"
  local pret=
  for _ in $(seq 180); do
    kill -0 "$SERVEUR" 2>/dev/null || stop "OpenCloud s'est arrêté au démarrage (journal ci-dessus)."
    if curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:9200/ 2>/dev/null; then pret=1; break; fi
    sleep 1
  done
  [ -n "$pret" ] || stop "OpenCloud ne répond pas après 3 minutes."
  if amorcer; then dire "prêt : $ADRESSE, $(opt '.personnes | length') personne(s)."; else dire "en marche ($ADRESSE), mais préparation incomplète."; fi
  surveillance_suffisante &
  while [ -f "$TEMOIN" ]; do
    kill -0 "$SERVEUR" 2>/dev/null || { wait "$SERVEUR" || true; stop "OpenCloud s'est arrêté tout seul."; }
    sleep 10 & wait $!
  done
  dire "disque de données disparu : OpenCloud arrêté."
  arreter_serveur
}

while true; do attendre_disque; servir; done
