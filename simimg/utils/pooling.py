"""Work on many files in parallel: file checksums, image information, thumbnails
and image hashes. The worker functions run in a pool of processes that is kept
for the lifetime of the program. They return None instead of raising for a
file that cannot be handled.
"""
import multiprocessing
import os

import simimg.utils.database as DB
import simimg.utils.handyfunctions as HF
import simimg.utils.hashing as HASHING
import simimg.utils.imageinfo as II
import simimg.utils.pillowplus as PP

_MAX_CHUNK_SIZE = 16


class WorkerPool:
    "A pool of worker processes that is created when first needed"

    def __init__(self):
        self._processes = os.cpu_count() or 1
        self._pool = None

    def map(self, func, items, progress=None):
        """List of the results of func for all items, in arbitrary order.
        progress(done, total) is called after each result."""
        items = list(items)
        if not items:
            return []
        if self._pool is None:
            self._pool = multiprocessing.Pool(self._processes)
        chunk_size = max(1, min(_MAX_CHUNK_SIZE, len(items) // (4 * self._processes)))
        results = []
        for result in self._pool.imap_unordered(func, items, chunk_size):
            results.append(result)
            if progress:
                progress(len(results), len(items))
        return results

    def close(self):
        if self._pool is not None:
            self._pool.terminate()
            self._pool.join()
            self._pool = None


def _checksum_worker(path):
    try:
        return (path, HF.partial_file_hash(path))
    except OSError:
        return (path, None)


def _load_worker(args):
    "Information and thumbnail of one image, reading the file once"
    checksum, path, thumb_params = args
    try:
        raw = PP.image_open_no_rotate(path)
        if raw is None:
            return (checksum, None, None)
        exif = PP.read_exif(raw)
        info = II.read_image_info(raw, exif)
        img = PP.apply_orientation(raw, PP.exif_orientation(exif))
        return (checksum, info, _thumbnail(img, thumb_params))
    except Exception:
        return (checksum, None, None)


def _thumbnail(img, thumb_params):
    size, channel, upscale = thumb_params
    return PP.make_thumbnail(img, size, size, channel=channel, upscale=upscale)


def _thumbnail_worker(args):
    checksum, path, thumb_params = args
    try:
        img = PP.image_open(path)
        return (checksum, None if img is None else _thumbnail(img, thumb_params))
    except Exception:
        return (checksum, None)


def _hash_worker(args):
    checksum, path, method = args
    try:
        return (checksum, HASHING.HASH_FUNCTIONS[method](PP.image_open(path)))
    except Exception:
        return (checksum, None)


def compute_checksums(pool, paths, progress=None):
    "dict path -> checksum (None where the file could not be read)"
    return dict(pool.map(_checksum_worker, paths, progress))


def load_images(pool, items, thumb_params, progress=None):
    """dict checksum -> (ImageInfo, thumbnail) for items (checksum, path).
    thumb_params is (size, channel, upscale). Unreadable images give (None, None)"""
    args = [(checksum, path, thumb_params) for checksum, path in items]
    return {c: (info, thumb) for c, info, thumb in pool.map(_load_worker, args, progress)}


def make_thumbnails(pool, items, thumb_params, progress=None):
    "dict checksum -> thumbnail for items (checksum, path)"
    args = [(checksum, path, thumb_params) for checksum, path in items]
    return dict(pool.map(_thumbnail_worker, args, progress))


def ensure_hashes(pool, records, method, db_connection=None, progress=None):
    """Make sure that every record has its hash for this method: from the
    database when it is stored there, else calculated (and stored)."""
    pending = {r.checksum: r for r in records if method not in r.hashes}
    if not pending:
        return

    stored = DB.get_hashes(pending, method, db_connection=db_connection)
    for checksum, value in stored.items():
        pending[checksum].hashes[method] = value

    args = [
        (checksum, record.path, method)
        for checksum, record in pending.items() if checksum not in stored
    ]
    calculated = [(c, v) for c, v in pool.map(_hash_worker, args, progress) if v is not None]
    for checksum, value in calculated:
        pending[checksum].hashes[method] = value
    DB.set_hashes(calculated, method, db_connection=db_connection)
