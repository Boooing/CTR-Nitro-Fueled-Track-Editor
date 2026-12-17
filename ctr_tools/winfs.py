"""Windows : suppressions et renommages refuses un court instant (2026-12-17).

Un filtre de fichiers (antivirus, « Protection anti-menaces » de NordVPN...) peut faire echouer os.remove / os.replace avec
WinError 6 « Descripteur non valide » alors que le fichier est libre ; la meme operation reussit juste apres. Une
installation ou une correction s'arretait au milieu. Seule cette erreur-la est reessayee (jusqu'a ~3 s) : elle n'a pas
d'autre cause possible ici, les vrais refus (fichier ouvert, acces refuse) remontent tout de suite comme avant.
Charge par pak_tool, donc partout ; shutil.rmtree passe aussi par os.unlink."""
import functools
import os
import time

DELAYS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0)
INVALID_HANDLE = 6


def retrying(fn):
    @functools.wraps(fn)
    def call(*a, **k):
        for d in DELAYS:
            try:
                return fn(*a, **k)
            except OSError as e:
                if getattr(e, 'winerror', None) != INVALID_HANDLE:
                    raise
            time.sleep(d)
            if fn.__name__ in ('remove', 'unlink') and not k and len(a) == 1 and not os.path.lexists(a[0]):
                return None                          # supprime malgre l'erreur annoncee
        return fn(*a, **k)
    call.winfs = True
    return call


if os.name == 'nt' and not getattr(os.remove, 'winfs', False):
    for _n in ('remove', 'unlink', 'replace', 'rename', 'rmdir'):
        setattr(os, _n, retrying(getattr(os, _n)))
