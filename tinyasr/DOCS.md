# TinyASR

Reconnaissance vocale en français pour Assist, faite sur la box : aucun son ne part à l'extérieur. Légère : elle tourne sur le
processeur, sans puce graphique.

- **Premier démarrage** : le modèle est téléchargé (moins de 40 Mo) et vérifié. Ensuite, plus besoin d'Internet.
- **Noms de la maison** : l'App relit toutes les 15 minutes les pièces, les alias, les appareils exposés à l'assistant et les personnes, pour
  mieux les reconnaître. Le moteur en retient 256 ; au-delà, le journal cite les premiers laissés de côté.
- **Branchement** : Home Assistant propose l'intégration Wyoming tout seul (`box voix` l'accepte et règle l'assistant).
- **Contrôle** : une phrase d'essai toutes les 10 minutes ; si elle n'est plus comprise, l'App est relancée (option « Surveillance »).
- **Sauvegardes** : le modèle n'y est pas, il se retélécharge.

## Licence

[TinyASR](https://huggingface.co/TelegramMessenger/TinyASR) est sous GPL-3.0 (`LICENSE`). `tinyasr-serveur` est compilé depuis
[dkaraush/tinyasr](https://github.com/dkaraush/tinyasr), révision `39021c5372df3d311c9968583c60331e03ab097b`, avec `serveur.rs` (joint, à placer dans
`src/bin/`) et `MAX_PHRASES` porté de 32 à 256 dans `src/context.rs` :
`cargo build --release --bin serveur --target x86_64-unknown-linux-musl`.
