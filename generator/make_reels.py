#!/usr/bin/env python3
"""Générateur de Reels animés de Pegasus Assurances (vidéo verticale 1080 x 1920, MP4).

Usage : python3 -I make_reels.py posts.json dossier_de_sortie [--covers-only] [--sheet planche.jpg] [--noel | --sans-noel]

posts.json : le même fichier que pour make_visuals.py, liste d'objets
{"file", "tag", "headline", "sub", "cta", "note"}.
Pour chaque post "AAAA-MM-JJ-N.png", le script crée :
  - AAAA-MM-JJ-N.mp4        : Reel de 8,5 s (H.264, 30 i/s, piste audio silencieuse, démarrage rapide)
  - AAAA-MM-JJ-N-cover.jpg  : image de couverture (dernière image, 1080 x 1920)
--covers-only : ne produit que les couvertures (test rapide de mise en page).
--sheet       : enregistre une planche-contact des couvertures (à ouvrir pour vérifier les textes).
Thème de Noël (flocons, guirlande lumineuse, boules suspendues, étoiles scintillantes) :
  --noel / --sans-noel : forcent le thème pour tous les posts ; sinon le champ "noel" (true/false) d'un post décide ;
  à défaut, le thème est automatique du 1er décembre au 6 janvier (date lue dans le nom du fichier, AAAA-MM-JJ-N.png).

La page animée (reel/template.html) tourne dans Chromium (Playwright) avec Three.js pour la médaille 3D ;
les images sont envoyées une à une à ffmpeg, qui écrit un seul fichier MP4 par post.
Le script affiche « ATTENTION » si un texte est trop long : raccourcir ce texte et regénérer.
"""
import datetime
import functools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REEL = os.path.join(HERE, "reel")
W, H, FPS, DURATION, COVER_T = 1080, 1920, 30, 8.5, 8.3
FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter",
             "/usr/share/fonts/truetype/dejavu"]
FONTS = {  # nom dans la page -> polices candidates, par ordre de préférence
    "disp": ("InterDisplay-ExtraBold.otf", "Inter-ExtraBold.otf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf"),
    "bold": ("Inter-Bold.otf", "DejaVuSans-Bold.ttf"),
    "semi": ("Inter-SemiBold.otf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf"),
    "med": ("Inter-Medium.otf", "Inter-Regular.otf", "DejaVuSans.ttf"),
    "reg": ("Inter-Regular.otf", "DejaVuSans.ttf"),
}


def find_font(names):
    for name in names:
        for d in FONT_DIRS:
            path = os.path.join(d, name)
            if os.path.exists(path):
                return path
    raise SystemExit("Police introuvable : " + ", ".join(names))


def prepare(tmp):
    """Copie la page, la bibliothèque 3D, les polices et le logo dans un dossier de travail."""
    shutil.copy(os.path.join(REEL, "template.html"), os.path.join(tmp, "index.html"))
    shutil.copytree(os.path.join(REEL, "vendor"), os.path.join(tmp, "vendor"))
    os.makedirs(os.path.join(tmp, "assets"))
    for key, names in FONTS.items():
        shutil.copy(find_font(names), os.path.join(tmp, "assets", key + ".otf"))
    logo = os.path.join(HERE, "logo_clean.png")
    if not os.path.exists(logo):
        logo = os.path.join(HERE, "logo.png")
    shutil.copy(logo, os.path.join(tmp, "assets", "logo.png"))


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def ffmpeg_cmd(tmp_out):
    return ["ffmpeg", "-y", "-loglevel", "error",
            "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-map", "0:v", "-map", "1:a", "-shortest",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high", "-level", "4.1",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", tmp_out]


def festive(post, stem, force):
    """Thème de Noël : forcé par --noel / --sans-noel, sinon champ "noel" du post, sinon automatique
    du 1er décembre au 6 janvier (date AAAA-MM-JJ lue dans le nom du fichier)."""
    if force is not None:
        return force
    if "noel" in post:
        v = post["noel"]
        if isinstance(v, str):  # "false" / "non" ne doivent pas être lus comme vrai
            return v.strip().lower() in ("1", "true", "vrai", "oui", "yes")
        return bool(v)
    try:
        d = datetime.date.fromisoformat(stem[:10])
    except ValueError:
        return False
    return d.month == 12 or (d.month == 1 and d.day <= 6)


def make_sheet(covers, out):
    from PIL import Image
    sc = 0.45
    tw, th = int(W * sc), int(H * sc)
    sheet = Image.new("RGB", (tw * len(covers) + 10 * (len(covers) - 1), th), (60, 60, 60))
    for i, path in enumerate(covers):
        sheet.paste(Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS), (i * (tw + 10), 0))
    sheet.save(out, quality=90)


def main():
    args = sys.argv[1:]
    covers_only = "--covers-only" in args
    force_noel = True if "--noel" in args else (False if "--sans-noel" in args else None)
    sheet_path = None
    if "--sheet" in args:
        i = args.index("--sheet")
        sheet_path = args[i + 1]
        del args[i:i + 2]
    frames = []                                  # --frames 1.2,3.3 : images intermédiaires (mise au point)
    if "--frames" in args:
        i = args.index("--frames")
        frames = [float(x) for x in args[i + 1].split(",")]
        del args[i:i + 2]
    args = [a for a in args if a not in ("--covers-only", "--noel", "--sans-noel")]
    if len(args) < 2:
        raise SystemExit(__doc__)
    posts_file, out_dir = args[0], args[1]
    if not covers_only and not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg introuvable")
    os.makedirs(out_dir, exist_ok=True)
    with open(posts_file, encoding="utf-8") as fh:
        posts = json.load(fh)

    from playwright.sync_api import sync_playwright
    failures, covers, t_start = [], [], time.time()
    with tempfile.TemporaryDirectory() as tmp:
        prepare(tmp)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=tmp))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            logs = []
            page.on("pageerror", lambda e: logs.append("ERREUR PAGE : %s" % e))
            page.goto("http://127.0.0.1:%d/index.html" % srv.server_address[1])
            try:
                page.wait_for_function("window.READY === true", timeout=90000)
            except Exception:
                print("\n".join(logs))
                raise
            for post in posts:
                stem = os.path.splitext(post["file"])[0]
                try:
                    noel = festive(post, stem, force_noel)
                    info = page.evaluate("p => window.setup(p)", dict(post, noel=noel))
                    print("%s : %s | titre %d px sur %d ligne(s), sous-titre %d px sur %d ligne(s)%s"
                          % (stem, info["mode"], info["headSize"], info["headLines"], info["subSize"], info["subLines"],
                             " | thème de Noël" if noel else ""))
                    for w in info["warnings"]:
                        print("ATTENTION (%s) : %s" % (stem, w))
                    page.evaluate("t => window.renderFrame(t)", COVER_T)
                    cover = os.path.join(out_dir, stem + "-cover.jpg")
                    page.screenshot(path=cover, type="jpeg", quality=93)
                    covers.append(cover)
                    for ft in frames:
                        page.evaluate("t => window.renderFrame(t)", ft)
                        page.screenshot(path=os.path.join(out_dir, "%s-t%.1f.jpg" % (stem, ft)), type="jpeg", quality=92)
                    if covers_only:
                        continue
                    out = os.path.join(out_dir, stem + ".mp4")
                    tmp_out = os.path.join(out_dir, stem + ".tmp.mp4")     # nom temporaire qui finit par .mp4
                    ff = subprocess.Popen(ffmpeg_cmd(tmp_out), stdin=subprocess.PIPE)
                    for i in range(int(round(DURATION * FPS))):
                        page.evaluate("t => window.renderFrame(t)", i / FPS)
                        ff.stdin.write(page.screenshot(type="jpeg", quality=92))
                    ff.stdin.close()
                    if ff.wait() != 0:
                        raise RuntimeError("ffmpeg a échoué")
                    os.replace(tmp_out, out)                               # renommé seulement si ffmpeg a réussi
                    print("ok : %s (%.1f Mo)" % (out, os.path.getsize(out) / 1e6), flush=True)
                except Exception:
                    traceback.print_exc()
                    failures.append(stem)
                    for leftover in (os.path.join(out_dir, stem + ".tmp.mp4"),):
                        if os.path.exists(leftover):
                            os.remove(leftover)
            browser.close()
        if logs:
            print("\n".join(logs))
    if sheet_path and covers:
        make_sheet(covers, sheet_path)
        print("planche-contact :", sheet_path)
    print("terminé en %.0f s%s" % (time.time() - t_start, (" | ÉCHECS : " + ", ".join(failures)) if failures else ""))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
