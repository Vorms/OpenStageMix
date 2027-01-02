# SPDX-License-Identifier: Apache-2.0
"""Package one immutable published entry into a new, unpublished catalogue."""
import argparse
import json
import tempfile
import zipfile
from pathlib import Path

from http_library import sha
from library_server import caption, label, local, parse_metadata, published_id, require, verified_snapshot
from practice_archive import MAX_ARCHIVE, fingerprint


def package(entry, output):
    """Validate an existing prepared entry. Never modify or publish the source."""
    entry = local(entry.absolute())
    output = output.absolute()
    require(not output.exists() and not output.is_symlink()
            and not output.resolve().is_relative_to(entry.resolve()))
    with local(entry/'song.json').open('rb') as stream:
        raw = stream.read(4097)
    require(len(raw) <= 4096)
    song = parse_metadata(raw)
    key = published_id(song)
    revision = label(song['revision'])
    caption(song)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        folder = stage/key
        folder.mkdir()
        # Work from an isolated snapshot so the package and fingerprint agree.
        with tempfile.TemporaryDirectory(dir=stage) as work:
            bundle = Path(work)/'bundle'
            names, _, digest = verified_snapshot(entry, song, bundle)
            archive = folder/'bundle.zip'
            with zipfile.ZipFile(archive, 'x', allowZip64=False) as z:
                for name in names:
                    z.writestr(name, (bundle/name).read_bytes())
            require(archive.stat().st_size <= MAX_ARCHIVE)
        (folder/'song.json').write_bytes(raw)
        row = dict(id=key, revision=revision, path=key, song_sha256=sha(raw),
                   bundle_sha256=digest,
                   archive=dict(path=key+'/bundle.zip', bytes=archive.stat().st_size,
                                sha256=fingerprint(archive)))
        (stage/'index.json').write_text(json.dumps(dict(version=1, songs=[row])), encoding='utf8')
        require(not output.exists())
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('entry', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    package(args.entry, args.output)
