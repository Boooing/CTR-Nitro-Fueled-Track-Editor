"""Passages secrets : objet qui se deplace le long d'une spline quand une arme le touche (bombe, missile...), puis
revient a sa place.

Mecanisme de Tiger Temple (T132_Tiger_Temple_Power_Up.igz), 4 entites copiees dans le _Design de la piste :
  * secret_passage_gate (CGameEntity) : modele T132_Tiger_Temple_SlideWall (collision = son propre .hkx de meme nom,
    type « havokrigidbody » du manifeste ; boite de 6 faces), CPowerUpImpactableComponentData (recoit COnPowerUpImpact),
    CStaticComponentData, zone de declenchement, CMovementControllerComponentData -> CSplineController (handle vers la
    spline, vitesse constante 8000 po/s) et le script gate_wall_open_behavior (parametres = handles : spline,
    declencheur reseau x4, zone de reapparition x2, + 2 sons par EXID) : impact -> disableCollision +
    playSplineForward2 (le mur part) ; minuterie -> playSplineBackward2 + enableCollision (il revient) ;
  * secret_passage_spline001 : 2 points relatifs a l'entite (Tiger Temple : 1154 po vers le bas) ;
  * secret_passage_networked_trigger (CEntity, CRaceNetworkedTriggerComponentData._listener -> le mur, POINTEUR :
    le copier copie aussi le mur) ;
  * ShortcutRespawn : bande dans le pied du mur (CRespawnTriggerComponentData, sans point : reapparition normale)
    pour le kart pris dans le mur qui revient.
Les handles nommes de la copie (espace « T132_Tiger_Temple_Power_Up ») sont refaits vers les copies (espace du _Design).

Deux sortes de passages (2026-11-28) :
  * 'wall' : le mur de pierre de Tiger Temple (modele et collision du jeu), taille au choix ;
  * 'object' : un objet du decor (modele importe ou de la bibliotheque) : le mur mobile prend SON modele
    (CGameEntityData._modelName) et sa pose ; sa collision mobile = <modele>.hkx fabrique a l'installation (gabarit
    SlideWall.hkx, maillage remplace par les triangles du modele : collision_hkx). L'objet du decor lui-meme est
    cache a l'installation (server) et sa collision fixe retiree (type de sol « aucun »).
Direction : vecteur de deplacement libre (repere de la piste, po), choisi dans l'editeur.
Sons : handles EXID vers les sons de la banque de Tiger Temple, absente des autres pistes (porte sans doute muette).
"""
import math
import struct

from igz import IgzFile

DONOR_PAK = 't132_tiger_temple.pak'
DONOR_FILE = 'maps/Octane/T132_Tiger_Temple/T132_Tiger_Temple_Power_Up.igz'
SRC_NS = 'T132_Tiger_Temple_Power_Up'
SRC = {'trigger': 'secret_passage_networked_trigger', 'gate': 'secret_passage_gate',
       'spline': 'secret_passage_spline001', 'respawn': 'ShortcutRespawn'}
PREFIX = 'EdSecret_'
# noms des copies : EdSecret_001_gate / _networked_trigger / _spline001 / _respawn (+ leurs composants)
SUFFIX = {'gate': '_gate', 'trigger': '_networked_trigger', 'spline': '_spline001', 'respawn': '_respawn'}
SCRIPT = 'vsc/octane/t132_tiger_temple/gate_wall_open_behavior.igz'
WALL_MODEL = 'models/Levels/Octane/T132_Tiger_Temple/T132_Tiger_Temple_SlideWall.igz'
WALL_NAME = 'Levels\\Octane\\T132_Tiger_Temple\\T132_Tiger_Temple_SlideWall'      # CGameEntityData._modelName
HKX_TEMPLATE = 'models/Levels/Octane/T132_Tiger_Temple/T132_Tiger_Temple_SlideWall.hkx'
SCRIPT_TDEP = ('gate_wall_open_behavior', 'vsc:/Octane/T132_Tiger_Temple/gate_wall_open_behavior.igz')
WALL = (941.4, 265.2, 802.9)           # taille du mur a l'echelle 1 (po) : largeur, epaisseur, hauteur (base a z = 0)
DEFAULT = {'width': 30.8, 'thick': 6.7, 'height': 30.2}   # m, mur de Tiger Temple
IN = 39.37
MARGIN = 40.0                           # po : deplacement par defaut = taille de l'objet dans ce sens + marge
SCALE_RANGE = (0.02, 50.0)
RESPAWN_AWAY = -100000.0                # po : bande de reapparition ecartee sous la carte (server.FAR_BELOW)
MAX_COLLISION_TRIS = 6000               # au-dela : boite de l'objet comme collision mobile


def donor(read):
    """IgzFile du _Power_Up de Tiger Temple. read(chemin logique, archive) -> octets."""
    return IgzFile(read(DONOR_FILE, DONOR_PAK))


def model_name(logical):
    """'models/Levels/X/Y.igz' -> 'Levels\\X\\Y' (CGameEntityData._modelName)."""
    rel = logical.replace('\\', '/').split('/', 1)[1]
    return rel.rsplit('.', 1)[0].replace('/', '\\')


def model_logical(name):
    """Inverse de model_name."""
    return 'models/' + name.replace('\\', '/') + '.igz'


def hkx_logical(model_lg):
    return model_lg[:-4] + '.hkx'


def model_tdep(model_lg):
    base = model_lg.rsplit('/', 1)[-1][:-4]
    rel = model_lg.split('/', 1)[1][:-4]
    return [(base, f'<build>models:/{rel}.hkx'), (base, f'<build>models:/{rel}.igz')]


def _rotz(v, a):
    c, s = math.cos(a), math.sin(a)
    return [v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]]


def euler_matrix(e):
    """Matrice (colonnes = axes locaux) de l'euler du jeu (x, y, z ; ordre ZYX comme l'editeur : R = Rz Ry Rx)."""
    cx, sx, cy, sy, cz, sz = math.cos(e[0]), math.sin(e[0]), math.cos(e[1]), math.sin(e[1]), math.cos(e[2]), math.sin(e[2])
    return [[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx]]


def _apply(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def _table(z, ent):
    data = z.deref(ent + 0x40)
    table = z.deref(data + 0x10) if data is not None else None
    out = []
    for _, v in (z.hash_items(table) if table is not None else []):
        if isinstance(v, dict) and '@ref' in v:
            o = int(v['@ref'], 16)
            out.append((z.objects.get(o), o))
    return out


def _comp(z, ent, typ):
    return next((o for t, o in _table(z, ent) if t == typ), None)


def _xf(z, ent):
    """(euler, echelle) de la transformation de l'entite."""
    tr = z.deref(ent + 0x30)
    if tr is None:
        return [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]
    s = z.f32(tr + 0x6C) or 1.0
    return list(struct.unpack_from('<3f', *z._loc(tr + 0x60))), [c * s for c in struct.unpack_from('<3f', *z._loc(tr + 0x70))]


def _set_xf(z, ent, pos, euler=None, scale=None):
    struct.pack_into('<3f', *z._loc(ent + 0x20), *[float(c) for c in pos])
    tr = z.deref(ent + 0x30)
    if tr is None:
        return
    if euler is not None:
        struct.pack_into('<3f', *z._loc(tr + 0x60), *[float(c) for c in euler])
    if scale is not None:
        s = z.f32(tr + 0x6C) or 1.0
        struct.pack_into('<3f', *z._loc(tr + 0x70), *[float(c) / s for c in scale])
    struct.pack_into('<I', *z._loc(tr + 0x7C), 1)          # _isDirty


def _spline_obj(z, ent):
    comp = _comp(z, ent, 'CSplineComponentData')
    return z.deref(comp + 0x10) if comp is not None else None


def _spline_points(z, spl):
    return z.object_list(z.deref(z.find_field(spl, '_data')[0]))


def _gate_model(z, gate):
    data = z.deref(gate + 0x40)
    off = z.find_field(data, '_modelName')[0]
    return z.string(z.u32(off)) if z.is_str(off) else None


def _set_gate_model(z, gate, name):
    data = z.deref(gate + 0x40)
    z.set_string_ref(z.find_field(data, '_modelName')[0], name)


def read_doors(z):
    """[{name, kind 'wall'|'object', model (chemin logique), pos, euler, scale, move (po, repere de la piste) ;
    mur : width, thick, height (m)}] des passages secrets de l'editeur du fichier."""
    roots = {n: o for n, o in z.root_objects() if n}
    out = []
    for n, ent in roots.items():
        if not (n.startswith(PREFIX) and n.endswith(SUFFIX['gate'])) or z.objects.get(ent) not in ('CGameEntity', 'CEntity'):
            continue
        base = n[:-len(SUFFIX['gate'])]
        euler, scale = _xf(z, ent)
        mname = _gate_model(z, ent) or WALL_NAME
        move = [0.0, 0.0, 0.0]
        sp = roots.get(base + SUFFIX['spline'])
        if sp is not None:
            spl = _spline_obj(z, sp)
            pts = _spline_points(z, spl) if spl is not None else []
            if len(pts) >= 2:
                a, b = (z.vec3(z.find_field(p, '_position')[0]) for p in (pts[0], pts[-1]))
                move = [round(b[k] - a[k], 2) for k in range(3)]
        d = {'name': base, 'kind': 'wall' if mname.lower() == WALL_NAME.lower() else 'object',
             'model': model_logical(mname), 'pos': [round(c, 2) for c in z.vec3(ent + 0x20)],
             'euler': [round(c, 6) for c in euler], 'scale': [round(c, 6) for c in scale], 'move': move}
        if d['kind'] == 'wall':
            d.update(width=round(WALL[0] * scale[0] / IN, 2), thick=round(WALL[1] * scale[1] / IN, 2),
                     height=round(WALL[2] * scale[2] / IN, 2), yaw=round(euler[2], 5))
        out.append(d)
    return sorted(out, key=lambda d: d['name'])


def _entities_of(z, base):
    roots = {n: o for n, o in z.root_objects() if n}
    return {k: roots.get(base + s) for k, s in SUFFIX.items()}


def _rename_roots(z, objs, old, new):
    """Racines `objs` nommees « old... » renommees « new... » (noms des composants copies : uniques par passage)."""
    from igz import fnv1a_lower
    entries = z._name_entries()
    roots = z.object_list(z.root_offset)
    changed = False
    for i, o in enumerate(roots):
        if o in objs and i < len(entries) and entries[i][0] and entries[i][0].startswith(old):
            nm = new + entries[i][0][len(old):]
            entries[i] = (nm, fnv1a_lower(nm))
            changed = True
    if changed:
        z._write_names(entries)


def _add_door(z, src, base, ns):
    """Copie les 4 entites du passage de Tiger Temple sous le nom `base` ; handles refaits vers l'espace ns."""
    sr = dict(src.root_objects())
    before = {o for _, o in z.root_objects()}
    # declencheur reseau (son _listener copie aussi le mur), puis spline et zone de reapparition
    z.import_entity(src, sr[SRC['trigger']], base, old_name='secret_passage')
    z.import_entity(src, sr[SRC['spline']], base, old_name='secret_passage')
    z.import_entity(src, sr[SRC['respawn']], base + SUFFIX['respawn'], old_name=SRC['respawn'])
    new = {o for _, o in z.root_objects()} - before
    _rename_roots(z, new, 'gate_wall_spline001', base + SUFFIX['spline'])
    ents = _entities_of(z, base)
    if any(v is None for v in ents.values()):
        raise ValueError(f'passage secret {base} : copie incomplete ({ents})')
    # handles nommes vers les entites de Tiger Temple -> copies de ce fichier
    target = {SRC['spline']: base + SUFFIX['spline'], SRC['trigger']: base + SUFFIX['trigger'],
              SRC['respawn']: base + SUFFIX['respawn'], SRC['gate']: base + SUFFIX['gate']}
    for k in ('gate', 'trigger', 'spline', 'respawn'):
        objs, mem = z.reachable(ents[k])
        spans = [(o, z.size_of(z.objects[o])) for o in objs] + [(m, max(int(s), 8)) for m, s in mem.items()]
        for a, size in spans:
            for p in z._marks_in('RHND', a, size):
                h = z.named_handle(z.u32(p))
                if h and h[1] == SRC_NS:
                    if h[0] not in target:
                        raise ValueError(f'handle inattendu dans la copie : {h}')
                    struct.pack_into('<Q', *z._loc(p), 0x80000000 | z.ext_index(target[h[0]], ns))
    return ents


def wall_spec(d):
    """Passage 'wall' de l'editeur (width / thick / height en m, yaw, move) -> pose, echelle et boite locale."""
    scale = [min(SCALE_RANGE[1], max(SCALE_RANGE[0], float(d.get(k) or DEFAULT[k]) * IN / w))
             for k, w in zip(('width', 'thick', 'height'), WALL)]
    euler = [0.0, 0.0, float(d.get('yaw') or 0.0)]
    return euler, scale, [[-WALL[0] / 2, -WALL[1] / 2, 0.0], [WALL[0] / 2, WALL[1] / 2, WALL[2]]]


def default_move(bbox, scale, euler, direction='down'):
    """Deplacement par defaut (po) : taille de l'objet dans ce sens + marge. direction : down / up / left / right /
    front / back (axes de l'objet tourne de son cap ; haut / bas = verticale de la piste)."""
    size = [abs((bbox[1][k] - bbox[0][k]) * scale[k]) for k in range(3)]
    if direction in ('down', 'up'):
        return [0.0, 0.0, (-1 if direction == 'down' else 1) * (size[2] + MARGIN)]
    axis = {'right': ([1, 0, 0], size[0]), 'left': ([-1, 0, 0], size[0]),
            'front': ([0, 1, 0], size[1]), 'back': ([0, -1, 0], size[1])}[direction]
    v = _rotz(axis[0], euler[2])
    return [c * (axis[1] + MARGIN) for c in v]


def _place(z, ents, d):
    """Place un passage : d = {pos, euler, scale, bbox [[min], [max]] (repere local du modele, po), move (po),
    model_name}. Zones (mur, reapparition) calees sur la boite de l'objet."""
    pos = [float(c) for c in d['pos']]
    euler = [float(c) for c in d['euler']]
    scale = [min(SCALE_RANGE[1], max(SCALE_RANGE[0], abs(float(c)))) for c in d['scale']]
    lo, hi = [[float(c) for c in v] for v in d['bbox']]
    move = [float(c) for c in d['move']]
    if math.hypot(*move) < 1.0:
        move = [0.0, 0.0, -((hi[2] - lo[2]) * scale[2] + MARGIN)]
    _set_xf(z, ents['gate'], pos, euler, scale)
    _set_gate_model(z, ents['gate'], d['model_name'])
    size = [(hi[k] - lo[k]) for k in range(3)]
    centre = [(hi[k] + lo[k]) / 2 for k in range(3)]
    # zone du mur (karts proches, masque Aku Aku) : boite de l'objet + 20 % (repere local, avant echelle)
    gb = _comp(z, ents['gate'], 'CTriggerVolumeBoxComponentData')
    if gb is not None:
        z.set_field(gb, '_offset', centre)
        z.set_field(gb, '_rotation', [0.0, 0.0, 0.0])
        z.set_field(gb, '_dimensions', [max(20.0, s * 1.2) for s in size])
    # declencheur reseau : sur l'objet (sa place n'a pas d'effet dans Tiger Temple : il est a 1 km)
    _set_xf(z, ents['trigger'], pos)
    # spline : depart = objet en place, arrivee = objet deplace (repere de la piste, entite sans rotation)
    _set_xf(z, ents['spline'], pos)
    spl = _spline_obj(z, ents['spline'])
    pts = _spline_points(z, spl)
    length = math.hypot(*move)
    struct.pack_into('<3f', *z._loc(z.find_field(pts[0], '_position')[0]), 0.0, 0.0, 0.0)
    struct.pack_into('<3f', *z._loc(z.find_field(pts[-1], '_position')[0]), *move)
    t = [c / length * 100.0 for c in move]                  # tangentes dans le sens du deplacement (ligne droite)
    for p in (pts[0], pts[-1]):
        for f in ('_tangentIn', '_tangentOut'):
            struct.pack_into('<3f', *z._loc(z.find_field(p, f)[0]), *t)
    z.set_field(spl, '_length', length)
    ev = z.deref(z.find_field(spl, '_events')[0])
    if ev is not None:
        z.set_field(ev, '_length', length)
    sb = _comp(z, ents['spline'], 'CTriggerVolumeBoxComponentData')
    if sb is not None:                              # zone de la spline (inutilisee par le script) : loin sous l'objet
        z.set_field(sb, '_offset', [0.0, 0.0, -abs(move[2]) - 2000.0])
        z.set_field(sb, '_rotation', [0.0, 0.0, 0.0])
        z.set_field(sb, '_dimensions', [50.0, 50.0, 50.0])
    # bande de reapparition (Tiger Temple : dans le pied du mur, pour le kart pris dessous quand il revient) : NEUTRALISEE
    # (2026-11-28) — sous un objet qu'on traverse (arche, porte de tunnel) elle ferait reapparaitre les karts ; l'entite
    # reste (le script l'active / la desactive par handle), minuscule et sous la carte
    _set_xf(z, ents['respawn'], [pos[0], pos[1], RESPAWN_AWAY], euler)
    rb = _comp(z, ents['respawn'], 'CTriggerVolumeBoxComponentData')
    if rb is not None:
        z.set_field(rb, '_offset', [0.0, 0.0, 0.0])
        z.set_field(rb, '_rotation', [0.0, 0.0, 0.0])
        z.set_field(rb, '_dimensions', [10.0, 10.0, 10.0])


def write_doors(data, doors, ns, src):
    """Passages secrets de l'editeur du fichier (_Design) remplaces par `doors` = [{name (absent : nouveau), deleted,
    pos, euler, scale, bbox, move, model (chemin logique du modele)}] (voir wall_spec pour le mur). ns = espace de noms
    du fichier ; src = donor(...) ou None (pas d'ajout). -> (octets, rapport, {nom donne: index dans doors})."""
    from decor import DecorFile
    df = DecorFile(data)
    z = df.igz
    used = {d['name'] for d in read_doors(z)}
    added = moved = removed = 0
    names = {}
    tdep = []
    for i, d in enumerate(doors):
        base = d.get('name')
        if base and base in used:
            ents = _entities_of(z, base)
            if d.get('deleted'):
                df._refresh()
                df.delete_many([o for o in ents.values() if o is not None])
                used.discard(base)
                removed += 1
                continue
            moved += 1
        else:
            if d.get('deleted'):
                continue
            if src is None:
                raise ValueError('passage secret : fichier modele de Tiger Temple manquant')
            k = 1
            while f'{PREFIX}{k:03d}' in used:
                k += 1
            base = f'{PREFIX}{k:03d}'
            used.add(base)
            ents = _add_door(z, src, base, ns)
            df._refresh()
            added += 1
        names[base] = i
        _place(z, ents, {**d, 'model_name': model_name(d['model'])})
        tdep += model_tdep(d['model'])
    if names:
        z.add_tdep([SCRIPT_TDEP] + tdep)
    rep = f'passages secrets : {added} ajouté(s), {moved} placé(s)' + (f', {removed} supprimé(s)' if removed else '')
    return z.to_bytes(), rep, names


def has_doors(data):
    z = IgzFile(data)
    return any(n and n.startswith(PREFIX) for n, _ in z.root_objects())


def collision_hkx(template, positions, indices, scale_in=1.0 / IN):
    """Collision mobile d'un modele : le .hkx du mur de Tiger Temple (hknpCompressedMeshShape) dont le maillage est
    remplace par les triangles du modele (repere local, po -> m). Trop de triangles : boite du modele."""
    from cms_codec import Mesh, Prim, encode_mesh, write_mesh
    from havok import Packfile
    from havok_writer import PackfileWriter
    import numpy as np
    pf = Packfile(template)
    shape = next(o for o, c in pf.objects.items() if c == 'hknpCompressedMeshShape')
    P = np.asarray(positions, np.float64).reshape(-1, 3) * scale_in
    T = np.asarray(indices, np.int64).reshape(-1, 3)
    if len(T):
        a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        T = T[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-8]          # triangles plats retires
    if not len(T) or len(T) > MAX_COLLISION_TRIS:
        lo, hi = P.min(0), P.max(0)
        q = lambda x, y, zz: (lo[0] if x else hi[0], lo[1] if y else hi[1], lo[2] if zz else hi[2])
        faces = [[q(1, 1, 1), q(0, 1, 1), q(0, 0, 1), q(1, 0, 1)], [q(1, 1, 0), q(1, 0, 0), q(0, 0, 0), q(0, 1, 0)],
                 [q(1, 1, 1), q(1, 0, 1), q(1, 0, 0), q(1, 1, 0)], [q(0, 1, 1), q(0, 1, 0), q(0, 0, 0), q(0, 0, 1)],
                 [q(1, 1, 1), q(1, 1, 0), q(0, 1, 0), q(0, 1, 1)], [q(1, 0, 1), q(0, 0, 1), q(0, 0, 0), q(1, 0, 0)]]
        prims = [Prim([tuple(map(float, v)) for v in f], 0) for f in faces]
    else:
        prims = [Prim([tuple(map(float, P[i])) for i in t], 0) for t in T]
    mesh = Mesh(radius=0.01)
    mesh.prims = prims
    w = PackfileWriter(template)
    write_mesh(w, shape, encode_mesh(mesh))
    return w.to_bytes()


def install_rows(model_lg):
    """Entrees du manifeste du mur mobile d'un modele : modele + sa collision mobile."""
    return [('model', model_lg.lower()), ('havokrigidbody', hkx_logical(model_lg).lower())]


BANK = 'lvl_t132_tiger_temple_bank'


def bank_rows(tiger_pkg):
    """Lignes du manifeste de Tiger Temple pour sa banque de sons (sound_bank + ses sound_sample, ~2,4 Mo)."""
    import pkg_manifest
    return [(t, lg) for t, lg in pkg_manifest.entries(tiger_pkg) if BANK in lg.lower() and t in ('sound_bank', 'sound_sample')]


def neutralize_respawns(data):
    """Bandes de reapparition des passages (« EdSecret_NNN_respawn ») minuscules et sous la carte ; octets inchanges
    s'il n'y a rien a faire."""
    z = IgzFile(data)
    changed = False
    for n, ent in z.root_objects():
        if not (n and n.startswith(PREFIX) and n.endswith(SUFFIX['respawn'])) or z.objects.get(ent) not in ('CGameEntity', 'CEntity'):
            continue
        rb = _comp(z, ent, 'CTriggerVolumeBoxComponentData')
        p = z.vec3(ent + 0x20)
        dims = z.vec3(z.find_field(rb, '_dimensions')[0]) if rb is not None else [10.0] * 3
        if p[2] > RESPAWN_AWAY / 2 or max(dims) > 10.5:
            struct.pack_into('<3f', *z._loc(ent + 0x20), p[0], p[1], RESPAWN_AWAY)
            if rb is not None:
                z.set_field(rb, '_dimensions', [10.0, 10.0, 10.0])
            changed = True
    return z.to_bytes() if changed else data
