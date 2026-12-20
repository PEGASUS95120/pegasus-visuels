# pegasus-visuels

Visuels Instagram de Pegasus Assurances. Deux générateurs, même fichier d'entrée.

`posts.json` : liste de `{"file", "tag", "headline", "sub", "cta", "note"}` (`file` = `AAAA-MM-JJ-N.png`).

## Reels animés (format par défaut)

Vidéo verticale 1080 x 1920, 8,5 s, 30 i/s, H.264 + piste audio silencieuse, générée par `generator/make_reels.py`.

```
python3 -I generator/make_reels.py posts.json visuels [--sheet planche.jpg] [--covers-only] [--frames 1.5,4,8.3] [--noel | --sans-noel]
```

- Sortie : `AAAA-MM-JJ-N.mp4` et `AAAA-MM-JJ-N-cover.jpg` (couverture, image finale) dans le dossier indiqué.
- Thème de Noël : guirlande lumineuse qui scintille, trois boules qui se balancent, flocons qui tombent doucement et
  étoiles dorées. Il s'active tout seul quand la date du nom de fichier (`AAAA-MM-JJ-N`) tombe du 1er décembre au
  6 janvier. `--noel` le force pour tous les posts, `--sans-noel` le coupe, et un champ `"noel": true` ou `false`
  dans un post prévaut sur la date.
- Médaille 3D dorée au logo Pegasus (Three.js r160, rendu logiciel dans Chromium sans tête), compteur animé
  sur le chiffre clé du titre, mots qui apparaissent un à un, bandeau d'appel à l'action.
- Deux mises en page automatiques : « chiffre clé animé » (le premier nombre significatif du titre est affiché en grand
  avec un compteur) ou « titre en grand » (si le titre n'a pas de chiffre exploitable).
- Les tailles s'adaptent à la longueur des textes. Le script affiche `ATTENTION` si un texte est trop long
  (étiquette, appel à l'action, mention, titre + sous-titre) : raccourcir le texte et relancer.
- `--sheet` produit une planche de contrôle (couvertures de tous les posts) à relire avant de publier.
- Durée d'un rendu : environ 1 minute par post.
- Dépendances : Python 3, Playwright + Chromium, ffmpeg, Pillow. `generator/reel/vendor/` contient Three.js (licence MIT).
- `generator/reel/template.html` : modèle de la vidéo (texte, animations, timeline).

## Images fixes (secours)

Image 1080 x 1350 (4:5), générée par `generator/make_visuals.py`.

```
python3 -I generator/make_visuals.py posts.json visuels [clair|nuit]
```

- Thème par défaut : `clair` (ivoire, bleu marine et or). Variante : `nuit` (bleu nuit et or).
  Pour changer le défaut, modifier `DEFAULT_THEME` en haut du script, ou définir `PEGASUS_THEME`.
- Les tailles de texte s'adaptent à la longueur des textes (pas de débordement).
- `generator/logo_clean.png` : logo à fond uniformisé (affiché sans cadre sur le thème clair).

## Adresses publiques

`https://raw.githubusercontent.com/PEGASUS95120/pegasus-visuels/main/visuels/NOM` (vidéo, couverture ou image).
