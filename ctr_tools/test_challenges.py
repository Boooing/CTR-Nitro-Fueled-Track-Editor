"""Lettres CTR et anneaux : relecture, temps par anneau, ajout / suppression, aucune accumulation.
python test_challenges.py <dossier archives>"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import challenges as C, pak_tool
from igz import IgzFile
A = sys.argv[1] if len(sys.argv) > 1 else r'D:\ctr_essai\CUSA13795-1.21\archives'
near = lambda a, b, e=0.02: all(abs(x - y) <= e for x, y in zip(a, b))
n = 0
for f in sorted(os.listdir(A)):
    if not re.match(r't[129]\d\d_[a-z_]+\.pak$', f) or 'flyby' in f: continue
    arc = pak_tool.IgaArchive(os.path.join(A, f))
    t = next((e.logical_name.split('/')[2] for e in arc.entries if re.match(r'maps/octane/t\d', e.logical_name, re.I)), None); arc.f.close()
    try:
        tok = pak_tool.read_latest(A, C.token_file(t), f)[0]; rg = pak_tool.read_latest(A, C.ring_file(t), f)[0]
    except KeyError: print('-', t); continue
    L, R = C.read_letters(tok), C.read_rings(rg)
    assert [l['kind'] for l in L] == list(C.LETTERS) and len(R) >= 26 and all(r['time'] == 1.5 for r in R), t
    def rt(w, orig, want, read):
        z, _ = w(orig, want); z.compact(aggressive=True); b = z.to_bytes(); return read(b), b
    # sans changement : memes objets
    r, b = rt(C.write_rings, rg, R, C.read_rings); assert r == R, t
    assert len(b) <= len(rg) + 64, (t, len(b), len(rg))
    # ajout (80), temps differents, suppression
    want = [dict(R[i % len(R)], name=R[i]['name'] if i < len(R) else None, pos=[i * 100., 5., 127.], yaw=i / 50, tilt=[0., .1], time=[1.5, 3, 0.25, 10][i % 4]) for i in range(80)]
    r, b2 = rt(C.write_rings, rg, want, C.read_rings); assert len(r) == 80
    r.sort(key=lambda x: x['pos'][0])
    for a, w in zip(r, want): assert near(a['pos'], w['pos']) and abs(a['yaw'] - w['yaw']) < 1e-4 and near(a['tilt'], w['tilt']) and a['time'] == w['time'], (t, a, w)
    z = IgzFile(b2); ds = {z.deref(o + 0x40) for o, k in z.objects.items() if k == 'CGameEntity'}; assert len(ds) == 4
    for d in ds:
        st = C._steps(z, d); v = [round(z.dump_object(s)['_addedTime'], 3) for s in st]; assert len(st) == 8 and abs(v[-1] / v[0] - 0.65 / 1.5) < 0.01, v
    nm = [x for x, _ in z.root_objects()]; assert len(nm) == len(set(nm)), [x for x in nm if nm.count(x) > 1][:4]
    r, b3 = rt(C.write_rings, rg, want[:2], C.read_rings); assert len(r) == 2 and len(b3) < len(rg)
    r, _ = rt(C.write_rings, rg, [], C.read_rings); assert r == []
    # lettres : R retiree, C deplacee
    r, b4 = rt(C.write_letters, tok, [dict(L[0], pos=[1., 2., 3.]), L[1], dict(L[1], pos=[9., 9., 9.])], C.read_letters)
    assert [x['kind'] for x in r] == ['ctr_c', 'ctr_t'] and near(r[0]['pos'], [1, 2, 3]) and near(r[1]['pos'], L[1]['pos']), (t, r)
    r, _ = rt(C.write_letters, tok, [], C.read_letters); assert r == []
    n += 1
print('ok', n, 'pistes')
