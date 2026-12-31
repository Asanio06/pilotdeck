# PilotDeck v0.17.0 — détection caméra au lancement : rapide et fiable

Signalement : « il a du mal à détecter la caméra quand je le lance ». Trois causes
identifiées et corrigées.

## 1) Le 720p@90 était sondé à CHAQUE lancement
- Depuis la 0.11.0, la négociation essayait `1280×720@90` en premier même quand l'utilisateur
  demandait 60 ips : sur une caméra qui reste à 60, le sondage durait ~0,9 s puis il fallait
  réessayer 60 → plusieurs secondes avant d'avoir une image, et `wait_ready(8 s)` pouvait
  expirer (message « caméra en cours »).
- Correction : le 90 n'est tenté que s'il est **demandé** (`"camera_fps": 90` dans
  `settings.json`) ; sinon l'ordre est `(demandé) → 720p@60 → 640×480@60 → 720p@30 → 640×480@30`.

## 2) Une ouverture du device par candidat → une seule par backend
- L'ancien `_open()` rouvrait `cv2.VideoCapture` pour chaque format (ouverture DirectShow
  ~0,5–2 s à chaque fois).
- Désormais **une ouverture par backend**, puis les formats sont appliqués sur le même handle ;
  les notes de négociation consignent l'ouverture et chaque essai en ms
  (`camera.log` / section Caméra du Diagnostic).

## 3) Rejet anticipé des formats trop lents
- `_measure_fps` sort dès 8 images si le débit mesuré est **< 72 % de la cible** (avant : il
  attendait jusqu'à 0,9 s / 24 images). Un 720p@30 sondé pour une cible 90 est rejeté en ~0,3 s.

## 4) Démarrage moins bloquant
- `wait_ready` passe de 8 s à 6 s ; si la négociation n'est pas finie, le journal note
  « négociation encore en cours » au lieu d'afficher une erreur (l'UI se met à jour dès que la
  caméra est prête, le thread caméra réessaie toutes les secondes tant que rien ne s'ouvre).

## Tests
- `tests/test_camera.py` mis à jour + nouveau test de rejet anticipé → **109 tests**.
- Auto-test 15/15 source, 19/19 gelé.
