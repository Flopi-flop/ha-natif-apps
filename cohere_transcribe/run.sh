#!/bin/sh
# Télécharge le modèle choisi au premier démarrage, puis lance le serveur.
set -eu

HF=https://huggingface.co/handy-computer
case $(jq -r .modele /data/options.json) in
  nano) SHA=b4777c482d026ef4f9b9df26692e41abf0a214cf4324ebbee86756e97c16286f
        URL=$HF/cohere-transcribe-2.0-nano-gguf/resolve/e964315c3683c5c767418452ccce0819f455ac11/cohere-transcribe-2.0-nano-Q5_K_M.gguf ;;
  *)    SHA=27ce7f9d9a69bf00353e8d69a17a4a79f070fad993a3e836ab76514589da8890
        URL=$HF/cohere-transcribe-2.0-gguf/resolve/c5ee570b152bafdede71a08da15a10526d889209/cohere-transcribe-2.0-Q4_K_M.gguf ;;
esac
MODELE=/data/$SHA.gguf

if [ ! -f "$MODELE" ]; then
  find /data -name '*.gguf*' ! -name "$SHA*" -delete
  echo "Téléchargement du modèle (une seule fois)…"
  # Une coupure garde le début, repris au démarrage suivant. Le nom définitif n'est donné qu'à un fichier vérifié.
  curl -fsSL --retry 5 --retry-all-errors -C - -o "$MODELE.part" "$URL" || { echo "Téléchargement interrompu." >&2; exit 1; }
  echo "$SHA  $MODELE.part" | sha256sum -c --status || { rm "$MODELE.part"; echo "Modèle abîmé, effacé." >&2; exit 1; }
  mv "$MODELE.part" "$MODELE"
fi
exec python -u /serveur.py "$MODELE"
