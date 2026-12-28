#!/bin/sh
# Télécharge le moteur choisi au premier démarrage, puis lance le serveur.
set -eu
umask 077

option() { jq -r --arg c "$1" '.[$c] // ""' /data/options.json; }
MOTEUR=$(option moteur)
VOIX=$(option voix)
JETON=$(option jeton_huggingface)
MODELE=/data/modeles/$MOTEUR
mkdir -p "$MODELE"

# prendre <empreinte> <fichier> <adresse> : rien à refaire si le fichier est là ; le nom définitif n'est donné qu'à un fichier vérifié.
prendre() {
  [ ! -f "$MODELE/$2" ] || return 0
  mkdir -p "$(dirname "$MODELE/$2")"
  echo "Téléchargement de $2 (une seule fois)…"
  # Le jeton passe par l'entrée standard : il n'apparaît ni au journal ni dans la liste des processus.
  { [ -z "$JETON" ] || [ "$MOTEUR" != phonon ] || printf 'header = "Authorization: Bearer %s"\n' "$JETON"; } \
    | curl -fsSL --retry 5 -K - -o "$MODELE/$2.part" "$3" \
    || { [ "$MOTEUR" != phonon ] || echo "Phonon : conditions à accepter sur https://huggingface.co/gradium/phonon-40m-fr et jeton de lecture valable à donner dans les options." >&2
         echo "Téléchargement interrompu." >&2; exit 1; }
  echo "$1  $MODELE/$2.part" | sha256sum -c --status || { rm "$MODELE/$2.part"; echo "$2 abîmé, effacé." >&2; exit 1; }
  mv "$MODELE/$2.part" "$MODELE/$2"
}

case $MOTEUR in
  neutts)
    # Copie de neuphonic/neutts-mini-1 (révision 0d00c58) jointe à notre dépôt avec sa licence : aucun compte à créer chez le client.
    DEPOT=${DEPOT_NEUTTS:-https://github.com/Flopi-flop/ha-natif-apps/releases/download/neutts-mini-1}
    prendre ec547e9ac8d964987062919bbc89c9d5145ca7190f8dd7f517041ec6805ee574 config.json "$DEPOT/config.json"
    prendre 03385d49ed39ff33cb560cb996b4d687c2bd504d9f9cc4bc1e829ee6deb7c119 neutts-backbone-q8_0.gguf "$DEPOT/neutts-backbone-q8_0.gguf"
    prendre 3d08dd4dc9ba827b15aa14dc6e3f84bf5fee78d72f4e70ceb204090025bdc72d neutts-decoder-q8_0.gguf "$DEPOT/neutts-decoder-q8_0.gguf"
    ;;
  phonon)
    HF=https://huggingface.co/gradium/phonon-40m-fr/resolve/dfb11c3a9bf695b4276d3fa6a79c99030e96813e
    prendre 5915619c48c42faac1c5cb3d1526d1d90a18d21422addfd10db1c811a1466bb5 config.json "$HF/config.json"
    prendre a5e8c6060bf927ed367314f21355148fdf4acff6fadb94e49c86bc7182449433 tokenizer.json "$HF/tokenizer.json"
    prendre 6ff32b815a8325c2989b1b140794cb18ec4ffabda8fc80df955fa336cd58b162 tokenizer.model "$HF/tokenizer.model"
    prendre 5582f05aae9bd8fffcdf19782e5ca4c14a9c15c2233d9be6bd98e656762f5c97 model.q8.gguf "$HF/model.q8.gguf"
    HF=https://huggingface.co/gradium/phonon-voices/resolve/6eb682034a8b7ddf8b0cc14664975b93f1bcb403/voices
    prendre fbed904e1c25c3410db4adc28b8e27686c9fd9d61353a02a23bcd1a6da054280 voices/Solene.safetensors "$HF/YhIHaAfQ0cQPDV9R.safetensors"
    prendre 9f575447f6908727214c2a855e0e33a7c316e9360a0d8b66c6ccaa8f6e15dade voices/Noemie.safetensors "$HF/FXxJ9mANRq6BCTX5.safetensors"
    prendre 0106f9a0d53685471695a76827f7912e6c890f21fea10b5e5160379da38ffe5b voices/Augustin.safetensors "$HF/Tek4tJXiX6_yvXq7.safetensors"
    prendre 16c1df0d46be869159d4a40c81b888eaa8dbc494045e57b24d293384149f008e voices/Jules.safetensors "$HF/YKeBw3OV1RgpdhLh.safetensors"
    prendre 4f7f904c976c0b493e9d42654dc81d4f9e686b986fbb3a7d511a7dcc41c7dea6 voices/Lucien.safetensors "$HF/LIv4NaG8ay4Mhqtd.safetensors"
    [ -n "$VOIX" ] || VOIX=solene
    ;;
esac

# Une fois les fichiers sur place, le serveur n'a plus besoin du jeton ni d'Internet. NEUTTS_TELEMETRY : pas de statistiques à l'éditeur.
export MOTEUR MODELE VOIX HF_HUB_OFFLINE=1 NEUTTS_TELEMETRY=0
unset JETON
exec python -u /serveur.py
