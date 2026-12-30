// SPDX-License-Identifier: Apache-2.0
// Presentation only. Values are read once by the transport on Play.
const DEFAULTS = Object.freeze({tempo:100, pitch:0});

export function mountRehearsal(panel, onTempo, supported) {
  const controls = panel.querySelector('fieldset');
  const speed = panel.querySelector('#tempo-percent');
  const key = panel.querySelector('#pitch-steps');
  const info = panel.querySelector('#rehearsal-info');
  const summary = panel.querySelector('#rehearsal-values');
  const pitchLabel = n => (n>0?'+':'')+n+' st';
  for(let n=50;n<=125;n+=5) speed.add(new Option(n+'%',n));
  for(let n=-6;n<=6;n++) key.add(new Option(pitchLabel(n),n));
  let selection = DEFAULTS;
  function update({tempo,pitch}) {
    selection = Object.freeze({tempo,pitch});
    speed.value = String(tempo);
    key.value = String(pitch);
    summary.textContent = tempo+'% · '+pitchLabel(pitch);
    info.textContent = !supported ? 'Requires HTTPS or localhost.' :
      tempo===100 && pitch===0 ? 'Original audio' :
      'All tracks, including click. Original notation.';
    onTempo(tempo);
  }
  controls.onchange = () => update({tempo:Number(speed.value),pitch:Number(key.value)});
  panel.querySelector('#normal-speed').onclick = () => update(DEFAULTS);
  update(DEFAULTS);
  controls.disabled = !supported;
  panel.hidden = false;
  return {
    read: () => selection,
    lock(busy) {
      const disabled = !supported || busy;
      if(controls.disabled!==disabled) controls.disabled = disabled;
    }
  };
}
