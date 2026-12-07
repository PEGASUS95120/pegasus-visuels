"""Fichier Excel de prospection RC décennale à partir de prospects.json (sortie de fetch_prospects.py).

Usage : python3 -I prospection/make_excel.py prospects.json prospects.xlsx [--recent-mois 24]
"""
import datetime as dt
import json
import sys
import urllib.parse
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

NAVY, GOLD, IVORY = "1B2A4A", "C9A227", "FAF7F0"

EFFECTIF = {"NN": "", "00": "0", "01": "1-2", "02": "3-5", "03": "6-9", "11": "10-19", "12": "20-49",
            "21": "50-99", "22": "100-199", "31": "200-249", "32": "250-499", "41": "500-999"}

STATUTS = ["À contacter", "Pas joignable", "À rappeler", "RDV fixé", "Devis envoyé", "Signé", "Pas intéressé",
           "Déjà assuré (échéance notée)"]

COLS = [  # (titre, clé ou fonction, largeur)
    ("Statut", lambda p: "À contacter", 16),
    ("Entreprise", "entreprise", 32),
    ("Métier", "metier", 28),
    ("Dirigeant(s)", "dirigeants", 30),
    ("Ville", "ville", 20),
    ("CP", "code_postal", 7),
    ("Adresse", "adresse", 40),
    ("Créée le", "date_creation", 11),
    ("Salariés", lambda p: EFFECTIF.get(p["effectif"], p["effectif"]), 9),
    ("Indép. (EI)", lambda p: "oui" if p["entrepreneur_individuel"] else "", 9),
    ("RGE", lambda p: "oui" if p["rge"] else "", 6),
    ("CA (€)", "ca", 11),
    ("Téléphone", lambda p: "", 15),
    ("E-mail", lambda p: "", 24),
    ("Date contact", lambda p: "", 12),
    ("Échéance assurance actuelle", lambda p: "", 14),
    ("Notes", lambda p: "", 40),
    ("Fiche entreprise", lambda p: f"https://annuaire-entreprises.data.gouv.fr/entreprise/{p['siren']}", 18),
    ("Chercher le téléphone", lambda p: "https://www.google.com/search?q=" + urllib.parse.quote_plus(
        f"{p['enseigne'] or p['entreprise']} {p['ville']} téléphone"), 18),
    ("SIREN", "siren", 11),
    ("SIRET", "siret", 16),
    ("Code NAF", "naf", 8),
]


def write_sheet(ws, rows, title):
    ws.append([c[0] for c in COLS])
    for p in rows:
        ws.append([c[1](p) if callable(c[1]) else p.get(c[1]) for c in COLS])
    head = PatternFill("solid", fgColor=NAVY)
    for i, (name, _, width) in enumerate(COLS, 1):
        cell = ws.cell(1, i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[1].height = 32
    to_fill = PatternFill("solid", fgColor="FFF4D6")
    names = [c[0] for c in COLS]
    for name in ("Téléphone", "E-mail", "Date contact", "Échéance assurance actuelle", "Notes"):
        col = names.index(name) + 1
        for r in range(2, len(rows) + 2):
            ws.cell(r, col).fill = to_fill
    for name in ("Fiche entreprise", "Chercher le téléphone"):
        col = names.index(name) + 1
        for r in range(2, len(rows) + 2):
            c = ws.cell(r, col)
            c.hyperlink = c.value
            c.value = "ouvrir" if name == "Fiche entreprise" else "rechercher"
            c.font = Font(color="1F5FBF", underline="single")
    ca = names.index("CA (€)") + 1
    for r in range(2, len(rows) + 2):
        ws.cell(r, ca).number_format = "# ##0"
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUTS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    if rows:
        dv.add(f"A2:A{len(rows) + 1}")
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    ws.title = title


def main():
    src, out = sys.argv[1], sys.argv[2]
    months = 24
    if "--recent-mois" in sys.argv:
        months = int(sys.argv[sys.argv.index("--recent-mois") + 1])
    data = json.load(open(src, encoding="utf-8"))
    today = dt.date.today()
    cutoff = (today - dt.timedelta(days=int(months * 30.44))).isoformat()
    recent = sorted((p for p in data if (p["date_creation"] or "") >= cutoff),
                    key=lambda p: p["date_creation"], reverse=True)
    others = sorted((p for p in data if (p["date_creation"] or "") < cutoff),
                    key=lambda p: (p["metier"], p["ville"], p["entreprise"] or ""))

    wb = Workbook()
    ws = wb.active
    ws.title = "Mode d'emploi"
    deps = sorted({p["departement"] for p in data})
    lines = [
        ("Prospection RC décennale – Pegasus Assurances", True),
        (f"Entreprises actives du bâtiment, département(s) {', '.join(deps)} – extraction du {today:%d/%m/%Y}", False),
        ("Source : annuaire public des entreprises (Sirene / RNE). Les entreprises opposées à la prospection "
         "commerciale sont déjà retirées.", False),
        ("", False),
        (f"1. Onglet « Créées depuis {months} mois » : à appeler en premier. Une entreprise du bâtiment doit avoir "
         "sa décennale avant d'ouvrir son premier chantier, et les jeunes entreprises comparent encore les offres.", False),
        ("2. Onglet « Autres entreprises » : déjà assurées, à contacter pour connaître leur date d'échéance "
         "(résiliation possible à l'échéance annuelle) et proposer une étude.", False),
        ("3. Le téléphone et l'e-mail ne sont pas dans les registres publics : le lien « rechercher » ouvre une "
         "recherche Google (fiche Google Maps, site, Pages Jaunes). Les cases jaunes sont à compléter.", False),
        ("4. Mettre à jour la colonne « Statut » (liste déroulante) et filtrer par métier ou par ville.", False),
        ("", False),
        ("Règles (RGPD, prospection B2B) : se présenter, n'aborder que l'activité professionnelle, "
         "proposer de ne plus être contacté et respecter tout refus. Par téléphone, ne pas appeler les numéros "
         "inscrits sur Bloctel quand il s'agit du numéro personnel d'un artisan sans rapport avec son activité.", False),
        ("", False),
        ("Synthèse", True),
        (f"Total : {len(data)} entreprises – dont {len(recent)} créées depuis {months} mois", False),
    ]
    for text, bold in lines:
        ws.append([text])
        ws.cell(ws.max_row, 1).font = Font(bold=bold, size=14 if bold else 11, color=NAVY if bold else "000000")
    ws.append([])
    ws.append(["Métier", "Toutes", f"Créées < {months} mois"])
    hdr = ws.max_row
    rc = Counter(p["metier"] for p in recent)
    for metier, n in Counter(p["metier"] for p in data).most_common():
        ws.append([metier, n, rc.get(metier, 0)])
    ws.append([])
    ws.append(["Ville", "Toutes", f"Créées < {months} mois"])
    hdr2 = ws.max_row
    rv = Counter(p["ville"] for p in recent)
    for ville, n in Counter(p["ville"] for p in data).most_common(25):
        ws.append([ville, n, rv.get(ville, 0)])
    for h in (hdr, hdr2):
        for c in range(1, 4):
            ws.cell(h, c).font = Font(bold=True, color="FFFFFF")
            ws.cell(h, c).fill = PatternFill("solid", fgColor=NAVY)
    ws.column_dimensions["A"].width = 48
    ws.column_dimensions["B"].width = 10
    ws.column_dimensions["C"].width = 18
    for r in range(1, hdr):
        ws.cell(r, 1).alignment = Alignment(wrap_text=False)
    ws.sheet_view.showGridLines = False

    write_sheet(wb.create_sheet(), recent, f"Créées depuis {months} mois")
    write_sheet(wb.create_sheet(), others, "Autres entreprises")
    wb.save(out)
    print(f"{out} : {len(recent)} récentes, {len(others)} autres")


if __name__ == "__main__":
    main()
