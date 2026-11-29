"""Ciel depuis une image (essai 2026-11-29, copie ctr_tools_sky).

Ciel du jeu = boite a ciel : modele sky/Octane/<Txxx>_Skybox.igz (cube de ~1270 m centre sur la camera ; face du haut +
4 cotes de l'horizon (~6 deg sous les yeux) au haut, chaque face reprise en miroir dessous) ; un materiau
« Octane_skybox_materials,<Txxx>_Skybox,... » ; une texture ColorMap BC1 par face (haut 1024 x 1024, cotes 1024 x 512).
Lignes des textures : v = 0 (1re ligne) a l'horizon, comme les UV lus par preview.model_preview.

Le ciel de Crash Cove (gabarit) est dans update2.pak, partage par toutes les pistes creees : le ciel fabrique est une COPIE
a un nom propre a la piste (modele, materiau, 5 textures), jamais une reecriture de l'original.

Image -> faces : chaque texel de chaque face est ramene a sa direction dans le cube (triangles de la face, UV -> position),
puis la couleur est lue dans l'image :
  * panorama 360 (rapport 1,8 a 2,2) : projection equirectangulaire exacte ;
  * photo : enroulee sur 360 deg en deux copies miroir (pas de couture), le bas de la photo a l'horizon, sa hauteur
    proportionnelle a sa largeur (180 deg) ; au-dessus, fondu vers la couleur du haut de la photo ; sous l'horizon, la
    couleur du bas.
Ambiance : couleurs de l'horizon (0-10 deg), du zenith (60-90 deg) et des zones les plus claires (1 %), luminosite.
"""
import io
import math
import re

import numpy as np

TEMPLATE_TRACK = 'T111_Crash_Cove'
TEMPLATE_PAK = 't111_crash_cove.pak'
TEMPLATE_MODEL = 'sky/Octane/T111_Skybox.igz'
TEMPLATE_KEY = 'T111_Skybox'              # dans les noms du modele, du materiau et des textures


def names(track):
    """Noms du ciel fabrique pour la piste : modele, nom dans _farSkyModelName4, cle a remplacer dans les noms."""
    key = f'{track}_SkyImg'
    return {'key': key, 'model': f'sky/Octane/{key}.igz', 'sky_name': f'Octane\\{key}'}


# -- image source -> couleur d'une direction --------------------------------------------------------------------------
def load_image(data, max_w=4096):
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert('RGB')
    if im.width > max_w:
        im = im.resize((max_w, max(1, round(im.height * max_w / im.width))), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def detect_mode(img):
    h, w = img.shape[:2]
    return 'panorama' if 1.8 <= w / h <= 2.2 else 'photo'


def _bilinear(img, x, y):
    """Echantillons bilineaires (x, y en pixels, tableaux), bords colles."""
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a, b = img[y0, x0], img[y0, x0 + 1]
    c, d = img[y0 + 1, x0], img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def detect_horizon(img):
    """Ligne d'horizon d'une photo (0 = haut, 1 = bas) : premiere bande de lignes (en partant du haut) ou le ciel
    (pixels bleutes et clairs, ou nuages blancs) n'est plus majoritaire. 1.0 si toute la photo est du ciel."""
    # 2026-11-29 : la 1re version ne reconnaissait que le ciel bleu (couchant rose / orange pris pour du sol) : on cherche
    # maintenant la ligne ou la couleur change le plus nettement entre le dessus et le dessous, de preference vers un
    # dessous plus sombre (sol), sans regarder la teinte ; aucune rupture nette -> toute la photo est du ciel
    h = img.shape[0]
    rows = img.mean(1)                                       # couleur moyenne de chaque ligne
    lum = rows @ np.array([0.2126, 0.7152, 0.0722])
    k = max(3, h // 25)
    best, best_y = 0.0, None
    for y in range(max(k, int(h * 0.15)), min(h - k, int(h * 0.97))):
        above, below = rows[y - k:y].mean(0), rows[y:y + k].mean(0)
        score = float(np.abs(above - below).sum())
        if lum[y:y + k].mean() >= lum[y - k:y].mean():
            score *= 0.5                                     # dessous plus clair : moins probablement le sol
        score *= 0.85 + 0.15 * y / h                         # a egalite, l'horizon le plus bas
        if score > best:
            best, best_y = score, y
    return round(best_y / h, 3) if best_y is not None and best > 0.12 else 1.0


def sampler(img, mode, rotation=0.0, horizon=None):
    """f(directions (n, 3), z vers le haut) -> couleurs (n, 3) 0..1. rotation (deg) : tourne le ciel autour de la verticale.
    horizon (photo) : ligne d'horizon de la photo (0 haut .. 1 bas ; None : detectee)."""
    h, w = img.shape[:2]
    rot = math.radians(rotation)
    if mode == 'panorama':
        def f(d):
            lon = np.arctan2(d[:, 1], d[:, 0]) + rot
            lat = np.arcsin(np.clip(d[:, 2], -1, 1))
            x = ((lon / (2 * math.pi) + 0.5) % 1.0) * (w - 1)
            y = (0.5 - lat / math.pi) * (h - 1)
            return _bilinear(img, x, y)
        return f
    hz = detect_horizon(img) if horizon is None else min(1.0, max(0.05, float(horizon)))
    yh = hz * (h - 1)                                       # ligne de la photo posee sur l'horizon du jeu
    scale = math.pi / w                                     # radians par pixel : une copie = 180 deg de large
    if yh * scale > math.radians(85.0):                     # ciel de la photo plus haut que 85 deg : resserre
        scale = math.radians(85.0) / max(yh, 1.0)
    top = img[: max(1, h // 12)].reshape(-1, 3).mean(0)     # couleur du haut de la photo (zenith)
    bottom = img[-max(1, h // 20):].reshape(-1, 3).mean(0)
    top_lat = yh * scale

    def f(d):
        lon = np.arctan2(d[:, 1], d[:, 0]) + rot
        lat = np.arcsin(np.clip(d[:, 2], -1, 1))
        t = ((lon + math.pi) / (2 * math.pi) % 1.0) * 2.0  # deux copies sur le tour
        x = np.where(t < 1.0, t, 2.0 - t) * (w - 1)        # la 2e en miroir : bords qui se raccordent
        y = yh - lat / scale                                # au-dessus de l'horizon : lignes vers le haut de la photo
        col = _bilinear(img, x, y)
        above = np.clip((lat - top_lat) / math.radians(20.0), 0, 1)[:, None]   # au-dessus de la photo : fondu vers le zenith
        col = col * (1 - above) + top * above
        below = (y > h - 1)[:, None]                        # sous le bas de la photo : couleur du bas
        return np.where(below, bottom, col)
    f.horizon = hz
    return f


# -- faces de la boite a ciel ----------------------------------------------------------------------------------------
def face_layout(model_bytes, read):
    """[{ns (texture), tris: [(P (3,3), UV (3,2))]}] par face (groupe du modele)."""
    import preview
    m = preview.model_preview(model_bytes, read)
    P = np.asarray(m['positions'], np.float64).reshape(-1, 3)
    UV = np.asarray(m['uvs'], np.float64).reshape(-1, 2)
    I = np.asarray(m['indices'], np.int64)
    out = []
    for start, n, tex in m['groups']:
        ns = tex[0] if isinstance(tex, (tuple, list)) else tex
        tris = [(P[I[k:k + 3]], UV[I[k:k + 3]]) for k in range(start, start + n, 3)]
        out.append({'ns': ns, 'tris': tris})
    return out


def render_face(tris, width, height, sample):
    """Image (height, width, 3) d'une face : chaque texel -> position par les triangles (en UV) -> direction -> couleur.
    Triangles du haut dessines en dernier (la moitie miroir sous l'horizon partage les memes UV)."""
    u = (np.arange(width) + 0.5) / width
    v = (np.arange(height) + 0.5) / height
    U, V = np.meshgrid(u, v)
    pts = np.stack([U.ravel(), V.ravel()], 1)
    pos = np.full((len(pts), 3), np.nan)
    for P, T in sorted(tris, key=lambda t: t[0][:, 2].mean()):
        a, b, c = T
        m = np.array([b - a, c - a]).T
        if abs(np.linalg.det(m)) < 1e-12:
            continue
        lam = np.linalg.solve(m, (pts - a).T).T                      # coordonnees barycentriques (l1, l2)
        l1, l2 = lam[:, 0], lam[:, 1]
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
        q = P[0] + l1[:, None] * (P[1] - P[0]) + l2[:, None] * (P[2] - P[0])
        pos[inside] = q[inside]
    miss = np.isnan(pos[:, 0])
    if miss.any():                                                    # texels hors triangles (bords) : voisin
        pos[miss] = np.nanmean(pos, 0)
    d = pos / np.maximum(np.linalg.norm(pos, axis=1, keepdims=True), 1e-9)
    return sample(d).reshape(height, width, 3)


def _png(rgb):
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgb * 255 + 0.5, 0, 255).astype(np.uint8), 'RGB').save(buf, 'PNG')
    return buf.getvalue()


# -- analyse des couleurs (ambiance) ----------------------------------------------------------------------------------
def analyse(sample, n=20000, seed=1):
    """{horizon, zenith, bright, mean (rgb 0..1), luminance} sur des directions tirees au hasard dans le ciel."""
    rng = np.random.default_rng(seed)
    lon = rng.uniform(-math.pi, math.pi, n)
    lat = np.arcsin(rng.uniform(0, 1, n))                            # uniforme sur la demi-sphere
    d = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 1)
    c = sample(d)
    L = c @ np.array([0.2126, 0.7152, 0.0722])
    hz = c[lat < math.radians(10)].mean(0)
    zn = c[lat > math.radians(60)].mean(0)
    br = c[L >= np.quantile(L, 0.99)].mean(0)
    mx, mn = c.max(1), c.min(1)
    sat = np.where(mx > 1e-3, (mx - mn) / np.maximum(mx, 1e-3), 0)
    return {'horizon': hz.tolist(), 'zenith': zn.tolist(), 'bright': br.tolist(), 'mean': c.mean(0).tolist(),
            'luminance': float(L.mean()), 'saturation': float(sat.mean()),
            # voile : horizon proche du zenith (ciel laiteux, brume) -> 1 ; ciel tres contraste -> 0
            'haze': float(max(0.0, 1.0 - np.abs(hz - zn).sum() / 0.9))}


def weather_of(a):
    """Meteo probable de l'image : 'ash' (rougeoyant et sombre), 'storm' (gris tres sombre), 'rain' (gris couvert),
    'snow' (blanc froid et terne), '' (rien de particulier)."""
    hz, mean = np.asarray(a['horizon']), np.asarray(a['mean'])
    lum, sat = a['luminance'], a.get('saturation', 0.3)
    if lum < 0.4 and mean[0] > mean[2] * 1.35 and hz[0] > hz[2] * 1.5:
        return 'ash'
    if sat < 0.16 and lum < 0.2:
        return 'storm'
    if sat < 0.16 and lum < 0.55:
        return 'rain'
    if sat < 0.16 and lum >= 0.6 and mean[2] >= mean[0] * 0.98:
        return 'snow'
    return ''


def tune(a, ref, base):
    """Reglages d'ambiance complets pour ressembler a l'image a, partant de l'eclairage `base` (valeurs de la piste dont
    le ciel sert de base, analyse ref de ce ciel) : couleurs (ambiance_values), exposition d'apres la luminosite,
    saturation d'apres celle de l'image, densite du brouillard d'apres le voile, ambiance jour / couchant / nuit si elle
    differe de celle du ciel de base. -> {cle: valeur} (cles de server.AMBIANCE_FIELDS)."""
    from_presets = {}
    if ref and kind_of(a) != kind_of(ref):
        from_presets = dict(PRESET_HINTS.get(kind_of(a), {}))
    v = {**from_presets, **ambiance_values(a)}
    if ref:
        ratio = max(a['luminance'], 0.02) / max(ref['luminance'], 0.02)
        e0 = float(base.get('exposure', 0.0))
        v['exposure'] = round(e0 + max(-6.0, min(4.0, 3.0 * math.log2(ratio))), 2)
        s0 = float(base.get('saturation', 0.0))
        v['saturation'] = round(s0 + max(-15.0, min(15.0, (a.get('saturation', 0.3) - ref.get('saturation', 0.3)) * 40)), 1)
        f0 = float(base.get('fog_density', 0.0015)) or 0.0015
        f = f0 * (1 + 1.5 * (a.get('haze', 0.3) - ref.get('haze', 0.3)))
        v['fog_density'] = round(min(0.006, max(f0 * 0.3, f)), 5)
    return v


# reglages de jour / couchant / nuit (copie de server.AMBIANCE_PRESETS, sans les couleurs : elles viennent de l'image)
PRESET_HINTS = {
    'day': {},
    'evening': {'sun_intensity': 5.5, 'ambient': 0.85, 'sky_sun': 3.0},
    'night': {'sun_intensity': 0.7, 'ambient': 0.35, 'sky_sun': 0.0, 'sunshaft': 0.0, 'sky_fade': 0.7, 'fog_start': 2500.0}}


def _norm(c, floor=0.05):
    c = np.maximum(np.asarray(c, np.float64), floor)
    return (c / c.max()).round(3).tolist()


def ambiance_values(a):
    """Reglages d'ambiance (cles de server.AMBIANCE_FIELDS) tires des couleurs de l'image ; le reste vient de la piste dont
    le ciel ressemble le plus (atmosphere de base). Brouillard = horizon (le decor lointain se fond dans le ciel),
    reflets des nuages / soleil = zones claires, teinte = dominante legere de l'image."""
    hz, br, mean = (np.asarray(a[k]) for k in ('horizon', 'bright', 'mean'))
    tint = 0.85 + 0.15 * np.asarray(_norm(mean))
    v = {'fog_color': np.clip(hz, 0, 1).round(3).tolist(), 'fog_sun_color': _norm(br), 'clouds_color': _norm(br),
         'sunshaft_color': _norm(br), 'tint': tint.round(3).tolist()}
    if a['luminance'] > 0.18:                                        # ciel de jour / couchant : soleil de la couleur claire
        v['sun_color'] = _norm(br)
    return v


def kind_of(a):
    """'night' | 'evening' | 'day' d'apres la luminosite et la chaleur de l'horizon."""
    hz = np.asarray(a['horizon'])
    if a['luminance'] < 0.16:
        return 'night'
    if hz[0] > hz[2] * 1.2 and hz[0] > 0.35:
        return 'evening'
    return 'day'


def closest(a, refs):
    """Cle de la reference {key: analyse} dont horizon + zenith ressemblent le plus (distance de couleurs)."""
    def dist(b):
        return sum(float(np.sum((np.asarray(a[k]) - np.asarray(b[k])) ** 2)) for k in ('horizon', 'zenith', 'mean'))
    return min(refs, key=lambda k: dist(refs[k])) if refs else None


# -- fichiers du ciel fabrique ---------------------------------------------------------------------------------------
def _rename_strings(z, old, new):
    """Chaines du fichier (refs RSTT) et EXNM contenant `old` -> `new` ; TDEP refait."""
    from model_build import encode_tdep, tdep_entries
    for p in list(z.offset_sets.get('RSTT', ())):
        try:
            s = z.string(z.u32(p))
        except Exception:  # noqa: BLE001 - reference hors table : laissee
            continue
        if s and old in s:
            z.set_string_ref(p, s.replace(old, new))
    for i, (name, ns) in enumerate(z.ext_names):
        if old in (name or '') or old in (ns or ''):
            nn, nns = (name or '').replace(old, new), (ns or '').replace(old, new)
            flag = z._exnm_raw[i][1] & 0x80000000
            z.ext_names[i] = (nn, nns)
            z._exnm_raw[i] = (z.add_string(nn), z.add_string(nns) | flag)
    deps = [(a.replace(old, new), b.replace(old, new)) for a, b in tdep_entries(z)]
    if deps:
        z.fixups['TDEP'] = (len(deps), encode_tdep(sorted(deps, key=lambda p: (p[0].lower(), p[1].lower()))))


def build_sky(track, image_bytes, read, mode='auto', rotation=0.0, horizon=None):
    """Ciel fabrique pour la piste depuis l'image. read(chemin logique) -> octets du jeu (gabarit Crash Cove).
    -> {files: {chemin logique: octets}, model, sky_name, faces: {ns: png}, analysis, mode}."""
    import texture_build
    from igz import IgzFile
    from model_build import tdep_entries
    nm = names(track)
    img = load_image(image_bytes)
    mode = detect_mode(img) if mode == 'auto' else mode
    sample = sampler(img, mode, rotation, horizon)
    model = read(TEMPLATE_MODEL)
    layout = face_layout(model, lambda lg, pak=None: read(lg))
    files, faces, repl = {}, {}, {}
    for face in layout:
        old_ns = face['ns']
        new_ns = old_ns.replace(f'{TEMPLATE_TRACK}!{TEMPLATE_KEY}', f'{track}!{nm["key"]}')
        if new_ns == old_ns:
            raise ValueError(f'texture de ciel inattendue : {old_ns}')
        tpl = read(f'textures/{old_ns}.igz')
        info = texture_build.texture_info(tpl)
        rgb = render_face(face['tris'], info['width'], info['height'], sample)
        png = _png(rgb)
        faces[new_ns] = png
        files[f'textures/{new_ns}.igz'] = texture_build.build_color_texture(tpl, png, f'_{nm["key"]}_{len(faces)}')
        repl[old_ns] = new_ns
    # materiau : copie dont les textures sont les nouvelles, renommee (nom de fichier = espace de noms)
    (mat_ns, mat_path), = [d for d in tdep_entries(IgzFile(model)) if d[1].startswith('materials:/')]
    mat_lg = 'materialinstances/' + mat_path.split(':/', 1)[1]
    mat = IgzFile(texture_build.retarget_material(read(mat_lg), repl))
    _rename_strings(mat, TEMPLATE_KEY, nm['key'])
    files[mat_lg.replace(TEMPLATE_KEY, nm['key'])] = mat.to_bytes()
    # modele : meme forme, materiau renomme
    z = IgzFile(model)
    _rename_strings(z, TEMPLATE_KEY, nm['key'])
    files[nm['model']] = z.to_bytes()
    return {'files': files, 'model': nm['model'], 'sky_name': nm['sky_name'], 'faces': faces,
            'analysis': analyse(sample), 'mode': mode, 'horizon': getattr(sample, 'horizon', None)}


def panorama_preview(image_bytes, mode='auto', rotation=0.0, w=1024, horizon=None, info=None):
    """Apercu equirectangulaire (PNG) du ciel tel qu'il sera projete (dessus de l'horizon en haut). info (dict) : recoit
    mode et horizon utilises."""
    img = load_image(image_bytes)
    mode = detect_mode(img) if mode == 'auto' else mode
    s = sampler(img, mode, rotation, horizon)
    if info is not None:
        info.update(mode=mode, horizon=getattr(s, 'horizon', None))
    h = w // 2
    lon = (np.arange(w) + 0.5) / w * 2 * math.pi - math.pi
    lat = math.pi / 2 - (np.arange(h) + 0.5) / h * math.pi
    LO, LA = np.meshgrid(lon, lat)
    d = np.stack([np.cos(LA) * np.cos(LO), np.cos(LA) * np.sin(LO), np.sin(LA)], -1).reshape(-1, 3)
    return _png(s(d).reshape(h, w, 3))


def files_of(model_lg, read):
    """Fichiers (type de manifeste, chemin) d'un ciel : modele, materiaux, textures (TDEP)."""
    from igz import IgzFile
    from model_build import tdep_entries
    out = [('sky_model', model_lg)]
    for _, dep in tdep_entries(IgzFile(read(model_lg))):
        if dep.startswith('materials:/'):
            mlg = 'materialinstances/' + dep.split(':/', 1)[1]
            out.append(('material_instances', mlg))
            for _, t in tdep_entries(IgzFile(read(mlg))):
                if t.startswith('textures:/'):
                    out.append(('texture', 'textures/' + t.split(':/', 1)[1]))
    return out
