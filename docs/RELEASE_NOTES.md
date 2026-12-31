# PilotDeck v0.18.0 — caméra : négociation en un seul appel, chauffe tolérante, format mémorisé

Diagnostic terrain (Brio 4K 60 fps, portable 0.17.0) : 4 échecs DSHOW à ~4,7 s chacun avec
« mesuré 0 ips », puis ça finissait par marcher après attente (la boucle de réessai à 1 s).

## Ce que disait le diagnostic
- `DirectShow : ouverture en 1123 ms` puis `1280×720@60 … mesuré 0 ips (4774 ms)`,
  `640×480@60 … (4671 ms)`, `1280×720@30 … (4769 ms)` : **chaque `_apply()`** (4 `cap.set()`
  FOURCC/largeur/hauteur/fps) déclenche un redémarrage du flux DirectShow → ~4,7 s par candidat,
  et pendant ce redémarrage les `grab()` renvoient False → `_measure_fps` rendait 0.
- Résultat : ~20 s de négociation avant de basculer sur MSMF ou de réussir au réessai.

## Correctifs
1. **Format passé au constructeur** : `cv2.VideoCapture(index, backend, [FOURCC MJPG, W, H, FPS])`
   (`_open_capture`) → **une seule négociation** à l'ouverture ; `_apply()` n'est plus appelée
   pour le premier candidat quand le format demandé est bien celui obtenu (repli automatique
   sinon). Note : « ouverture en … ms (format au constructeur) ».
2. **Chauffe tolérante dans `_measure_fps`** : jusqu'à 1,2 s pour obtenir 2 images (les `grab()`
   False transitoires après un redémarrage de flux ne donnent plus 0), et jusqu'à 8 échecs
   consécutifs tolérés pendant la mesure.
3. **Format mémorisé** (`%APPDATA%\PilotDeck\camera_choice.json`) : le backend + format acceptés
   sont écrits puis réessayés **en premier** au lancement suivant.
4. La boucle de réessai à 1 s reste en filet de sécurité (c'est elle qui t'a sauvé).

## Tests
- `tests/test_camera.py` +2 : grab False transitoires tolérés (débit ~100 ips retrouvé),
  aller-retour du cache `camera_choice.json` → **111 tests**.
- Auto-test 15/15 source, 19/19 gelé.

## À vérifier
- Lancer la 0.18.0 : `camera.log` doit montrer une ouverture (~1 s) puis **un seul** essai
  « 1280×720@60 → 1280×720, annoncé 60 ips, mesuré ~60 ips (~… ms) ».
- Au 2e lancement : `camera_choice.json` présent → même chose, format essayé d'abord.
