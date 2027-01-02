# SPDX-License-Identifier: Apache-2.0
"""Explicit small FFmpeg smoke. Pass a new private temporary directory."""
import json
import math
from pathlib import Path
import struct
import sys
from uuid import uuid4
import wave
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from package_library import package
from practice_archive import fingerprint
from preprocessor.pipeline import AudioConverter
from preprocessor.offline import prepare_levels

root = Path(sys.argv[1])
root.mkdir()
stems = []
for i in range(16):
    stem = root/f'tone-{i}.wav'
    with wave.open(str(stem), 'wb') as w:
        w.setparams((1, 2, 48000, 0, 'NONE', ''))
        period = b''.join(struct.pack('<h', int(2000*math.sin(2*math.pi*(4+i)*j/480)))
                          for j in range(480))
        w.writeframes(period*550)
    stems.append(stem)
for n in (1, 3, 16):
    entry = root/'entries'/str(n)
    bundle = entry/'bundle'
    report = prepare_levels(AudioConverter(), stems[:n], bundle, apply=True, compact=True, reviewed=True)
    assert report['verified'] and report['total_slots'] == n
    song = dict(version=1, id=str(uuid4()), title=f'Test {n}', published=True,
                revision='r1', analysis_sha256=fingerprint(bundle/'audio-analysis.json'))
    (entry/'song.json').write_text(json.dumps(song), encoding='utf8')
    output = root/f'archive-{n}'
    package(entry, output)
    with zipfile.ZipFile(output/song['id']/'bundle.zip') as z:
        assert len(z.namelist()) == 4*n + 5
        print(n, len(z.namelist()), 'members', flush=True)
