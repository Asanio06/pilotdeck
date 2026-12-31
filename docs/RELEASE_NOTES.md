# PilotDeck v0.5.2 — correctif caméra (ips) + sliders

Retour terrain : « la caméra marque 10 ips alors que j'ai une Brio 4K 60 fps » et
« imperfections visuelles sur les sliders ». Corrigé.

## Télécharger
- **`PilotDeck-v0.5.2-windows-x64.zip`** — exécutable Windows (dézipper, `PilotDeck.exe`).
- `PilotDeck-v0.5.2-windows-x64-portable.zip` — variante Python embarqué (plan B).
- `SHA256SUMS.txt`, `selftest.json`.

## Caméra — pourquoi 10 ips et ce qui change
- **Cause** : la mesure des ips se faisait pendant l'import de MediaPipe (qui monopolise
  Python) → les formats 60 ips étaient mesurés à ~10 et rejetés ; l'ancienne règle
  « fps ≤ 30 → accepté sans mesure » retombait ensuite sur un format qui ne tenait pas
  ses promesses.
- **Correctifs** :
  - la caméra négocie **seule** avant que MediaPipe ne se charge ;
  - mesure : 2 images de chauffe jetées, chrono entre la 1re et la Nème image (grab sans
    décodage), sortie anticipée à 6 images, fenêtre 0,9 s ;
  - **plus aucun format accepté sans mesure** : seuil = 80 % de la cible (60 → 48, 30 → 24) ;
    repli = meilleur mesuré ;
  - **watchdog** : si le débit réel reste < 60 % de l'annoncé au bout de 5 s → une renégociation ;
  - **journal** : chaque essai (backend, format, annoncé, mesuré) est listé dans
    **Diagnostic** et dans `%APPDATA%\PilotDeck\camera.log`.
- Lecture du chip : `Caméra 1280×720 · 59 ips` = débit **mesuré** en direct.

## Sliders — dessin maison
- Nouveau `FlatSlider` peint à la main (piste arrondie, remplissage accent, poignet rond
  complet + halo discret) : le rendu QSS/Fusion clippait le haut du poignet (cercle ouvert).
- Clic direct sur la piste = saut à la valeur, molette = ±2 %, piste restante plus contrastée,
  virgule décimale française (« 2,6× », « 1,5° »).

## Tests
- 47 tests (nouveaux : seuil fps, mesure de débit sur caméra factice rapide/lente/morte).
- Auto-test gelé : 19/19.
