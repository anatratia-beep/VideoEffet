# Architecture pour un studio Web

Frontend existant → API JSON → validation catalogue → file des jobs → worker FFmpeg/Pillow/NumPy → stockage privé → lecture des résultats.

## Prototype
- `engine.py`: CLI, normalisation, sources, décodage en flux, boucle de composition, encodeur.
- `effects/library.py`: registre des effets, primitives graphiques, masques et fonctions de caméra. `effects/catalog.json` généré depuis le registre.
- `workflow.py`: transcription locale optionnelle et plans de sous-titres.
- `retime.py`: changement de cadence par segments, audio compris.
- `api.py`: API authentifiée de prototype, un seul worker; fichiers placés dans une racine privée par votre studio.
- `tests/`: smoke tests de chaque effet + exemples MP4, export, masque, retiming et validation.

Le moteur traite les frames progressivement au lieu de conserver tous les masques d'un long clip en mémoire. Une carte média est chargée lors de l'activation de l'effet. Les effets exigeant un masque ou un média refusent une entrée manquante plutôt que d'inventer le contenu. L'alpha et les coordonnées de visage sont transformés lors des zooms; les effets qui reconstruisent la composition peuvent invalider le masque.

## API de développement

```bash
python -m pip install -r requirements-api.txt
export VIDEOEFFET_MEDIA_ROOT=/chemin/stockage-prive
export VIDEOEFFET_TOKEN=un-secret-long-aleatoire
uvicorn api:app --host 127.0.0.1 --port 8080
```

Les requêtes nécessitent `Authorization: Bearer <secret>`. Le token est serveur-à-serveur, jamais embarqué dans le frontend.

- `GET /v1/effects`: catalogue.
- `POST /v1/validate`: plan et source.
- `POST /v1/jobs`: démarre le rendu et retourne un identifiant; `preview_time` permet une image.
- `GET /v1/jobs/{id}`: statut et résultat relatif à la racine média.

Corps de job:
```json
{"source":"uploads/clip.mp4","short_side":720,"aspect":"9:16","fps":30,"plan":{"effects":[{"type":"quick-punch","start":0,"end":2,"params":{"zoom":1.2}}]}}
```

Pour activer la vision, installer les dépendances, configurer les modèles optionnels sur le serveur (`VIDEOEFFET_FACE_MODEL`, `VIDEOEFFET_SEGMENT_MODEL`) et demander `track:true` ou des effets qui nécessitent un masque. Un masque externe est possible via `mask_video`.

## Avant de publier en production
Le prototype ne fournit ni téléversement, ni authentification utilisateur individuelle, ni stockage durable des états, ni téléchargement public. Ne pas exposer directement à Internet. Placer les médias dans une racine inaccessible aux tiers, limiter taille/temps des requêtes et fichiers, isoler FFmpeg et les modèles dans un conteneur sans réseau, interdire liens symboliques modifiables, quotas CPU/RAM/disque, appliquer mises à jour de sécurité, ajouter une vraie file persistante, identifiants de fichiers/signatures, suppression à échéance, droits par utilisateur, logs et monitoring. Tester les modèles avec de vraies vidéos (peaux, coiffures, éclairages, mouvements, multi-personnes). Profiler les rendus 1080p/4K et vérifier licences et codecs.

Un Cloudflare Worker peut être une façade d'API, mais le rendu Python/FFmpeg long doit s'exécuter sur un worker de calcul compatible; ne pas supposer que l'hébergement statique du studio suffit.
