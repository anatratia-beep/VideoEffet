---
name: videoeffet
description: Planifier des effets de montage vidéo réutilisables à partir de commandes naturelles et de plans JSON. Utiliser pour une demande de zoom, texte animé, effet autour d'une personne, écran partagé ou transition.
---

# VideoEffet Skill

Cette version définit uniquement la planification. Ne pas prétendre générer une vidéo si aucun moteur de rendu n'est installé.

## Entrée
- Vidéo source (chemin de fichier autorisé)
- Effet choisi dans `effects/catalog.json`
- Début et fin (en secondes), ainsi que les paramètres
- Assets utilisateur, si nécessaires

## Workflow
1. Vérifier que la vidéo, l'effet et la plage temporelle sont valides.
2. Produire un plan JSON ayant une clé `effects` contenant des objets `type`, `start`, `end`, `params`.
3. Vérifier les paramètres selon `effects/catalog.json`, signaler les éléments manquants et éviter d'inventer des assets.
4. Avant tout rendu : vérifier les outils de rendu disponibles, la licence des assets, les ressources serveur et la compatibilité des effets.
5. Ne pas modifier le fichier original et toujours demander une vérification visuelle du résultat rendu.

## Exemple
```json
{"effects":[{"type":"spotlight","start":0,"end":3,"params":{"intensity":0.7}},{"type":"broll-split","start":3,"end":7,"params":{"broll":"uploads/demo.mp4","layout":"top-bottom"}}]}
```

## Commandes suggérées
- `/videoeffet spotlight de 0 à 3 secondes`
- `/videoeffet orbit de 3 à 6 secondes avec 5 images`
- `/videoeffet broll-split de 3 à 7 secondes`

Les fonctionnalités visuelles sont des objectifs d'implémentation et non des fonctions opérationnelles dans ce scaffold.
