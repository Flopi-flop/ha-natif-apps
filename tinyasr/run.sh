#!/bin/sh
# Télécharge le modèle au premier démarrage, puis lance le serveur.
set -eu
export MODELES=/data/modeles
mkdir -p "$MODELES"

# prendre <empreinte du fichier décompressé> <fichier> <adresse .gz> : le nom définitif n'est donné qu'à un fichier vérifié.
prendre() {
  if [ -f "$MODELES/$2" ]; then
    echo "$1  $MODELES/$2" | sha256sum -c --status && return 0
    echo "$2 abîmé, effacé." >&2; rm "$MODELES/$2"
  fi
  echo "Téléchargement de $2 (une seule fois)…"
  curl -fsSL --retry 5 -o "$MODELES/$2.gz" "$3" || { echo "Téléchargement interrompu." >&2; exit 1; }
  gunzip -c "$MODELES/$2.gz" > "$MODELES/$2.part" || { rm -f "$MODELES/$2.gz" "$MODELES/$2.part"; echo "$2 abîmé, effacé." >&2; exit 1; }
  rm "$MODELES/$2.gz"
  echo "$1  $MODELES/$2.part" | sha256sum -c --status || { rm "$MODELES/$2.part"; echo "$2 abîmé, effacé." >&2; exit 1; }
  mv "$MODELES/$2.part" "$MODELES/$2"
}
prendre 18d414e8063fc51930fde88790432d1072043f8a23962c494371471d3cdbb4dc fr-de.tzf \
  https://huggingface.co/TelegramMessenger/TinyASR/resolve/main/models/fr-de.tzf.gz
prendre f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31 silero_vad.onnx \
  https://raw.githubusercontent.com/dkaraush/tinyasr/39021c5372df3d311c9968583c60331e03ab097b/models/silero_vad.onnx.gz
exec python -u /serveur.py
