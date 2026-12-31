# PilotDeck v0.25.0 — audit « 100 % fluide » : budget de latence + 5 réglages fins

## Où part la latence (chemin complet, mesuré ou borné)
| Étage | Coût | État |
|---|---|---|
| Capture caméra (Brio 720p60, expo + lecture + USB) | ~1 trame : 16,7 ms en moyenne | hors code |
| Attente image (âge au réveil du moteur) | `attente image` p50/p95/p99 au Diagnostic | instrumenté |
| Inférence MediaPipe | **9,6 ms/image** (self-test de ta machine) | dans le budget 16,7 ms |
| Pipeline (mapping, One-Euro, veille) | < 1 ms | instrumenté |
| Attente writer 120 Hz | 0–8,3 ms (âge mesuré p50 ~4 ms) | instrumenté |
| Extrapolation bornée | ≤ 16,7 ms (compense ~1 trame) | en place |
| Rendu MSFS (pose lue 1×/frame) | 16,7 ms à 60 fps ; plus si le sim < 60 | hors code |
| **Total typique** | **≈ 50 ms motion-to-photon**, dominé par caméra + rendu | — |

Aucun maillon Python ne dépasse ~10 ms : sans gyro USB (0.16) ou caméra 90+ ips, on ne descend
pas plus bas par le code. Détail complet dans `docs/FLUIDITY-REVIEW.md` (Audit n°3).

## 5 points manquants corrigés dans cette version
1. **Quantum GIL** : Python donne 5 ms par défaut à un thread avant de passer la main →
   `sys.setswitchinterval(0.001)` au démarrage : le writer 120 Hz et la caméra ne patientent
   plus derrière l'inférence ou l'UI.
2. **Pauses GC** : `gc.collect(); gc.freeze(); gc.set_threshold(20000, 50, 50)` — objets de
   démarrage hors collecte cyclique, collectes gen0 beaucoup plus rares.
3. **Aperçu 25 Hz même fenêtre recouverte par le sim** : la conversion 1280→720 + QImage
   tournait encore quand PilotDeck était derrière MSFS (visibleRegion non testée) → garde
   `visibleRegion().isEmpty()` : plus aucun coût quand la fenêtre est entièrement masquée.
4. **`CAP_PROP_BUFFERSIZE=1`** ajouté aux paramètres passés au constructeur de la caméra
   (certains backends ne l'honorent qu'à l'ouverture) — moins de latence de file DSHOW.
5. **Alerte cadence** : si la cadence de suivi tombe sous 50 ips au résumé-minute du journal,
   un message désigne l'inférence comme facteur limitant (pistes : `--gpu`, format caméra bas).

## Ce qui reste hors code (pour être réellement à 100 % en vol)
- MSFS ≥ 60 fps stables (la Frame Generation n'aide pas : la pose est lue 1×/frame), V-Sync/G-Sync.
- Un seul écrivain TrackIR (pas d'opentrack/MotionDeck en parallèle en mode trackir).
- Exposition caméra fixe si possible (l'auto-exposition ramène du flou au mouvement).
- Gyro USB optionnel (0.16) pour la précision à 300–500 °/s.
- Le lissage au repos « doux » reste OFF par défaut (défaut = 0.17 validé terrain).

## Tests
- 126 tests inchangés et verts ; auto-test 15/15 source, 19/19 gelé.
