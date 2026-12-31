# PilotDeck v0.19.0 — anti-tremble au repos, amplitude réglable, journal de l'auto-pause

## 1) Verrouillage au repos (anti-tremble) — « une fois que j'ai fini de bouger, ça ne tremble plus »
- Nouveau `core/hold.py` (`StillHold`), appliqué à la pose relative (avant gain/mapping) :
  - vitesse angulaire estimée en °/s de tête (différence/dt, EMA α 0,35) ; si elle reste
    sous **4 °/s pendant 0,12 s** → **verrouillé** : yaw/pitch/roll **gelés exactement** (ni
    tremblement, ni dérive, ni micro-mouvements de respiration) ;
  - pendant le verrou, un écart volontaire de plus de **0,5° de tête** libère immédiatement ;
  - un mouvement franc n'est jamais verrouillé : **aucune latence ajoutée** ; reprise du
    mouvement = sortie qui suit tout de suite ; retour au centre puis arrêt = ça regèle.
  - translations jamais gelées (elles continuent de passer) ; vitesse writer remise à zéro
    quand c'est verrouillé (aucune extrapolation).
- Interrupteur **Réglages avancés → « Verrouillage au repos (anti-tremble) »** (défaut ON).
- Effet mesuré (banc `scripts/bench_pipeline.py`, bruit σ 0,15°) : **σ au repos = 0,000°**
  à tous les niveaux de lissage (avant : 0,044 / 0,036 / 0,030 / 0,024°) ; échelon, sinus et
  rampe 300°/s inchangés (17/117 ms, ×0,971 corr., 0 rejet).

## 2) Amplitude réglable — « regarder en haut à droite / en bas à droite dans l'A320 »
- `Settings.amplitude` (défaut 1,0, borné 0,1–5,0) multiplie **tous** les gains (yaw, pitch,
  roll, translation) dans `MapParams.from_settings`.
- Curseur **Réglages avancés → « Amplitude (×) »** (0,5–3,0 ; 1,4–2,0 conseillé en A320 pour
  atteindre le coin du panel). Exemple : à 1,6 → gain yaw 4,16, pitch 3,33 (au lieu de 2,6/2,08).

## 3) Auto-pause hors cockpit — vérifiée + tracée
- Politique couverte par `tests/test_simconnect.py` : pause si hors cockpit (`CAMERA STATE` ≠ 2)
  ou sim en pause ; jamais si `autopause` désactivé, SimConnect déconnecté ou état caméra inconnu ;
  anti-rebond 0,4 s contre les états transitoires.
- **Nouveau** : `pilotdeck.log` écrit désormais « auto-pause : suivi suspendu (hors cockpit ou sim
  en pause) » et « auto-pause : suivi repris (retour cockpit) » à chaque bascule.

## Tests
- `tests/test_hold.py` (7) → **118 tests** ; bench σ repos 0,000° ; UI offscreen : curseur
  amplitude (1,6 → gains 4,16/3,33), toggle hold ON/OFF, fenêtre avancée 950 px (sizeHint 910).
- Auto-test 15/15 source, 19/19 gelé.

## À essayer
1. Lancer, tourner la tête à gauche, s'arrêter : la vue doit se figer net (plus de tremblement) ;
   revenir au centre : ça repart dès ~0,5° de mouvement.
2. A320 Fenix : Réglages avancés → Amplitude 1,5–1,8 pour atteindre le panel en haut à droite et
   la console en bas à droite ; si ça coupe quand tu tournes fort à droite, dis-le (perte de
   landmarks MediaPipe en vue de profil = autre sujet).
3. Quitter le cockpit → `pilotdeck.log` doit montrer la ligne « auto-pause : suivi suspendu ».
