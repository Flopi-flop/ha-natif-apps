# Cohere Transcribe

Reconnaissance vocale en français pour Assist, faite sur la box : aucun son ne part à l'extérieur. Conçue pour la puce
graphique Intel d'un N150 ; sans elle, l'App marche sur le processeur, plus lentement.

- **Premier démarrage** : le modèle est téléchargé (1,4 Go, ou 0,4 Go pour `nano`) et vérifié. Une coupure est reprise.
- **Branchement** : Home Assistant propose l'intégration Wyoming tout seul (`box voix` l'accepte et règle l'assistant).
- **Contrôle** : une phrase d'essai toutes les 10 minutes ; si elle n'est plus comprise, l'App est relancée (option « Surveillance »).
- **Sauvegardes** : le modèle n'y est pas, il se retélécharge.

Modèle : [Cohere Transcribe 2](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) (licence Apache 2.0),
converti par [handy-computer](https://huggingface.co/handy-computer). Moteur : transcribe.cpp (licence MIT).
