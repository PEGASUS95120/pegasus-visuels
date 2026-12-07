"""Liste de prospects RC décennale : entreprises actives du BTP, à partir de l'annuaire public des entreprises
(https://recherche-entreprises.api.gouv.fr, données Sirene/RNE, gratuit, sans clé).

Usage : python3 -I prospection/fetch_prospects.py [DEPARTEMENT ...] [--out prospects.json]
Par défaut : 95 (Val-d'Oise). Les entreprises qui s'opposent à la prospection commerciale sont exclues.
"""
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = "https://recherche-entreprises.api.gouv.fr/search"

# Activités (NAF) dont les travaux relèvent en général de la garantie décennale.
METIERS = {
    "41.20A": "Construction de maisons individuelles",
    "41.20B": "Construction d'autres bâtiments",
    "43.21A": "Électricité",
    "43.22A": "Plomberie, chauffage",
    "43.22B": "Climatisation, ventilation",
    "43.29A": "Isolation",
    "43.29B": "Autres installations (ascenseurs, fermetures…)",
    "43.31Z": "Plâtrerie",
    "43.32A": "Menuiserie bois et PVC",
    "43.32B": "Menuiserie métallique, serrurerie",
    "43.32C": "Agencement de lieux de vente",
    "43.33Z": "Carrelage, revêtement de sols et murs",
    "43.34Z": "Peinture, vitrerie",
    "43.39Z": "Autres travaux de finition",
    "43.91A": "Charpente",
    "43.91B": "Couverture",
    "43.99A": "Étanchéité",
    "43.99B": "Structures métalliques",
    "43.99C": "Maçonnerie générale, gros œuvre",
    "43.99D": "Autres travaux spécialisés (piscines…)",
    "71.12B": "Ingénierie, bureau d'études techniques",
}

PER_PAGE = 25


CACHE = os.environ.get("PROSPECTS_CACHE", ".cache-prospects")


def get(params):
    """Requête avec cache disque (relancer le script reprend là où il s'est arrêté)."""
    url = API + "?" + urllib.parse.urlencode(params)
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    for attempt in range(30):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                d = json.load(r)
            os.makedirs(CACHE, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f)
            time.sleep(0.2)  # limite de l'API : 7 requêtes par seconde
            return d
        except Exception as e:  # coupures réseau, 429
            wait = min(2 + attempt * 2, 30)
            print(f"  nouvel essai dans {wait} s ({e})", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("API injoignable, relancer le script pour reprendre : " + url)


def row(r, dep, naf):
    siege = r.get("siege") or {}
    etab = siege
    if siege.get("departement") != dep:  # siège hors département : prendre l'établissement local
        for e in r.get("matching_etablissements") or []:
            if (e.get("departement") or e.get("code_postal", "")[:2]) == dep:
                etab = e
                break
    dirigeants = []
    for d in r.get("dirigeants") or []:
        if d.get("type_dirigeant") == "personne morale":
            dirigeants.append(f"{d.get('denomination', '')} ({d.get('qualite') or 'dirigeant'})")
        else:
            nom = f"{(d.get('prenoms') or '').split(' ')[0].title()} {(d.get('nom') or '').title()}".strip()
            dirigeants.append(f"{nom} ({d.get('qualite') or 'dirigeant'})")
    fin = r.get("finances") or {}
    last = max(fin) if fin else None
    comp = r.get("complements") or {}
    return {
        "siren": r["siren"],
        "siret": etab.get("siret"),
        "entreprise": r.get("nom_complet"),
        "enseigne": ", ".join(etab.get("liste_enseignes") or []) or etab.get("nom_commercial") or "",
        "naf": naf,
        "metier": METIERS[naf],
        "dirigeants": "; ".join(dirigeants),
        "adresse": etab.get("adresse") or "",
        "code_postal": etab.get("code_postal") or "",
        "ville": etab.get("libelle_commune") or "",
        "departement": dep,
        "date_creation": r.get("date_creation") or "",
        "date_debut_etab": etab.get("date_debut_activite") or etab.get("date_creation") or "",
        "effectif": r.get("tranche_effectif_salarie") or "",
        "categorie": r.get("categorie_entreprise") or "",
        "entrepreneur_individuel": bool(comp.get("est_entrepreneur_individuel")),
        "rge": bool(comp.get("est_rge")),
        "ca": fin[last].get("ca") if last else None,
        "ca_annee": last,
        "siege_dans_dep": siege.get("departement") == dep,
    }


def main():
    args = sys.argv[1:]
    out = "prospects.json"
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        del args[i:i + 2]
    deps = args or ["95"]
    found = {}
    skipped = 0
    for dep in deps:
        for naf in METIERS:
            page, pages = 1, 1
            while page <= pages:
                d = get({"activite_principale": naf, "departement": dep, "etat_administratif": "A",
                         "per_page": PER_PAGE, "page": page})
                pages = d.get("total_pages") or 0
                for r in d.get("results") or []:
                    if r.get("opposition_diffusion_commerciale") or r.get("statut_diffusion") != "O":
                        skipped += 1
                        continue
                    if r.get("activite_principale") != naf:
                        continue
                    found.setdefault(r["siren"], row(r, dep, naf))
                page += 1
            print(f"{dep} {naf} {METIERS[naf]} : {d.get('total_results')} résultats, total {len(found)}",
                  file=sys.stderr)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(list(found.values()), f, ensure_ascii=False, indent=1)
    print(f"{len(found)} entreprises -> {out} ({skipped} exclues : opposition à la prospection ou diffusion partielle)",
          file=sys.stderr)


if __name__ == "__main__":
    main()
