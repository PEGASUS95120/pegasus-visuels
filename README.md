# pegasus-visuels

Visuels Instagram de Pegasus Assurances (1080 x 1350), générés par `generator/make_visuals.py`.

```
python3 -I generator/make_visuals.py posts.json visuels [clair|nuit]
```

- `posts.json` : liste de `{"file", "tag", "headline", "sub", "cta", "note"}` (inchangé).
- Thème par défaut : `clair` (ivoire, bleu marine et or). Variante : `nuit` (bleu nuit et or).
  Pour changer le défaut, modifier `DEFAULT_THEME` en haut du script, ou définir `PEGASUS_THEME`.
- Les tailles de texte s'adaptent à la longueur des textes (pas de débordement).
- `generator/logo_clean.png` : logo à fond uniformisé (affiché sans cadre sur le thème clair).
