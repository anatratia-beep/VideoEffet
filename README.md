# VideoEffet — moteur vidéo indépendant

Moteur de postproduction original pour assistants IA et studios web. Il n'utilise aucun code, modèle, police, exemple ou asset propriétaire du dépôt de Vibha Ramprakash. Les rendus sont déterministes et ne nécessitent ni Claude ni API IA payante.

## État de la version 0.2.0

- 88 effets et presets visuels enregistrés, chacun testé sur des images synthétiques (dimensions et modification réelle des pixels).
- Rendu vidéo MP4 H.264, audio source réencodé AAC, empilement chronologique, aperçu PNG, images et B-roll vidéo, formats source/9:16/16:9/1:1.
- Masque vidéo externe testé; segmentation MediaPipe et détection OpenCV/YuNet facultatives, non validées sur des personnes réelles dans cet environnement. Les modèles IA ne sont pas inclus.
- API privée de prototype avec jeton, file de tâches bornée et validation de chemins; pas un service Internet multi-tenant prêt pour production.
- Sous-titres par groupes de mots et recherche de phrases à partir de timestamps; transcription locale optionnelle non testée avec un vrai modèle.
- Outil séparé de retiming audio/vidéo par vitesse progressive, testé sur média synthétique.
- La qualité visuelle professionnelle, les performances 1080p/4K et tous les équivalents exacts ne sont pas certifiés. Voir [benchmark](docs/BENCHMARK.md).

## Catalogue vidéo interactif

- Le catalogue est prêt pour GitHub Pages : dans Settings → Pages, choisir Deploy from a branch, `main` et `/docs`. Le site peut aussi être servi par tout hébergeur statique.
- [Fichiers du catalogue](docs/catalogue/) : démonstrations MP4 originales, filtres, favoris, prompts et plans JSON.
- Régénérer : `python tools/build_catalogue.py && python tools/build_catalogue_data.py`. Les démonstrations utilisent une scène illustrative, un masque et des coordonnées de visage contrôlés, des visuels et mesures synthétiques. Elles ne valident pas la détection automatique ou une qualité photoréaliste.

## Installation

Python 3.10–3.12 recommandé, FFmpeg et ffprobe sur le PATH, DejaVu Sans (polices système). Sous Linux, installer par exemple le paquet système fonts-dejavu-core. Si la police n'est pas trouvée, installer DejaVu Sans avant le rendu.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python engine.py list
python -m unittest discover -s tests -v
```

## Rendu

Placer la source vidéo et les éventuels assets (images/vidéo) dans le dossier de travail autorisé. Ne jamais écraser le média original.

```bash
python engine.py probe demo.mp4
python engine.py preview demo.mp4 preview.png --plan examples/plan.json --time 1.5 --short-side 360
python engine.py render demo.mp4 final.mp4 --plan examples/plan.json --short-side 1080 --aspect 9:16 --fps 30
```

Adopter un seul répertoire de médias avec `--root /chemin/autorise`; source, sortie et assets sont relatifs à cette racine (ou chemins absolus dans la racine en CLI). Le fichier plan est un JSON explicite. Liste de paramètres et dépendances : [catalogue](effects/catalog.json).

Résolutions disponibles (petit côté): 180, 240, 360, 480, 720, 1080, 1440, 2160 pixels. 2160 correspond à UHD sur les formats 16:9/9:16; coûteux. Longueur maximale 10 min par rendu, 128 effets, 48 références média. La version ne range pas automatiquement les effets: respecter l'ordre du plan; cadrages avant superpositions. Pas de mixage automatique de musique.

## Personne et tracking (optionnels)

```bash
python -m pip install -r requirements-vision.txt
python engine.py render demo.mp4 tracked.mp4 --plan examples/plan.json --track
```

- Pour YuNet: fournir un modèle ONNX compatible avec OpenCV via `--face-model`. Sans modèle, le détecteur Haar frontal fourni par OpenCV est utilisé. Un visage non détecté est signalé: aucun faux visage n'est fabriqué.
- Pour la segmentation, fournir un modèle MediaPipe de type selfie segmenter, avec masque de confiance du premier plan en dernière sortie, via `--segment-model modele.tflite`. Vérifier sa licence et son comportement. Autre choix: `--mask-video matte.mp4` (blanc = personne, noir = fond, mêmes durée et aspect que la source).
- Les effets de profondeur refusent de fonctionner sans masque; les superpositions ne protègent le visage détecté que si `--track` est actif ou un effet de suivi l'a activé. Contrôler les aperçus.

## Documents et skills

- [SKILL.md](SKILL.md): montage à la demande
- [skills/](skills/): workflows publicité, talking-head, motion graphics, profondeur, sous-titres, retiming
- [Benchmark des 56 familles de référence](docs/BENCHMARK.md)
- [Intégration Web](docs/ARCHITECTURE.md)
- [API](api.py)

## Parole et timing

```bash
python -m pip install -r requirements-speech.txt
python workflow.py transcribe demo.mp4 /chemin/modele-whisper-local words.json
python workflow.py find words.json "nouveau produit"
python workflow.py captions words.json captions.json
python engine.py render demo.mp4 captioned.mp4 --plan captions.json
python retime.py demo.mp4 ramp.mp4 --start 0 --end 4 --peak 2 --steps 8
```

La transcription ne télécharge pas de modèle automatiquement; elle requiert un modèle local compatible. Pour le ramping, recalculer ensuite les timestamps du plan, puisque sa durée change.

## Licence

Code original, pas de licence dérivée imposée par le dépôt de référence. Le propriétaire du dépôt décidera de la licence de distribution; en l'absence de licence, aucune autorisation générale de réutilisation n'est accordée aux tiers. Dépendances et modèles restent soumis à leurs propres conditions. Les builds FFmpeg peuvent avoir des obligations LGPL/GPL et des considérations de brevets; à vérifier avant redistribution. Voir [sources et limites](docs/BENCHMARK.md).
