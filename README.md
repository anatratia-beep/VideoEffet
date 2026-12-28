# VideoEffet

Bibliothèque originale de skills vidéo pour un moteur de montage automatisé, conçue pour être pilotée par un assistant ou un studio web.

## Objectif
Définir des effets réutilisables, avec des paramètres normalisés et un plan de montage JSON. Le rendu des effets sera implémenté progressivement avec FFmpeg, OpenCV et éventuellement MediaPipe. Ce dépôt ne contient pas le code de Vibha-Ramprakash/claude-video-effects.

## Structure
- `SKILL.md` : instructions et workflow de la skill
- `effects/catalog.json` : définitions d'effets et paramètres
- `examples/plan.json` : exemple de montage
- `docs/ARCHITECTURE.md` : intégration envisagée dans un studio web

## Exemple de commande
```
/videoeffet orbit --start 3 --end 6 --count 5
```

## Plan JSON
```json
{"effects":[{"type":"orbit","start":3,"end":6,"params":{"count":5}}]}
```

## Statut
Scaffold de spécification uniquement : aucun rendu n'est encore implémenté. Ne pas annoncer les effets comme fonctionnels avant les tests.

## Référence et licences
Inspiré du concept de skills pour le montage vidéo, sans reprise de code ni d'assets propriétaires. Le dépôt [claude-video-effects](https://github.com/Vibha-Ramprakash/claude-video-effects) est sous PolyForm Shield 1.0.0, et sa réutilisation dans un produit peut être restreinte. Chaque bibliothèque, police, modèle et asset ajouté ici doit avoir une licence vérifiée.
