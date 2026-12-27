"""Render a public-domain hymn melody as three synchronized WAV tracks."""
import math
from pathlib import Path
import array
import wave
import sys

RATE=48000
BEAT=0.5
# Soprano from Genevan Psalter 1551, Mutopia 194 (CC0 transcription).
# Durations are quarter-note units; half notes = 2, whole notes = 4.
NOTES=[
(67,4),(67,2),(66,2),(64,2),(62,2),(67,4),(69,4),(71,4),
(71,4),(71,2),(71,2),(69,2),(67,2),(72,4),(71,4),(69,4),
(67,4),(69,2),(71,2),(69,2),(67,2),(64,4),(66,4),(67,4),
(74,4),(71,2),(67,2),(69,2),(72,2),(71,4),(69,4),(67,4)]
def write_wav(path, values):
    if sys.byteorder != "little": values.byteswap()
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,RATE,0,"NONE","not compressed"))
        f.writeframes(values.tobytes())
def voice(octave):
    out=array.array("h")
    for midi,beats in NOTES:
        n=round(beats*BEAT*RATE)
        freq=440*2**((midi+octave-69)/12)
        for i in range(n):
            envelope=min(1,i/480,(n-1-i)/960)
            phase=2*math.pi*freq*i/RATE
            out.append(round(7000*envelope*(math.sin(phase)+0.2*math.sin(2*phase))))
    return out
def main():
    root=Path("examples/generated");root.mkdir(parents=True,exist_ok=True)
    write_wav(root/"melody.wav",voice(0))
    write_wav(root/"octave.wav",voice(-12))
    count=round(BEAT*RATE); one=array.array("h",[0])*count
    for i in range(480):
        one[i]=round(4500*(1-i/480)*math.sin(2*math.pi*1000*i/RATE))
    write_wav(root/"click.wav",one*sum(beats for _,beats in NOTES))
if __name__=="__main__":main()
