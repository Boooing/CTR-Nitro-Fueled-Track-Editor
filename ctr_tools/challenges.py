"""Defis d'une piste (2026-12-17) : lettres C, T, R du Defi CTR et anneaux du Ring Rally.

  * <Piste>_Race_Token.igz : 3 entites, une par lettre (donnees propres a chacune, reconnue a son modele
    « item_Letter_C / R / T ») ; echelle 4, elles tournent toutes seules ; ~92 po au-dessus du sol.
  * <Piste>_ModeRRace.igz : 26 a 70 anneaux (echelle 2) qui partagent une seule fiche « ChallengeRing_entityData_gen » ;
    centre a ~127 po du sol, axe de l'anneau = son cap. La fiche porte 8 paliers (_ringSteps) : l'anneau retrecit quand
    on les enchaine (rayon 600 -> 125 po) et le temps ajoute baisse (1,5 s -> 0,65 s), partout les memes dans le jeu.
    Temps propre a un anneau = copie de la fiche, paliers multiplies par temps / 1,5.
Les deux fichiers sont toujours refaits depuis l'original : aucune accumulation."""
import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_gen  # noqa: E402
from decor import DecorFile, ENTITY_TYPES  # noqa: E402
from powerup import TILT_FLAGS, _set_tilt, chain_paths  # noqa: E402

LETTERS = ('ctr_c', 'ctr_t', 'ctr_r')
RING = 'ring'
KINDS = LETTERS + (RING,)
LIFT = {'ring': 127.0, 'ctr_c': 92.0, 'ctr_t': 92.0, 'ctr_r': 92.0}
RING_TIME = 1.5                       # temps ajoute par le premier palier (le plus grand anneau), toutes les pistes
TIME_MAX = 60.0
MAX_RINGS = 150                       # Electron Avenue, le plus fourni : 70
RING_PREFIX = 'ChallengeRing_Ed'
STEEP = math.radians(8.0)             # pente a partir de laquelle un anneau penche (en dessous, le jeu les laisse droits)
IN = 39.37


def token_file(track):
    return f'maps/Octane/{track}/{track}_Race_Token.igz'


def ring_file(track):
    return f'maps/Octane/{track}/{track}_ModeRRace.igz'


def files(track):
    return token_file(track), ring_file(track)


def clean_time(v):
    """Temps ajoute par un anneau (s), au centieme ; valeur absente ou illisible : celle du jeu."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return RING_TIME
    return round(max(0.0, min(TIME_MAX, v)), 2) if math.isfinite(v) else RING_TIME


def _entities(df):
    return [o for o in sorted(df.roots) if df.igz.objects.get(o) in ENTITY_TYPES]


def _euler(z, ent):
    tr = z.deref(ent + 0x30)
    return list(struct.unpack_from('<3f', *z._loc(tr + 0x60))) if tr is not None else [0.0, 0.0, 0.0]


def _letter(z, ent):
    data = z.deref(ent + 0x40)
    m = re.search(r'letter_([crt])$', str(z.dump_object(data).get('_modelName') or ''), re.I) if data is not None else None
    return 'ctr_' + m.group(1).lower() if m else None


def _steps(z, data):
    """Paliers (CModeRRingData) d'une fiche d'anneau, dans l'ordre (le plus grand anneau d'abord)."""
    st = [o for o in z.reachable(data)[0] if z.objects.get(o) == 'CModeRRingData']
    return sorted(st, key=lambda o: -z.dump_object(o)['_radius'])


def read_letters(data):
    df = DecorFile(data)
    z, out = df.igz, {}
    for o in _entities(df):
        k = _letter(z, o)
        if k and k not in out:
            out[k] = {'kind': k, 'name': df.names.get(o), 'pos': list(z.vec3(o + 0x20))}
    return [out[k] for k in LETTERS if k in out]


def read_rings(data):
    df = DecorFile(data)
    z, times, out = df.igz, {}, []
    for o in _entities(df):
        d = z.deref(o + 0x40)
        if d not in times:
            st = _steps(z, d) if d is not None else []
            times[d] = clean_time(z.dump_object(st[0])['_addedTime']) if st else None
        if times[d] is None:                          # pas un anneau
            continue
        e = _euler(z, o)
        out.append({'kind': RING, 'name': df.names.get(o), 'pos': list(z.vec3(o + 0x20)),
                    'yaw': e[2], 'tilt': [e[0], e[1]], 'time': times[d]})
    return out


def write_letters(original, want):
    """Lettres voulues (au plus une de chaque ; une lettre absente est retiree du fichier). -> (IgzFile, rapport)"""
    df = DecorFile(original)
    z = df.igz
    target = {}
    for w in want:
        if w['kind'] in LETTERS:
            target.setdefault(w['kind'], w)
    drop, done = [], set()
    for o in _entities(df):
        k = _letter(z, o)
        if not k:
            continue
        if k not in target or k in done:
            drop.append(o)
            continue
        done.add(k)
        pos = [float(v) for v in target[k]['pos']]
        if any(abs(a - b) > 0.01 for a, b in zip(pos, z.vec3(o + 0x20))):
            # deplacee : droite (une lettre d'origine penchee l'etait pour la pente de son ancien endroit)
            _set_tilt(df, o, pos, [0.0, 0.0, _euler(z, o)[2]], z.u32(o + 0x38) & ~TILT_FLAGS)
    df.delete_many(drop)
    return z, 'lettres ' + (' '.join(k[-1].upper() for k in LETTERS if k in done) or 'retirées')


def _clone_data(df, data, time):
    """Copie de la fiche des anneaux avec un autre temps (tous les paliers dans la meme proportion)."""
    z = df.igz
    names = dict(df.names)
    names[data] = 'ChallengeRing'                     # prefixe commun : toutes les parties renommees avec la fiche
    new_name = f'ChallengeRing_t{round(time * 100):04d}'
    owned = z.reachable(data)
    script = next(z.deref(o + 0x10) for o in owned[0] if z.objects.get(o) == 'CVscComponentData')     # ses parametres
    new, pairs = z.clone_owned(data, new_name, owned, names, last_mem=script)
    z.add_roots([(o, n + '_entityData_gen' if o == new else n) for o, n in pairs])
    df._refresh()
    for s in _steps(z, new):
        z.set_field(s, '_addedTime', float(z.dump_object(s)['_addedTime']) * time / RING_TIME)
    return new


def write_rings(original, want):
    """Anneaux voulus [{pos, yaw, tilt, time, name?}]. -> (IgzFile, rapport)"""
    df = DecorFile(original)
    z = df.igz
    ents = _entities(df)
    if not ents:
        raise ValueError('aucun anneau modèle dans le fichier d\'origine')
    want = [w for w in want if w['kind'] == RING][:MAX_RINGS]
    by_name = {df.names.get(o): o for o in ents}
    use, taken = [None] * len(want), set()
    for i, w in enumerate(want):                      # anneaux d'origine gardes par leur nom
        o = by_name.get(w.get('name'))
        if o is not None and o not in taken:
            use[i] = o
            taken.add(o)
    free = [o for o in ents if o not in taken]
    for i in range(len(want)):                        # puis anneaux d'origine libres, deplaces
        if use[i] is None and free:
            use[i] = free.pop(0)
    miss = [i for i in range(len(want)) if use[i] is None]
    if miss:                                          # puis copies
        # modele : l'anneau qui possede le moins de choses a lui (3 anneaux de Crash Cove ont une attache en plus ou moins)
        new = df.duplicate_many([(ents[-1], f'{RING_PREFIX}{k:03d}', want[i]['pos'], None, None) for k, i in enumerate(miss, 1)])
        for i, o in zip(miss, new):
            use[i] = o
    data = z.deref(ents[0] + 0x40)
    flags = z.u32(ents[-1] + 0x38) & ~TILT_FLAGS | 1  # bit 0 : visible des le depart (la plupart des anneaux du jeu)
    datas = {RING_TIME: data}
    for w, o in zip(want, use):
        t = clean_time(w.get('time'))
        if t not in datas:
            datas[t] = _clone_data(df, data, t)
        pos = [float(v) for v in w['pos']]
        tilt = [float(v) for v in (w.get('tilt') or [0.0, 0.0])]
        euler = [tilt[0], tilt[1], float(w.get('yaw') or 0.0)]
        same = all(abs(a - b) < 0.01 for a, b in zip(pos, z.vec3(o + 0x20))) \
            and all(abs(a - b) < 1e-4 for a, b in zip(euler, _euler(z, o)))
        if not same or o not in ents:
            _set_tilt(df, o, pos, euler, flags)
        if datas[t] != z.deref(o + 0x40):
            z.set_ptr(o + 0x40, datas[t])
    df.delete_many(free)
    own = sum(clean_time(w.get('time')) != RING_TIME for w in want)
    return z, f'{len(want)} anneau(x)' + (f' dont {own} avec un temps modifié' if own else '')


def default_rings(path):
    """Nombre d'anneaux d'apres la longueur du tour : un pour ~80 m (Crash Cove : 30 pour 2,4 km), de 15 a 70."""
    n = sum(math.dist(a[:2], b[:2]) for a, b in zip(path, path[1:])) / IN / 80
    return max(15, min(70, round(n)))


def auto_place(ground, paths, rings=30, group=3, gap=20 * IN, skip=0.06, time=RING_TIME, letters=True, with_rings=True):
    """Lettres et anneaux le long du trace (splines de position dans l'ordre de course). Anneaux : petites series
    (`group`, `gap` entre deux) regulierement reparties, en travers de la route, decalees a gauche puis a droite d'une
    serie a l'autre. Lettres : au quart, a la moitie et aux trois quarts du tour, entre deux series. -> (liste, rapport)"""
    pts = ai_gen.catmull_rom(chain_paths(paths), 100.0)
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a[:2], b[:2]))
    total = cum[-1]
    if total < 1000:
        raise ValueError('parcours trop court')

    def frame(d):
        d = max(0.0, min(total - 1.0, d))
        i = max(1, next((k for k, c in enumerate(cum) if c >= d), len(cum) - 1))
        f = (d - cum[i - 1]) / max(1e-6, cum[i] - cum[i - 1])
        a, b = pts[i - 1], pts[i]
        p = [a[k] + (b[k] - a[k]) * f for k in range(3)]
        j, l = max(0, i - 3), min(len(pts) - 1, i + 2)
        return p, math.atan2(pts[l][1] - pts[j][1], pts[l][0] - pts[j][0])

    def road(d):
        """(point au sol, cap, largeurs gauche / droite) ou None (saut, vide)."""
        p, yaw = frame(d)
        top = ground.top(p[0], p[1], p[2])
        if top is None or p[2] - top > 400:
            return None
        here = ground.at(p[0], p[1], top)
        surf = {here[1]} if here else set()
        side = (-math.sin(yaw), math.cos(yaw))
        return [p[0], p[1], top], yaw, side, ai_gen.road_width(ground, p, side, top, surf), \
            ai_gen.road_width(ground, p, (-side[0], -side[1]), top, surf)

    def place(kind, d, lateral, more=None):
        """lateral : -1 (bord droit) a 1 (bord gauche), au plus 60 % de la demi-route."""
        r = road(d)
        if r is None:
            return None
        p, yaw, side, left, right = r
        off = lateral * 0.6 * (left if lateral > 0 else right)
        x, y = p[0] + side[0] * off, p[1] + side[1] * off
        z = ground.top(x, y, p[2])
        if z is None or abs(z - p[2]) > 200:
            x, y, z = p
        it = {'kind': kind, 'pos': [round(x, 1), round(y, 1), round(z + LIFT[kind], 1)], **(more or {})}
        if kind == RING:
            a, b = road(d - 150), road(d + 150)
            slope = math.atan2(b[0][2] - a[0][2], math.dist(a[0][:2], b[0][:2])) if a and b else 0.0
            it.update(yaw=round(yaw, 4), tilt=[0.0, round(-slope, 4) if STEEP < abs(slope) < math.radians(35) else 0.0])
        return it

    out, lost = [], 0
    usable = total * (1.0 - skip)
    runs = []
    if with_rings and rings > 0:
        rings = max(1, min(MAX_RINGS, int(rings)))
        group = max(1, min(10, int(group)))
        n = math.ceil(rings / group)
        step = usable / n
        gap = min(float(gap), step / group)           # parcours court : series resserrees, jamais l'une sur l'autre
        left = rings
        for k in range(n):
            c = total * skip + (k + 0.5) * step
            m = min(group, left)
            left -= m
            runs.append(c)
            lat = (0.0, 0.45, 0.0, -0.45)[k % 4]
            for j in range(m):
                it = place(RING, c + (j - (m - 1) / 2) * gap, lat, {'time': clean_time(time)})
                if it:
                    out.append(it)
                else:
                    lost += 1
    n_rings = len(out)
    if letters:
        for k, (kind, f) in enumerate(zip(LETTERS, (0.25, 0.5, 0.75))):
            d = total * f
            near = sorted(runs, key=lambda c: abs(c - d))[:2]
            if len(near) == 2:                        # entre deux series d'anneaux
                d = sum(near) / 2
            # saut ou vide a cet endroit : essaye un peu avant, un peu apres
            it = next((i for s in range(0, 41) for i in [place(kind, d + (s // 2 + s % 2) * (-1) ** s * 300, (0.8, -0.8, 0.8)[k])] if i), None)
            if it:
                out.append(it)
            else:
                lost += 1
    rep = ', '.join(x for x in (f'{n_rings} anneau(x)' if with_rings else '',
                                f'{len(out) - n_rings} lettre(s)' if letters else '') if x)
    return out, rep + (f' ({lost} emplacement(s) au-dessus du vide ignoré(s))' if lost else '')
