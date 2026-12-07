#!/usr/bin/env python3
"""Télécharge UNIQUEMENT des visuels officiels Rockstar dans assets/official/.
- packs zip officiels (page rockstargames.com/VI/media) :
    captures            -> assets/official/screenshots/People|Places/
    Ultimate Edition    -> assets/official/screenshots/Ultimate Edition/
    Vintage Vice City   -> assets/official/screenshots/Vintage Vice City Pack/
    artworks/wallpapers -> assets/official/artworks/<oeuvre>/ (sans les *_Printable géants)
- visuels propres au site (images de trailers, posters, mascottes, promo) -> assets/official/site/
- boucles vidéo muettes du site rockstargames.com/VI -> assets/official/loops/
Tout domaine autre que Rockstar est refusé. Un pack déjà présent n'est pas retéléchargé (--force pour forcer).
Les visuels à ne pas utiliser sont listés dans assets/official/AVOID.txt (non géré ici).
"""
import io, os, re, struct, sys, urllib.parse, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OFF = os.path.join(ROOT, "assets", "official")
ALLOWED = {"www.rockstargames.com", "media-rockstargames-com.akamaized.net"}
UA = {"User-Agent": "Mozilla/5.0"}
DL = "https://media-rockstargames-com.akamaized.net/VI/downloads/"
MEDIA = "https://www.rockstargames.com/VI/_next/static/media/"
FORCE = "--force" in sys.argv

# (url du zip, dossier cible relatif à assets/official, sous-dossier à vérifier pour sauter)
PACKS = [
    (DL + "screenshots/GTAVI_Screenshots.zip", "screenshots", "screenshots/People"),
    (DL + "screenshots/GTAVI_Ultimate_Edition_Benefits.zip", "screenshots/Ultimate Edition", "screenshots/Ultimate Edition"),
    (DL + "screenshots/GTAVI_Vintage_Vice_City_Pack.zip", "screenshots/Vintage Vice City Pack", "screenshots/Vintage Vice City Pack"),
    (DL + "artwork_wallpapers/GTAVI_Artwork_Wallpapers.zip", "artworks", "artworks/Jason_and_Lucia_01"),
]

# Visuels vus sur rockstargames.com/VI (accueil, /media, /launch-gallery, /only-in-leonida) et newswire.
# Nom local stable -> fichier du CDN Next.js (le suffixe change si Rockstar republie : mettre à jour ici).
SITE = {
    # images des trailers (captures de film, pas dans le pack de captures)
    "site/People/Jason_and_Lucia_Embrace_Boardwalk.jpg": "desktop.07erco1z1s9l~.jpg",
    "site/People/Jason_and_Lucia_Embrace_Boardwalk_vertical.jpg": "mobile.01e24lvhdu677.jpg",
    "site/People/Jason_Night_Hug.jpg": "desktop.0f24gg8jqbkum.jpg",
    "site/People/Jason_Night_Hug_vertical.jpg": "mobile.0jzys13fkqnae.jpg",
    "site/People/Lucia_Car_Window.jpg": "desktop.0_53mkj1.jocy.jpg",
    "site/People/Lucia_Car_Window_vertical.jpg": "mobile.02k0a_sb5-8k7.jpg",
    "site/People/Jason_and_Lucia_Green_Car_Beach.jpg": "desktop.0iky3x6.hl8fo.jpg",
    "site/People/Jason_and_Lucia_Green_Car_Beach_vertical.jpg": "mobile.0xsc-b1pnezup.jpg",
    "site/People/Jason_and_Lucia_Truck_Trunk.jpg": "desktop.0zwg6wdya.x1t.jpg",
    "site/People/Jason_and_Lucia_Truck_Trunk_vertical.jpg": "mobile.16wml24njlfle.jpg",
    "site/People/Jason_and_Lucia_Heist_vertical.jpg": "mediaMobile.0p_yfitphljim.jpg",
    "site/People/Jason_and_Lucia_Heist_wide.jpg": "mediaDesktop.11iioep6d3wsf.jpg",
    "site/People/Cal_Hampton_Pool_wide.jpg": "onlyInLeonidaDesktop.15y2n40f3axwo.jpg",
    "site/People/Cal_Hampton_Pool_vertical.jpg": "onlyInLeonidaMobile.0mupfnk-x6x~r.jpg",
    "site/People/Seaplane_Drop_square.jpg": "poster.0-ev6i8jbkd19.jpg",
    "site/People/Brian_Heder_Hangar_square.jpg": "poster.02s1e65vr67eq.jpg",
    "site/People/DreQuan_Priest_Studio_square.jpg": "poster.0dgzn0invq.yx.jpg",
    "site/People/Boobie_Ike_Closeup_square.jpg": "poster.0fhh.f~4df8kw.jpg",
    # personnages détourés (PNG transparent, artwork officiel)
    "site/Characters/DreQuan_Priest_cutout.png": "Hero_FG.0ez3jb7w2q39u.png",
    "site/Characters/Raul_Bautista_cutout.png": "Hero_FG.0h5t5_ma41g2r.png",
    "site/Characters/Boobie_Ike_cutout.png": "Hero_FG.0p~ee~e~y9.k2.png",
    "site/Characters/Real_Dimez_cutout.png": "Hero_FG.0wrnrybv1hq2h.png",
    "site/Characters/Cal_Hampton_cutout.png": "Hero_FG.0zlb-yol13~s9.png",
    # décors d'artworks (sans personnage)
    "site/Backgrounds/Bridge_Mangroves.jpg": "Hero_BG.0dwp8ucivdr~j.jpg",
    "site/Backgrounds/Boat_Hangar.jpg": "Hero_BG.0p-kp~u8~u~-v.jpg",
    "site/Backgrounds/Ocean_View_Hotel.jpg": "Hero_BG.0vm~96xn2g1_l.jpg",
    "site/Backgrounds/Mural_Lot.jpg": "Hero_BG.0xs9poewzot23.jpg",
    # lieux (format 3:2, sans cadre de carte postale)
    "site/Places/Vice_City_Port_Dusk.jpg": "desktop.00.5pzu2sm-z4.jpg",
    "site/Places/Vice_City_Port_Dusk_vertical.jpg": "mobile.0mi46.hy2kwfa.jpg",
    "site/Places/Vice_City_Aerial.jpg": "poster.03hy0_cb3li0-.jpg",
    "site/Places/Ambrosia_Refinery.jpg": "poster.0cbnc0-35neev.jpg",
    "site/Places/Grassrivers_Sunset.jpg": "poster.0q6dkw_b2u02f.jpg",
    "site/Places/Leonida_Keys_Aerial.jpg": "poster.13r.65m29y5~z.jpg",
    "site/Places/Port_Gellhorn_Night.jpg": "poster.15pqq49m2stxb.jpg",
    "site/Places/Mount_Kalaga_River.jpg": "poster.17wlh6xi7ljz9.jpg",
    "site/Places/Vice_City_Map_wide.jpg": "mapPromoCard.0gcwsrkum~6o_.jpg",
    "site/Places/Vice_City_Map_vertical.jpg": "mapPromoCardMobile.10u5jrd23dmdq.jpg",
    # mascottes officielles (PNG transparent)
    "site/Mascots/Sun.png": "poster.01rwkio33~ckl.png",
    "site/Mascots/Lowrider_Frog.png": "poster.0-z03r2w7a0qd.png",
    "site/Mascots/Manatee.png": "poster.0e9tstcjv0wjq.png",
    "site/Mascots/Flamingo.png": "poster.0v1cz_bp10xu3.png",
    "site/Mascots/Alligator.png": "poster.13qatrg~b3oqc.png",
    "site/Mascots/Crab.png": "poster.14d0~mder2ihs.png",
    "site/Mascots/Vice_City_Leonida_Collage.png": "intro.081gaz4~3wox-.png",
    "site/Mascots/Vice_City_Goodtime_State_Logo.png": "collectorsMobile.09~60xnm5q~pr.png",
    # jaquettes, éditions, promo, produits officiels
    "site/Promo/Cover_Art_Standard_4x5.jpg": "GTAVI_FOB_StandardEdition_Desktop.09clbpu8-nv8i.jpg",
    "site/Promo/Cover_Art_Ultimate_Edition_4x5.jpg": "GTAVI_FOB_UltimateEdition_Desktop_en_us.04i20kdr.r_mm.jpg",
    "site/Promo/Ultimate_Edition_vertical.jpg": "ultimate_mobile_en_us.03~7e7tlo4k4r.jpg",
    "site/Promo/Ultimate_Edition_wide.jpg": "ultimate_desktop_en_us.0~shc~hnjifzu.jpg",
    "site/Promo/The_Album_Deluxe_Edition.jpg": "178ok8411a55o5.0bzs42.6~szfb.jpg",
    "site/Promo/GTA_Plus_Car_wide.jpg": "gtaplusDesktop.0tq_of6u58s3a.jpg",
    "site/Promo/GTA_Plus_Car_vertical.jpg": "gtaplusMobile.0avqv00~gwp03.jpg",
    "site/Promo/Merch_Collection.jpg": "759127o57o8148.10o2xx0.4~r9c.jpg",
    "site/Promo/Merch_Vice_Jacket_vertical.jpg": "GTAVI_Merch_PromoCard.0oie7swclpksy.jpg",
}


def get(url):
    host = urllib.parse.urlparse(url).hostname
    if host not in ALLOWED:
        sys.exit(f"[REFUS] domaine non officiel : {host}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
        return r.read()


def unpack(url, dest):
    z = zipfile.ZipFile(io.BytesIO(get(url)))
    n = 0
    for m in z.infolist():
        name = os.path.normpath(m.filename)
        if (m.is_dir() or name.startswith("..") or os.path.isabs(name)
                or not name.lower().endswith((".jpg", ".png")) or "Printable" in name):
            continue
        dst = os.path.join(OFF, dest, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(z.read(m))
        n += 1
    print(f"  + {n} fichiers -> {dest}/")


def size_of(path):
    """Largeur x hauteur sans dépendance (JPEG/PNG)."""
    try:
        with open(path, "rb") as f:
            head = f.read(26)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                return w, h
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                if b[0] in (0xC0, 0xC1, 0xC2):
                    f.read(3)
                    h, w = struct.unpack(">HH", f.read(4))
                    return w, h
                ln = struct.unpack(">H", f.read(2))[0]
                f.seek(ln - 2, 1)
    except Exception:
        return None


def fmt(path):
    s = size_of(path)
    if not s:
        return "?"
    w, h = s
    r = w / h
    kind = "paysage" if r > 1.2 else ("portrait" if r < 0.85 else "carré")
    return f"{w}x{h} {kind}"


def source_of(rel):
    for url, dest, _ in PACKS:
        if dest != "screenshots" and rel.startswith(dest + "/"):
            return url
    if rel.startswith("screenshots/"):
        return PACKS[0][0]
    if rel in SITE:
        return MEDIA + SITE[rel]
    if rel.startswith("loops/"):
        return "https://www.rockstargames.com/VI"
    return "?"


def main():
    os.makedirs(os.path.join(OFF, "loops"), exist_ok=True)
    html = get("https://www.rockstargames.com/VI").decode("utf-8", "ignore")
    html += get("https://www.rockstargames.com/VI/media/screenshots").decode("utf-8", "ignore")

    print("packs officiels (zip)...")
    for url, dest, marker in PACKS:
        if not FORCE and os.path.isdir(os.path.join(OFF, marker)) and os.listdir(os.path.join(OFF, marker)):
            print(f"  = déjà présent : {dest}/")
            continue
        unpack(url, dest)

    print("visuels du site...")
    for rel, fn in SITE.items():
        dst = os.path.join(OFF, rel)
        if os.path.isfile(dst) and not FORCE:
            continue
        try:
            data = get(MEDIA + fn)
        except Exception as e:  # le suffixe a pu changer : ne pas bloquer le reste
            print(f"  ! introuvable ({e}) : {fn} -> mettre à jour SITE dans fetch_assets.py")
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
        print("  +", rel)

    print("boucles vidéo du site...")
    known = set(os.listdir(os.path.join(OFF, "loops")))
    for path in sorted(set(re.findall(r"/VI/_next/static/media/1280_hvec[^\"' ]*\.mp4", html))):
        name = "site_" + re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(path))
        if name not in known:
            with open(os.path.join(OFF, "loops", name), "wb") as f:
                f.write(get("https://www.rockstargames.com" + path))
            print("  +", name)

    # index pour le Scénariste
    avoid = set()
    if os.path.isfile(os.path.join(OFF, "AVOID.txt")):
        avoid = {l.strip() for l in open(os.path.join(OFF, "AVOID.txt")) if l.strip() and not l.startswith("#")}
    rows = ["# Visuels officiels Rockstar (source : rockstargames.com)", "",
            "Crédit : © Rockstar Games / Take-Two Interactive · Unofficial fan content", "",
            "❌ = listé dans AVOID.txt (refusé par make.py / explain.py).", "",
            "| fichier | sujet | format | source |", "|---|---|---|---|"]
    for d, _, files in sorted(os.walk(OFF)):
        for fn in sorted(files):
            if fn.lower().endswith((".jpg", ".png", ".mp4")):
                rel = os.path.relpath(os.path.join(d, fn), OFF)
                mark = "❌ " if rel in avoid else ""
                f = "vidéo muette" if fn.endswith(".mp4") else fmt(os.path.join(d, fn))
                rows.append(f"| {mark}{rel} | {os.path.basename(d)} | {f} | {source_of(rel)} |")
    open(os.path.join(OFF, "INDEX.md"), "w").write("\n".join(rows) + "\n")
    print("[OK] assets/official/INDEX.md à jour")


if __name__ == "__main__":
    main()
