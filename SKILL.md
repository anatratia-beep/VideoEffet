---
name: videoeffet
description: Créer et contrôler un montage vidéo original à partir de fichiers utilisateur, prompts, effets cinématiques, graphiques animés, sous-titres et plans JSON. Utiliser pour les publicités, présentations produit et vidéos face caméra.
---

# VideoEffet

Utiliser le moteur local Python + FFmpeg, sans dépendance à Claude ni à une API payante. Seuls les fichiers fournis et autorisés peuvent être utilisés.

1. Examiner la vidéo avec `python engine.py probe SOURCE`. Vérifier durée, orientation, pistes audio et droits des médias.
2. Consulter le catalogue courant: `python engine.py list`. Sélectionner un effet existant et ses paramètres; ne pas inventer de fonctions ou de médias.
3. Construire un plan JSON `{"effects":[{"type":"quick-punch","start":1,"end":3,"params":{"zoom":1.3}}]}`. Les temps sont relatifs à la source, en secondes. L'ordre du plan est l'ordre de composition. Les chemins médias sont dans `--root`.
4. Vérifier les dépendances: `mask` exige un masque vidéo ou un modèle MediaPipe compatible; `face` exige OpenCV; `audio` exige la piste source; `assets` exige les images ou clips de l'utilisateur.
5. Pour les instructions calées sur une phrase, utiliser les timestamps existants ou `workflow.py transcribe` avec un modèle local; voir [skills/captions/SKILL.md](skills/captions/SKILL.md).
6. Faire un aperçu `python engine.py preview SOURCE CHECK.png --plan PLAN --time SECONDE --short-side 360`. Vérifier notamment le visage, les limites de l'image, les libellés, la couleur et le timing. Utiliser plusieurs instants si nécessaire.
7. Rendre vers un nouveau fichier avec `python engine.py render SOURCE SORTIE.mp4 --plan PLAN --short-side 1080 --fps 30`. Ne jamais écraser une sortie ou l'original.
8. Signaler toute détection manquante (champ `skipped`) et vérifier le rendu avant livraison. Ne pas annoncer une qualité identique à un modèle tiers ou une segmentation fiable sans évaluation.

Workflows dédiés: [publicités](skills/product-ad/SKILL.md), [face caméra](skills/talking-head/SKILL.md), [motion graphics](skills/motion-graphics/SKILL.md), [détourage](skills/depth-compositing/SKILL.md), [sous-titres](skills/captions/SKILL.md), [retiming](skills/retiming/SKILL.md).
