# Étude comparative préalable — 28 décembre 2026

## Référence examinée
[Vibha-Ramprakash/claude-video-effects](https://github.com/Vibha-Ramprakash/claude-video-effects): README, SKILL.md, dépendances, installation et transcription, structure et fonctions du moteur de rendu principal (environ 161 Ko). Le README et SKILL décrivent 56 effets de départ. Le moteur utilise un premier passage de segmentation et localisation du visage en basse résolution, puis un second passage pour composer images, masques et animations à la résolution finale. Les timestamps de parole utilisent une transcription optionnelle; l'audio source est remuxé/réencodé. Le système permet un plan temporel et des captures de vérification. Aucun test comparatif côte à côte du rendu tiers n'a été exécuté.

**Licence incohérente lors des lectures:** le README consulté indiquait PolyForm Shield, tandis que le fichier LICENSE lu directement indiquait PolyForm Noncommercial 1.0.0 et excluait l'usage commercial. Ne pas dépendre de la licence de ce projet. Aucun code, fichier modèle, police, image, vidéo ou template du projet de référence n'est intégré à VideoEffet.

## Choix pour approfondir et améliorer

| Référence | Idée étudiée | Décision |
|---|---|---|
| [MoviePy](https://github.com/Zulko/moviepy) (MIT) | Composition programmable, découpage | API d'effets réutilisables; décodage direct FFmpeg pour limiter les couches |
| [OpenCV Zoo](https://github.com/opencv/opencv_zoo) | Détection de visage YuNet; licence MIT du modèle spécifique | Modèle fourni par l'opérateur, pas de poids redistribués |
| [MediaPipe](https://github.com/google-ai-edge/mediapipe) | Masques de premier plan | Backend local optionnel; alternative matte vidéo |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Transcription et alignement de mots | Modèle local explicite; pas d'installation silencieuse |
| [MakeMyClip](https://github.com/MakeMyClip/editor) | Montage piloté par agents, export / CLI et timeline | Workflow transcript et plan JSON; export interchange futur |
| [ClipForge](https://github.com/Juandr0322/clipforge) | Proxy, cadrage court, validation API, révision | Prévisualisation basse définition et API séparée |
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Timeline échangeable | Évaluer un export OTIO futur |
| [Natron](https://github.com/NatronGitHub/Natron) | Compositing par graphes | Pipeline de couches et paramètres; ne pas importer le logiciel |

Toutes ces références sont des pistes d'architecture, non du code copié. La licence de chaque modèle, codec, police et dépendance doit être vérifiée avant distribution.

## Correspondance fonctionnelle, 56 familles de référence
Les identifiants de référence sont donnés pour faciliter la comparaison, non pour revendiquer l'identité visuelle. **C** = objectif couvert par un effet original, **A** = approximation ou combinaison, **P** = partielle / fonction spécialisée non reproduite. Les effets exigeant vision ont été vérifiés avec un masque/visage synthétique; la détection automatique réelle reste à tester.

| Famille de référence | VideoEffet | Niveau |
|---|---|---|
| noise | card-stack | A |
| lineup | media-lineup | C |
| locked-on | face-focus | C (vision) |
| orbit | satellite-cards | C (masque + média) |
| lean-in | quick-punch | C |
| backdrop-word | rear-title | C (masque) |
| spotlight | subject-light, radial-rays | C (masque) |
| the-bill | receipt-card | C |
| moody | contrast-grade, warm-grade, teal-orange | C |
| swipe | grade-wipe | C |
| todo | task-board | C |
| comment-box | comment-card | A (interface générique originale) |
| tap | follow-action | A |
| pause-point | freeze-note + sketch-arrow | C |
| uninstall | glitch-slices + impact-seal | A |
| reel-frame | social-frame | A |
| shortcut-rain | symbol-rain | A |
| reject-stamp | impact-seal | C |
| countdown-flip | flip-clock | P (compte à rebours, pas de charnière 3D) |
| rabbit-hole | tunnel-echo | A |
| cover-star | magazine-cover | C |
| scribble | sketch-arrow + ink-draw | A |
| glass-widgets | frosted-dashboard + glass-stat | A |
| red-collage | duotone-poster | A |
| split-headline | headline-split | C |
| pastel-word | pastel-grade + rear-title | A |
| check-pills | technical-grid + task-board | A |
| timeline | edit-timeline | C |
| headline-box | headline-banner + quick-punch | C |
| profile-wall | media-wall + number-rise | C |
| tier-list | rank-board | A |
| broll-split | split-media + promo-price | C (vidéo réelle en incrustation) |
| phone-fan | media-fan | C |
| dot-reveal | dot-mosaic | A |
| headline-wall | headline-stack | A |
| checklist | task-board | C |
| liquid-glass-graph | frosted-dashboard + line-chart | A |
| carousel-spin | media-carousel | A (perspective 2D, pas vraie scène 3D) |
| match-cut | media-matchcut | A |
| apple-toggles | switch-board | A (design générique) |
| led-sign | neon-sign | C |
| slow-push | slow-push + soft-focus | C |
| over-the-shoulder-zoom | corner-focus + frosted-dashboard | A |
| messages | message-stack | A (design générique) |
| place-in-grid | gallery-grid + picture-in-picture | A |
| tape-label | label-tape | C |
| select-resize | selection-box | C |
| wave-trim | waveform | P (visualisation audio réelle, sans animation de coupe de silences) |
| huge-strike | crossout | C |
| crayon-write | ink-draw | A |
| fan-build | media-fan | C |
| fire-word | title-glow + floating-sparks | A (lueur/particules, pas simulation réelle de flamme) |
| knockout-text | text-cutout | C |
| logo-pop | brand-orbit | A |
| confetti-slam | confetti-burst + kinetic-title | C |
| speed-ramp | retime.py + speed-indicator | C (retiming par segments; pas de flou directionnel dédié) |

## Limites et priorités
- Optimiser la protection du visage et la segmentation pour les mouvements, cheveux et occlusions. Les opérateurs de cadrage travaillent sur un seul visage principal. Le modèle doit être évalué sur de vrais rushs.
- Fournir easing plus riches, trajectoires 3D réelles, motion blur, sons originaux et prévisualisations animées, avec contrôle qualité.
- Tester chaque effet à 1080p/4K sur diverses orientations, comparer latence, RAM, qualité et synchronisation. Ne pas déclarer VideoEffet supérieur sur la seule base du nombre de presets.
- Construire export timeline, UI studio, vraie queue de rendu et déploiement isolé. Aucun abonnement IA n'est requis par le moteur, mais le serveur et les ressources ont un coût.
