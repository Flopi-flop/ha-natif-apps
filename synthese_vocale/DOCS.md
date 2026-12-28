# Synthèse vocale

La voix de l'assistant, en français, fabriquée sur la box : aucun texte ne part à l'extérieur. Elle tourne sur le processeur, avec
environ 350 Mo de mémoire.

| Moteur | Pour qui | Voix |
|---|---|---|
| **NeuTTS Mini 1** (par défaut) | tous les clients, rien à créer | `camille` (par défaut), `chloe`, `louis` |
| **Phonon 40M** | usage personnel seulement (licence non commerciale) | `solene` (par défaut), `noemie`, `augustin`, `jules`, `lucien` |

- **Phonon** : créer un compte Hugging Face, accepter les conditions de
  [phonon-40m-fr](https://huggingface.co/gradium/phonon-40m-fr), créer un jeton de lecture et le mettre dans l'option « Jeton Hugging Face ».
- **Lecture longue** : chaque voix existe aussi en « (lecture) », avec une vraie pause entre deux lignes.
- **Premier démarrage** : 80 Mo à télécharger, vérifiés. Ensuite, plus besoin d'Internet.
- **Branchement** : Home Assistant propose l'intégration Wyoming tout seul (`box voix` l'accepte et règle l'assistant).
- **Contrôle** : un mot d'essai toutes les 10 minutes ; sans son, l'App est relancée (option « Surveillance »).
- **Sauvegardes** : les modèles n'y sont pas, ils se retéléchargent.

Modèles : [NeuTTS Mini 1](https://huggingface.co/neuphonic/neutts-mini-1) de Neuphonic (NeuTTS Open License 1.1 : usage commercial permis sous
1 million de dollars de chiffre d'affaires annuel ; ses statistiques d'usage sont coupées) et Phonon 40M de Gradium (CC BY-NC 4.0).
