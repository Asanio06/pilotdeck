# PilotDeck v0.11.1 — compléments de la revue fluidité

Deuxième revue de la 0.11.0 (« review encore ») : deux points trouvés et corrigés.

## 1) Curseur « Fluidité » sans à-coup
- Déplacer le curseur pendant le suivi recréait les filtres One-Euro à zéro : la trame suivante
  repartait de la mesure brute → petit saut à chaque changement. L'état interne des filtres
  (`x`, `dx`, `y`) est maintenant conservé : le curseur s'ajuste en douceur, sans saut.

## 2) Migration de la zone morte aussi dans les profils avion
- La migration 1,5° → 0,4° de la 0.11.0 ne touchait que le réglage global : un profil avion
  enregistré avec 1,5° ré-appliquait l'ancienne valeur au changement d'avion. Les profils dont
  `deadzone_deg == 1.5` sont désormais migrés aussi ; les valeurs personnalisées restent
  intactes.

## Tests
- 2 nouveaux → **81 tests** (état du filtre conservé au changement de Fluidité ; migration des
  profils avion). Auto-test 15/15 source, 19/19 gelé.
- Rappel du contenu 0.11.0 : horloge `perf_counter` (fin de la quantification 15,6 ms Windows),
  extrapolation 16,7 ms, One-Euro recalibrée + plafond, porte d'outliers, EcoQoS/MMCSS,
  zone morte 0,4°, 720p90, UI silencieuse.
