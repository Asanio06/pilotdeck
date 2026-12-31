# PilotDeck v0.22.0 — retour à la fluidité 0.17 : le gel au repos redevient optionnel (et doux)

## Ce qui s'est passé
Retour terrain : « beaucoup moins fluide que la 0.17, ça freeze pour lock les visuels, c'est
pas naturel ». En cause : le **verrouillage au repos** introduit en 0.19.0 et activé **par
défaut** — dès que la tête s'arrêtait, les rotations étaient gelées exactement ; la vue
semblait se figer puis rattrapait d'un coup. Rien d'autre entre 0.17 et 0.21 ne touche au
sentir en vol (0.18 = négociation caméra au démarrage, 0.20/0.21 = courbes seulement si
réglées, amplitude 1,0 = neutre).

## Correctifs
1. **Défaut = comportement 0.17 exact** : `still_hold` est **désactivé par défaut** ; le
   pipeline redevient One-Euro seul → banc identique à la 0.17 : σ repos 0,044 / 0,036 / 0,030
   / 0,024° selon lissage, échelon 17/117 ms, sinus +50 ms, 0 rejet.
2. **Migration `schema` 1 → 2** : un `settings.json` enregistré en 0.19–0.21 avec
   `still_hold: true` (valeur par défaut de l'époque) est remis à `false` une fois. Un choix
   explicite fait en schema 2 est conservé.
3. L'option (Réglages avancés → « Lissage renforcé au repos (doux) », **OFF par défaut**) est
   réécrite en version **douce** : plus de gel exact ni de saut. En veille, la sortie suit la
   pose avec τ = 0,30 s (le bruit résiduel est amorti : σ 0,089 → 0,035° à 15° de lacet hors
   zone morte, p2p 0,51 → 0,18°) et converge en continu vers la vraie position ; au mouvement
   (> 4 °/s tête), suivi normal immédiat. Translations jamais amorties.

## Tests
- `tests/test_hold.py` réécrit (7) : défaut désactivé, bruit amorti sans gel (la sortie bouge
  encore), convergence après arrêt sans saut, reprise exacte dès la 1re trame, passthrough,
  translations intactes.
- `tests/test_fluidity.py` : schéma 2 + migration `still_hold` (schema 1 remis à false, schema 2
  respecté) → **122 tests**. Bench σ repos = chiffres 0.17.
- Auto-test 15/15 source, 19/19 gelé.
