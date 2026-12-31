# PilotDeck v0.24.0 — lissage au repos : le tremblement revenait par rafales (hystérésis)

## Le problème
Signalement : « le lissage au repos ne fonctionne pas bien, ça tremble ». La veille douce
(option « Lissage renforcé au repos (doux) », activée par l'utilisateur) utilisait un
**seuil unique de vitesse : 4 °/s** (EMA α 0,35) pour choisir entre « actif » (sortie = pose
brute) et « veille » (suivi τ 0,30 s). Or le bruit de repos du tracking n'est pas si petit :
- mesuré sur le pipeline réel : σ_in 0,15° → vitesse EMA max 2,9 °/s (OK), mais σ_in 0,30° →
  **8,8 % des trames au-dessus de 4 °/s**, σ_in 0,50° → **77,5 %**.
- Dès que le bruit dépasse ~0,3°, la veille **battait** en permanence (veille ↔ actif) : la
  sortie repassait sans cesse sur la pose brute bruitée → tremblement par rafales.

## Correctif — hystérésis + compteur à fuite
- **Seuil d'entrée 8 °/s** : la vitesse EMA (α **0,20**, moins de pics) doit rester sous 8 °/s
  pendant **0,15 s cumulés** pour entrer en veille. Le compteur **fuit** (redescend de dt quand
  la vitesse est au-dessus) : un pic isolé de bruit ne remet pas le compteur à zéro.
- **Seuil de sortie 18 °/s** : une fois en veille, on n'en sort que si la vitesse dépasse
  18 °/s (mouvement volontaire : un geste à 100 °/s sort en 1 trame, 30 °/s en ~80 ms).
  La zone 8–18 °/s est une bande morte d'hystérésis → **plus de va-et-vient**.
- Sortie de veille inchangée : offset `out − pose` rendu en douceur (τ 0,06 s), aucun saut.

## Mesures (pipeline réel, 12 s de repos à 15° de lacet, 60 ips, lissage 40 %)
| σ_in (°) | OFF σ out (°) | ON σ out (°) | ON p2p (°) | ON % du temps en veille |
|---|---|---|---|---|
| 0,15 | 0,089 | **0,030** | 0,165 | 100 % |
| 0,30 | 0,182 | **0,062** | 0,338 | 100 % |
| 0,50 | 0,314 | **0,105** | 0,578 | 100 % |
| 0,80 | 0,527 | **0,174** | 0,960 | 100 % |

Avant : à σ_in 0,5, 77 % des trames étaient traitées comme « actives » (veille quasi jamais
stable) ; maintenant 100 % en veille et bruit de sortie ÷3.

## Tests
- `tests/test_hold.py` : nouveau `test_hysteresis_no_flapping_with_moderate_noise` (bruit
  ±0,12° : veille atteinte en 9 trames puis **0 sortie de veille sur 300**, p2p sortie < 0,10°
  pour 0,24° en entrée) ; tests existants passés aux nouveaux seuils (entrée 8 / sortie 18 °/s,
  dwell 0,15 s, EMA 0,20) → **126 tests**.
- Auto-test 15/15 source, 19/19 gelé.
- Rappel : option **OFF par défaut** — le défaut reste la fluidité 0.17 (One-Euro seul).
