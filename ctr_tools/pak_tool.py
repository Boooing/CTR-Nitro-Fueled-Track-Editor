"""Crash Team Racing Nitro-Fueled - outil d'archives .pak (Alchemy IGA v13).

Usage :
    python pak_tool.py info    <archive.pak>
    python pak_tool.py list    <archive.pak> [filtre]
    python pak_tool.py extract <archive.pak> <dossier_sortie> [filtre]
    python pak_tool.py replace <archive.pak> <sortie.pak> <nom/logique.igz>=<fichier> [...]
    python pak_tool.py install   <archive.pak> <nom/logique.igz>=<fichier> [...]   (en place, reversible)
    python pak_tool.py uninstall <archive.pak>                                     (restaure l'original exact)

Format (deduit de t111_crash_cove.pak) :
    0x00  'IGA\\x1A', version (13)
    0x08  taille de la TOC, nombre de fichiers, taille de secteur (0x800)
    0x14  diviseur / slop de recherche par hash
    0x1C  nombre de blocs large (u32) / medium (u16) / small (u8)
    0x28  offset (u64) et taille (u32) de la table des noms, flags
    0x38  hashes des noms (u32, tries), puis une entree de 16 octets par fichier :
          offset u40 | ordinal u24 | taille decompressee u32 | type << 28 | index de bloc
    puis les tables de blocs large / medium / small.

Les fichiers sont decoupes en blocs de 0x8000 octets. Chaque fichier occupe nb_blocs + 1 entrees
dans une table de blocs (la derniere marque la fin) : bit haut = bloc compresse,
bits restants = offset en secteurs depuis le debut du fichier. La table small (u8) sert quand le
fichier tient en 0x7F secteurs, sinon la medium (u16), sinon la large (u32).
Type 2 = LZMA (u32 taille compressee, 5 octets de proprietes, flux brut), type 0xF = non compresse.
"""
import fnmatch
import json
import lzma
import os
import re
import shutil
import struct
import threading
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winfs  # noqa: E402,F401  (suppressions / renommages reessayes sous Windows)
from dataclasses import dataclass

BLOCK_SIZE = 0x8000
TYPE_LZMA = 2
TYPE_NONE = 0xF


@dataclass
class Entry:
    index: int
    name: str
    logical_name: str
    offset: int
    ordinal: int
    size: int
    ctype: int
    block_index: int
    name_hash: int


def open_shared(path):
    """Ouvre un fichier en lecture sans empecher qu'on le remplace (2026-12-07). Sous Windows, open() refuse aux autres
    le droit de supprimer / renommer : une archive gardee ouverte par le cache (ici ou dans un autre editeur ouvert en
    meme temps) faisait echouer l'ecriture de update3.pak (« Acces refuse », creation d'une map). Avec FILE_SHARE_DELETE,
    le remplacement passe ; ce lecteur garde l'ancienne version et le cache rouvre (taille / date changees)."""
    if os.name != 'nt':
        return open(path, 'rb')
    import ctypes
    import msvcrt
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE)
    h = k32.CreateFileW(os.fspath(path), 0x80000000, 0x1 | 0x2 | 0x4, None, 3, 0x80, None)   # lecture, partage total
    if h in (None, wintypes.HANDLE(-1).value):
        err = ctypes.get_last_error()
        raise OSError(0, ctypes.FormatError(err).strip(), os.fspath(path), err)
    try:
        return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), 'rb')
    except Exception:
        k32.CloseHandle(h)
        raise


def replace_file(src, dst):
    """os.replace, qui marche aussi quand dst est garde ouvert par un lecteur (open_shared, autre editeur) : sous Windows
    10+, renommage « POSIX » (SetFileInformationByHandle, FileRenameInfoEx) ; les lecteurs gardent l'ancienne version."""
    try:
        os.replace(src, dst)
        return
    except PermissionError:
        if os.name != 'nt':
            raise
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE)
    k32.SetFileInformationByHandle.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    h = k32.CreateFileW(os.path.abspath(src), 0x00010000, 0x1 | 0x2 | 0x4, None, 3, 0x80, None)    # DELETE, partage total
    if h in (None, wintypes.HANDLE(-1).value):
        raise PermissionError(13, 'Accès refusé', dst)
    try:
        name = os.path.abspath(dst)
        size = 20 + 2 * len(name) + 2              # Flags(4) + pad(4) + RootDirectory(8) + FileNameLength(4) + FileName
        buf = ctypes.create_string_buffer(size)
        ctypes.memmove(ctypes.addressof(buf), (0x1 | 0x2).to_bytes(4, 'little'), 4)   # REPLACE_IF_EXISTS | POSIX_SEMANTICS
        ctypes.memmove(ctypes.addressof(buf) + 16, (2 * len(name)).to_bytes(4, 'little'), 4)
        ctypes.memmove(ctypes.addressof(buf) + 20, name.encode('utf-16-le'), 2 * len(name))
        if not k32.SetFileInformationByHandle(h, 22, buf, size):                  # 22 = FileRenameInfoEx
            raise PermissionError(13, 'Accès refusé', dst)
    finally:
        k32.CloseHandle(h)


class IgaArchive:
    def __init__(self, path, fileobj=None):
        self.path = path
        self.f = fileobj or open_shared(path)
        hdr = self.f.read(0x38)
        (magic, self.version, toc_size, n, self.sector, self.hash_div, self.hash_slop,
         nl, nm, ns, name_off, name_size, self.flags) = struct.unpack('<4sIIIIIIIIIQII', hdr)
        if magic != b'IGA\x1a':
            raise ValueError(f'{path}: pas une archive IGA')
        if self.version != 13:
            print(f'attention : version IGA {self.version} non testee', file=sys.stderr)
        self.f.seek(0)
        toc = self.f.read(0x38 + toc_size)
        hashes = struct.unpack_from(f'<{n}I', toc, 0x38)
        eo = 0x38 + n * 4
        bo = eo + n * 16
        self.large = struct.unpack_from(f'<{nl}I', toc, bo)
        bo += nl * 4
        self.medium = struct.unpack_from(f'<{nm}H', toc, bo)
        bo += nm * 2
        self.small = toc[bo:bo + ns]

        self.f.seek(name_off)
        names = self.f.read(name_size)
        name_offs = struct.unpack_from(f'<{n}I', names, 0)

        def cstr(o):
            return names[o:names.index(b'\0', o)].decode('utf-8', 'replace')

        self.entries = []
        for i in range(n):
            a, b, size, blk = struct.unpack_from('<IIII', toc, eo + i * 16)
            full = cstr(name_offs[i])
            logical = cstr(name_offs[i] + len(full.encode()) + 1)
            self.entries.append(Entry(i, full, logical or full, a | ((b & 0xff) << 32), b >> 8,
                                      size, blk >> 28, blk & 0x0fffffff, hashes[i]))

    def block_table(self, e):
        """Return (entries, mask, compressed_flag) for the table this file uses."""
        sectors = (e.size + self.sector - 1) // self.sector
        if sectors <= 0x7f:
            return self.small, 0x7f, 0x80
        if sectors <= 0x7fff:
            return self.medium, 0x7fff, 0x8000
        return self.large, 0x7fffffff, 0x80000000

    def read(self, e):
        if e.ctype == TYPE_NONE:
            self.f.seek(e.offset)
            return self.f.read(e.size)
        if e.ctype != TYPE_LZMA:
            raise NotImplementedError(f'{e.logical_name}: compression de type {e.ctype} inconnue')
        table, mask, cflag = self.block_table(e)
        nblocks = (e.size + BLOCK_SIZE - 1) // BLOCK_SIZE
        out = bytearray()
        for k in range(nblocks):
            ent = table[e.block_index + k]
            nxt = table[e.block_index + k + 1] & mask
            start = e.offset + (ent & mask) * self.sector
            want = min(BLOCK_SIZE, e.size - k * BLOCK_SIZE)
            self.f.seek(start)
            if ent & cflag:
                raw = self.f.read((nxt - (ent & mask)) * self.sector)
                csize = struct.unpack_from('<I', raw)[0]
                flt = lzma._decode_filter_properties(lzma.FILTER_LZMA1, raw[4:9])
                dec = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[flt])
                blk = dec.decompress(raw[9:9 + csize], max_length=want)
            else:
                blk = self.f.read(want)
            if len(blk) != want:
                raise IOError(f'{e.logical_name}: bloc {k} = {len(blk)} octets, attendu {want}')
            out += blk
        return bytes(out)


def replace_files(src, dst, replacements):
    """Copie src vers dst en remplacant des fichiers.

    replacements : {nom logique: octets}. Chaque nouveau fichier est ajoute en fin d'archive, non compresse
    (type 0xF, comme les fichiers deja stockes ainsi), aligne sur un secteur ; son entree de TOC est
    reecrite (offset, taille, bloc). Les hashes, l'ordre et la table des noms ne changent pas.
    """
    shutil.copyfile(real(src), dst)
    _append_replace(dst, replacements)


def _append_replace(path, replacements):
    """Ajoute les fichiers en fin d'archive et reecrit leurs entrees. Retourne {index: entree d'origine}."""
    path = real(path)
    invalidate_cache(path)
    arc = IgaArchive(path)
    by_name = {e.logical_name.lower(): e for e in arc.entries}
    n, sector = len(arc.entries), arc.sector
    arc.f.close()
    originals = {}
    with open(path, 'r+b') as f:
        for name, data in replacements.items():
            e = by_name.get(name.lower())
            if e is None:
                raise KeyError(f'{name} absent de {path}')
            toc = 0x38 + n * 4 + e.index * 16
            f.seek(toc)
            originals[e.index] = f.read(16)
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            pos += -pos % sector
            f.write(b'\0' * (pos - f.tell()))
            f.write(data)
            f.write(b'\0' * (-f.tell() % sector))
            if pos >> 40:
                raise ValueError('archive trop grande')
            entry = struct.pack('<IIII', pos & 0xFFFFFFFF, ((pos >> 32) & 0xFF) | (e.ordinal << 8),
                                len(data), (TYPE_NONE << 28) | 0x0FFFFFFF)
            f.seek(toc)
            f.write(entry)
    return originals


UPDATE_ARCHIVES = ('update2.pak', 'update.pak')   # versions les plus recentes en premier
LAYER_ARCHIVE = 'update3.pak'                     # fichiers ajoutes et menu installes par l'editeur (custom_category)

# --- jeu en deux dossiers, comme shadPS4 le lit (2026-11-12) : <ID> (jeu de base) + <ID>-UPDATE ou <ID>-patch (mise a
# jour). Pour chaque fichier, shadPS4 prend celui de la mise a jour s'il existe, sinon celui du jeu de base (verifie :
# lance sur le dossier de base, il annonce la version 01.21 de la mise a jour). Ici update.pak, update2.pak, chunks.igx,
# des fantomes... sont dans la mise a jour : les modifier dans le dossier de base ne servirait a rien. L'editeur garde
# des chemins « logiques » (dossier du jeu de base) ; toute operation sur le disque passe par real(). Les fichiers
# nouveaux (pistes creees, update3) vont dans le dossier de base, ou shadPS4 les trouve aussi.
UPDATE_SUFFIXES = ('-UPDATE', '-patch')           # ordre de shadPS4
_overlay = None                                   # (racine du jeu de base, racine de la mise a jour) ou None


def detect_layout(archives):
    """Dossier « archives » choisi -> (archives du jeu de base, racine de la mise a jour ou None). Le dossier choisi
    peut etre celui du jeu de base, celui de la mise a jour (<ID>-patch\\archives) ou un jeu deja complet (un seul
    dossier, mise a jour appliquee) : dans ce dernier cas, aucun dossier voisin <ID>-UPDATE / <ID>-patch."""
    a = os.path.normpath(archives)
    root = os.path.dirname(a)
    name = os.path.basename(root)
    for suf in UPDATE_SUFFIXES:                   # dossier de la mise a jour choisi : jeu de base a cote
        if name.lower().endswith(suf.lower()) and len(name) > len(suf):
            base = os.path.join(os.path.dirname(root), name[:-len(suf)])
            if os.path.isdir(os.path.join(base, 'archives')):
                return os.path.join(base, 'archives'), root
    for suf in UPDATE_SUFFIXES:
        if os.path.isdir(root + suf):
            return a, root + suf
    return a, None


def set_layout(archives):
    """Active la lecture « comme shadPS4 » pour ce jeu. -> {'archives': dossier logique (jeu de base), 'update': racine
    de la mise a jour ou None}."""
    global _overlay
    base, up = detect_layout(archives)
    _overlay = (os.path.normcase(os.path.abspath(os.path.dirname(base))), os.path.abspath(up)) if up else None
    invalidate_cache()
    _orig_cache.clear()
    return {'archives': base, 'update': up}


def real(path):
    """Fichier lu par le jeu pour ce chemin logique : celui de la mise a jour s'il existe, sinon le chemin lui-meme."""
    if not _overlay or not path:
        return path
    full = os.path.abspath(path)
    base, up = _overlay
    low = os.path.normcase(full)
    if low != base and not low.startswith(base + os.sep):
        return path
    q = os.path.join(up, full[len(base) + 1:]) if low != base else up
    return q if os.path.exists(q) else path


def exists(path):
    return os.path.exists(real(path))


def listdir(d):
    """Noms du dossier tels que le jeu les voit (jeu de base + mise a jour)."""
    names = set(os.listdir(d)) if os.path.isdir(d) else set()
    if _overlay:
        full = os.path.abspath(d)
        base, up = _overlay
        low = os.path.normcase(full)
        if low == base or low.startswith(base + os.sep):
            q = os.path.join(up, full[len(base) + 1:]) if low != base else up
            if os.path.isdir(q):
                have = {n.lower() for n in names}
                names |= {n for n in os.listdir(q) if n.lower() not in have}
    return sorted(names)


_cache = {}                     # chemin -> (empreinte, IgaArchive, {nom minuscule: entree}, verrou)
_cache_lock = threading.Lock()


def cached_archive(path):
    """Archive ouverte et indexee, reutilisee tant que le fichier ne change pas (taille / date)."""
    path = real(path)
    st = os.stat(path)
    stamp = (st.st_size, st.st_mtime_ns)
    with _cache_lock:
        hit = _cache.get(path)
        if hit and hit[0] == stamp:
            return hit[1], hit[2], hit[3]
        if hit:
            hit[1].f.close()
        arc = IgaArchive(path)
        index = {e.logical_name.lower(): e for e in arc.entries}
        _cache[path] = (stamp, arc, index, threading.Lock())
        return arc, index, _cache[path][3]


def invalidate_cache(path=None):
    with _cache_lock:
        for p in ([real(path)] if path else list(_cache)):
            hit = _cache.pop(p, None)
            if hit:
                hit[1].f.close()
    with _rl_lock:                                   # lectures d'origine gardees (read_latest) : oubliees aussi
        _views.clear(); _data.clear()
        global _data_bytes, epoch
        _data_bytes = 0
        epoch += 1                                   # memoires des appelants (server.library_files...) perimees


epoch = 0                                            # change a chaque ecriture d'archive (voir invalidate_cache)


# lectures « d'origine » de read_latest (2026-11-21, vitesse : ~1 500 lectures et ~50 000 acces disque par generation) :
# vue de chaque archive (archive ouverte, index, sauvegarde) gardee _VIEW_TTL s, contenus decompresses gardes (256 Mo au
# plus) tant que l'archive ouverte est la meme. Toute ecriture d'archive passe par invalidate_cache, qui vide tout.
import time as _time
from collections import OrderedDict as _OD
_VIEW_TTL = 2.0
_DATA_MAX, _DATA_ONE = 256 << 20, 8 << 20
_rl_lock = threading.Lock()
_views, _data, _data_bytes = {}, _OD(), 0


def _orig_view(p):
    now = _time.monotonic()
    with _rl_lock:
        hit = _views.get(p)
    if hit and now - hit[0] < _VIEW_TTL:
        return hit[1]
    v = None
    if exists(p):
        view = original_archive(p)
        arc, index, lock = view if view else cached_archive(p)
        v = (arc, index, lock, _backup_info(p) if not view else None)
    with _rl_lock:
        _views[p] = (now, v)
    return v


def archives_with(archives_dir, logical_name, track_pak=None):
    """Archives contenant le fichier, de la plus prioritaire (mise a jour) a la moins prioritaire."""
    names = list(UPDATE_ARCHIVES) + ([track_pak] if track_pak else [])
    out = []
    for n in names:
        p = os.path.join(archives_dir, n)
        if exists(p) and logical_name.lower() in cached_archive(p)[1]:
            out.append(p)                          # chemin logique (real() a l'ecriture)
    return out


class _OverlayFile:
    """Fichier dont les premiers octets viennent d'une sauvegarde (en-tete + TOC d'origine)."""

    def __init__(self, path, head):
        self.f, self.head, self.pos, self.path = open_shared(path), head, 0, path

    def seek(self, pos, whence=0):
        self.pos = pos if whence == 0 else (self.pos + pos if whence == 1 else os.path.getsize(self.path) + pos)
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        out = b''
        if self.pos < len(self.head):
            out = self.head[self.pos:self.pos + n] if n >= 0 else self.head[self.pos:]
            self.pos += len(out)
            n = n - len(out) if n >= 0 else n
            if n == 0:
                return out
        self.f.seek(self.pos)
        rest = self.f.read(n)
        self.pos += len(rest)
        return out + rest

    def close(self):
        self.f.close()


_orig_cache = {}


def original_archive(path):
    """(archive, index, verrou) de l'archive TELLE QU'AVANT le mod installe (sauvegarde v2), sinon None."""
    path = real(path)
    info = _backup_info(path)
    if not info or info.get('version') != 2:
        return None
    stamp = (os.path.getsize(path), os.path.getmtime(path))
    hit = _orig_cache.get(path)
    if hit and hit[0] == stamp:
        return hit[1:]
    if hit:
        hit[1].f.close()
    head = open(toc_backup_path(path), 'rb').read()
    arc = IgaArchive(path, _OverlayFile(path, head))
    index = {e.logical_name.lower(): e for e in arc.entries}
    _orig_cache[path] = (stamp, arc, index, threading.Lock())
    return arc, index, _orig_cache[path][3]


def read_latest(archives_dir, logical_name, track_pak=None, original=True):
    """Contenu de la version la plus recente d'un fichier (update2 > update > archive de la piste).

    original=True : si un mod est installe sur l'archive, lit la version d'origine (sauvegarde) ; un fichier
    ajoute par le mod n'existe donc pas dans cette vue.
    """
    names = ([] if original else [LAYER_ARCHIVE]) + list(UPDATE_ARCHIVES) + ([track_pak] if track_pak else [])
    if original:                                     # chemin rapide : vues et contenus gardes (voir _orig_view)
        global _data_bytes
        low = logical_name.lower()
        for n in names:
            p = os.path.join(archives_dir, n)
            v = _orig_view(p)
            if v is None:
                continue
            arc, index, lock, info = v
            e = index.get(low)
            if e is None:
                continue
            saved = info['entries'].get(str(e.index)) if info and info.get('version', 1) == 1 else None
            if saved:                                        # ancienne sauvegarde : entrees seulement
                a, b, size, blk = struct.unpack('<IIII', bytes.fromhex(saved))
                e = Entry(e.index, e.name, e.logical_name, a | ((b & 0xff) << 32), b >> 8, size,
                          blk >> 28, blk & 0x0FFFFFFF, e.name_hash)
            key = (p, id(arc), e.index, saved)
            with _rl_lock:
                hit = _data.get(key)
                if hit is not None and hit[0] is arc:
                    _data.move_to_end(key)
                    return hit[1], p
            with lock:                               # le fichier ouvert est partage entre threads
                data = arc.read(e)
            if len(data) <= _DATA_ONE:
                with _rl_lock:
                    _data[key] = (arc, data); _data_bytes += len(data)
                    while _data_bytes > _DATA_MAX and _data:
                        _data_bytes -= len(_data.popitem(last=False)[1][1])
            return data, p
        raise KeyError(logical_name)
    for n in names:
        p = os.path.join(archives_dir, n)
        if not exists(p):
            continue
        view = original_archive(p) if original else None
        arc, index, lock = view if view else cached_archive(p)
        e = index.get(logical_name.lower())
        if e is None:
            continue
        info = _backup_info(p) if original and not view else None
        if info and info.get('version', 1) == 1:              # ancienne sauvegarde : entrees seulement
            saved = info['entries'].get(str(e.index))
            if saved:
                a, b, size, blk = struct.unpack('<IIII', bytes.fromhex(saved))
                e = Entry(e.index, e.name, e.logical_name, a | ((b & 0xff) << 32), b >> 8, size,
                          blk >> 28, blk & 0x0FFFFFFF, e.name_hash)
        with lock:                                   # le fichier ouvert est partage entre threads
            data = arc.read(e)
        return data, p
    raise KeyError(logical_name)


def backup_path(archive):
    return real(archive) + '.ctrmod.json'          # a cote du fichier que le jeu lit


def toc_backup_path(archive):
    return real(archive) + '.ctrmod.toc'


def _backup_info(archive):
    bk = backup_path(archive)
    return json.load(open(bk)) if os.path.exists(bk) else None


def fnv1a_lower(s):
    h = 0x811C9DC5
    for c in s.lower().encode('latin1'):
        h = ((h ^ c) * 0x01000193) & 0xFFFFFFFF
    return h


FULL_PREFIX = 'temporary/octane/data/ps4/output/'


def install(archive, files):
    """Installe des fichiers (remplaces OU ajoutes) en place, de facon reversible (voir uninstall).

    Sauvegarde : tout l'en-tete jusqu'aux premieres donnees (TOC d'origine) + taille d'origine. Les nouvelles
    donnees sont ajoutees en fin d'archive, non compressees ; la TOC est reconstruite (triee par hash
    FNV-1a du nom logique en minuscules, diviseur et marge de recherche recalcules) et la table des noms
    reecrite en fin de fichier."""
    archive = real(archive)
    bk = backup_path(archive)
    if os.path.exists(bk):
        raise RuntimeError(f'un mod est deja installe sur {archive} : lancer uninstall d\'abord')
    invalidate_cache(archive)
    arc = IgaArchive(archive)
    limit, moved = _plan_toc_space(arc, files)
    arc.f.seek(0)
    head = arc.f.read(limit)            # en-tete + TOC + donnees des fichiers deplaces (recouvertes par la TOC)
    size = os.path.getsize(archive)
    arc.f.close()
    open(toc_backup_path(archive), 'wb').write(head)                       # sauvegarde AVANT modification
    with open(bk, 'w') as f:
        json.dump({'version': 2, 'original_size': size, 'files': sorted(files),
                   'moved': sorted(e.logical_name for e in moved)}, f, indent=1)
    _rebuild_with_files(archive, files, limit, moved)


def _plan_toc_space(arc, files):
    """Place de la TOC : elle s'etend jusqu'aux premieres donnees. Si les fichiers ajoutes (20 o d'entree chacun)
    ne tiennent pas, les fichiers stockes juste apres la TOC sont deplaces en fin d'archive (leurs blocs sont
    adresses depuis le debut du fichier : ils restent valides). Retourne (nouvelle limite, entrees a deplacer)."""
    by_name = {e.logical_name.lower() for e in arc.entries}
    n_new = len(arc.entries) + sum(1 for n in files if n.lower() not in by_name)
    toc_size = struct.unpack('<I', _read_at(arc.f, 8, 4))[0]
    need = 0x38 + n_new * 20 + (toc_size - len(arc.entries) * 20)
    starts = sorted({e.offset for e in arc.entries})
    limit = next((s for s in starts if s >= need), None)
    if limit is None:
        raise RuntimeError(f'plus de place dans la TOC de {arc.path}')
    return limit, [e for e in arc.entries if e.offset < limit]


def _read_at(f, pos, n):
    f.seek(pos)
    return f.read(n)


def _rebuild_with_files(archive, files, limit=None, moved=()):
    archive = real(archive)
    arc = IgaArchive(archive)
    sector = arc.sector
    first_data = limit or min(e.offset for e in arc.entries)
    # fichiers deplaces : etendue brute (jusqu'au debut du fichier suivant), lue avant toute ecriture
    starts = sorted({e.offset for e in arc.entries})
    relocate = {}
    for e in moved:
        if e.logical_name.lower() in {n.lower() for n in files}:
            continue                                       # remplace : ses nouvelles donnees sont ajoutees de toute facon
        end = next(s for s in starts if s > e.offset)
        relocate[e.index] = _read_at(arc.f, e.offset, end - e.offset)
    arc.f.seek(0)
    hdr = bytearray(arc.f.read(0x38))
    n_old = len(arc.entries)
    arc.f.seek(0x38)
    toc = arc.f.read(struct.unpack_from('<I', hdr, 8)[0])
    blocks = toc[n_old * 20:]                                  # tables de blocs (inchangees)
    arc.f.close()
    by_name = {e.logical_name.lower(): e for e in arc.entries}
    rows = []                                                  # (hash, entree 16 o, nom complet, nom logique)
    max_ord = max((e.ordinal for e in arc.entries if e.ordinal < 0xFFFFFF), default=0)   # 0xFFFFFF = sentinelle
    with open(archive, 'r+b') as f:
        placed = {}
        for name, data in files.items():
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            pos += -pos % sector
            f.write(b'\0' * (pos - f.tell()))
            f.write(data)
            f.write(b'\0' * (-f.tell() % sector))
            placed[name.lower()] = (pos, len(data))
        new_offset = {}
        for idx, blob in relocate.items():                      # meme contenu brut, plus loin
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            pos += -pos % sector
            f.write(b'\0' * (pos - f.tell()))
            f.write(blob)
            new_offset[idx] = pos
        for e in arc.entries:
            off = new_offset.get(e.index, e.offset)
            raw = struct.pack('<IIII', off & 0xFFFFFFFF, ((off >> 32) & 0xFF) | (e.ordinal << 8), e.size,
                              (e.ctype << 28) | (e.block_index & 0x0FFFFFFF))
            if e.logical_name.lower() in placed:
                pos, ln = placed[e.logical_name.lower()]
                raw = struct.pack('<IIII', pos & 0xFFFFFFFF, ((pos >> 32) & 0xFF) | (e.ordinal << 8), ln,
                                  (TYPE_NONE << 28) | 0x0FFFFFFF)
            rows.append((e.name_hash, raw, e.name, e.logical_name))
        for name in files:
            if name.lower() in by_name:
                continue
            max_ord += 1
            pos, ln = placed[name.lower()]
            raw = struct.pack('<IIII', pos & 0xFFFFFFFF, ((pos >> 32) & 0xFF) | (max_ord << 8), ln,
                              (TYPE_NONE << 28) | 0x0FFFFFFF)
            rows.append((fnv1a_lower(name), raw, FULL_PREFIX + name, name))
        rows.sort(key=lambda r: r[0])
        n = len(rows)
        new_toc = b''.join(struct.pack('<I', r[0]) for r in rows) + b''.join(r[1] for r in rows) + blocks
        if 0x38 + len(new_toc) > first_data:
            raise RuntimeError(f'plus de place dans la TOC de {archive} ({0x38 + len(new_toc)} > {first_data})')
        # table des noms : offsets u32 puis « nom complet \0 nom logique \0 » (alignes sur 2 comme l'original ?)
        strings, offs = bytearray(), []
        for r in rows:
            offs.append(n * 4 + len(strings))
            strings += r[2].encode('latin1') + b'\0' + r[3].encode('latin1') + b'\0'
        names_blob = struct.pack(f'<{n}I', *offs) + bytes(strings)
        f.seek(0, os.SEEK_END)
        name_off = f.tell()
        name_off += -name_off % 16
        f.write(b'\0' * (name_off - f.tell()))
        f.write(names_blob)
        # recherche par hash : indice ~ hash // diviseur, a +/- marge pres
        div = min(0xFFFFFFFF, max(1, (1 << 32) // n))   # un seul fichier : 2^32 ne tient pas dans l'en-tete (u32)
        slop = max(abs(i - r[0] // div) for i, r in enumerate(rows)) + 1
        struct.pack_into('<II', hdr, 0x08, len(new_toc), n)
        struct.pack_into('<II', hdr, 0x14, div, slop)
        struct.pack_into('<QI', hdr, 0x28, name_off, len(names_blob))
        f.seek(0)
        f.write(bytes(hdr))
        f.write(new_toc)
        f.write(b'\0' * (first_data - 0x38 - len(new_toc)))
    invalidate_cache(archive)


def uninstall(archive):
    archive = real(archive)
    invalidate_cache(archive)
    _orig_cache.pop(archive, None)
    bk = backup_path(archive)
    info = json.load(open(bk))
    if info.get('version') == 2:
        head = open(toc_backup_path(archive), 'rb').read()
        with open(archive, 'r+b') as f:
            f.seek(0)
            f.write(head)
            f.truncate(info['original_size'])
        os.remove(toc_backup_path(archive))
    else:                                                       # ancienne sauvegarde : entrees seulement
        arc = IgaArchive(archive)
        n = len(arc.entries)
        arc.f.close()
        with open(archive, 'r+b') as f:
            for idx, raw in info['entries'].items():
                f.seek(0x38 + n * 4 + int(idx) * 16)
                f.write(bytes.fromhex(raw))
            f.truncate(info['original_size'])
    os.remove(bk)


def match(e, pattern):
    if not pattern:
        return True
    pattern = pattern.lower()
    name = e.logical_name.lower()
    return fnmatch.fnmatch(name, pattern) or pattern in name


def safe_path(name):
    name = name.replace('\\', '/').lstrip('/')
    parts = [re.sub(r'[<>:"|?*]', '_', p) for p in name.split('/') if p not in ('', '.', '..')]
    return os.path.join(*parts)


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, path = argv[1], argv[2]
    if cmd == 'replace':
        reps = {}
        for spec in argv[4:]:
            name, _, src = spec.partition('=')
            reps[name] = open(src, 'rb').read()
        replace_files(path, argv[3], reps)
        print(f'{len(reps)} fichier(s) remplace(s) -> {argv[3]}')
        return 0
    if cmd == 'install':
        reps = {}
        for spec in argv[3:]:
            name, _, src = spec.partition('=')
            reps[name] = open(src, 'rb').read()
        install(path, reps)
        print(f'{len(reps)} fichier(s) installe(s) dans {path} (sauvegarde : {backup_path(path)})')
        return 0
    if cmd == 'uninstall':
        uninstall(path)
        print(f'{path} restaure')
        return 0
    arc = IgaArchive(path)
    if cmd == 'info':
        sizes = sum(e.size for e in arc.entries)
        print(f'{path}\n  IGA v{arc.version}, {len(arc.entries)} fichiers, {sizes / 1e6:.1f} Mo decompresses')
        ext = {}
        for e in arc.entries:
            x = os.path.splitext(e.logical_name)[1].lower()
            ext[x] = ext.get(x, 0) + 1
        for x, c in sorted(ext.items(), key=lambda kv: -kv[1]):
            print(f'  {x or "(sans)":10} {c}')
    elif cmd == 'list':
        pattern = argv[3] if len(argv) > 3 else None
        for e in sorted(arc.entries, key=lambda e: e.logical_name.lower()):
            if match(e, pattern):
                print(f'{e.size:>10}  {"lzma" if e.ctype == TYPE_LZMA else "raw ":4}  {e.logical_name}')
    elif cmd == 'extract':
        out_dir = argv[3]
        pattern = argv[4] if len(argv) > 4 else None
        count = 0
        for e in arc.entries:
            if not match(e, pattern):
                continue
            dst = os.path.join(out_dir, safe_path(e.logical_name))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as o:
                o.write(arc.read(e))
            count += 1
        print(f'{count} fichiers extraits dans {out_dir}')
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
