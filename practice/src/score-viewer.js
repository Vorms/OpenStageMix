// SPDX-License-Identifier: Apache-2.0
import {cueAt,SCORE_ZOOM_LEVELS} from './score-timing.js';
import {SCORE_MAP} from './score-map.js';
import {TEMPO_BPM} from './score-notation.js';
/** Audio-independent presentation. Receives only a read-only playback position. */
import {cueIndex,layoutForNote,groupContains,groupAsset,groupRect,cueAtGroupPoint} from './score-layout.js';
const ZOOM_LEVELS = SCORE_ZOOM_LEVELS;
export const SCORE_ZOOM_KEY = 'openstagemix.practice.score.zoom';

function savedZoom(storage){
  try{
    const value=storage?.getItem(SCORE_ZOOM_KEY);
    const index=ZOOM_LEVELS.findIndex(level=>String(level)===value);
    if(index>=0)return index;
  }catch{/* Storage may be blocked or unavailable. */}
  return ZOOM_LEVELS.indexOf(100);
}

export class ScoreViewer {
  constructor(ui, makeImage = () => document.createElement('img'), onEvent=()=>{}, {storage,onSeek=()=>false,measure=()=>({width:720,height:300})}={}) {
    this.ui = ui;
    this.makeImage = makeImage;
    this.onEvent=onEvent;
    this.storage=storage;
    this.onSeek=onSeek;
    this.seekEnabled=false;
    this.zoomIndex = savedZoom(storage);
    this.measure=measure;
    this.group=this.layout(0);
    this.image = null;
    this.state = 'idle';
    this.associated=false;
    this.following=false;
    this.cue=null;
    this.seconds=0;
    ui.previous.onclick = () => this.go(-1);
    ui.next.onclick = () => this.go(1);
    ui.zoomOut.onclick = () => this.zoom(-1);
    ui.zoomIn.onclick = () => this.zoom(1);
    ui.follow.onchange=()=>{
      this.following=this.associated && ui.follow.checked;
      this.emit('follow');
      this.update(this.seconds);
      this.render();
    };
    ui.retry.onclick = () => {
      if (!ui.panel.hidden && this.state === 'error') {this.emit('retry');this.load();}
    };
    this.render();
  }

  get visible(){return !this.ui.panel.hidden;}

  emit(action){this.onEvent(action,SCORE_MAP.cues[this.group.start*this.group.columns].page+1,ZOOM_LEVELS[this.zoomIndex]);}

  layout(note){
    const {width,height}=this.measure();
    return layoutForNote(note,ZOOM_LEVELS[this.zoomIndex],width||720,height||300);
  }

  /** Reflow on resize/orientation change without touching playback. */
  resize(){
    if(!this.visible)return;
    const anchor=this.following&&this.cue?cueIndex(this.cue):this.group.start*this.group.columns;
    const next=this.layout(anchor);
    const changed=next.width!==this.group.width||next.count!==this.group.count||
      next.columns!==this.group.columns||next.scale!==this.group.scale;
    if(changed){this.group=next;this.load();}
    else this.render();
  }

  setSeekEnabled(value) {
    if(this.seekEnabled===value)return;
    this.seekEnabled=value;
    this.renderSeekHint();
  }

  renderSeekHint(){
    this.ui.imageSlot.classList.toggle('score-seek-enabled',this.seekEnabled&&this.associated);
  }

  /** Pointer coordinates are normalized against the displayed image, including
   * CSS zoom and scroll. Navigation never runs for an unassociated score. */
  selectNote(image,event){
    if(!this.visible||!this.associated||!this.seekEnabled||
       this.state!=='ready'||image!==this.image)return;
    const bounds=image.getBoundingClientRect();
    if(!(bounds.width>0&&bounds.height>0))return;
    const cue=cueAtGroupPoint(this.group,(event.clientX-bounds.left)/bounds.width,
      (event.clientY-bounds.top)/bounds.height);
    if(!cue)return;
    const seconds=cue.start/SCORE_MAP.sampleRate;
    if(this.onSeek(seconds))this.onEvent('seek',cue.page+1,ZOOM_LEVELS[this.zoomIndex],seconds);
  }

  associate(value) {
    if (this.associated===value) return;
    this.associated=value;
    this.following=value;
    this.ui.follow.checked=value;
    this.update(this.seconds);
    this.render();
  }

  update(seconds) {
    this.seconds=seconds;
    const cue=this.associated && this.following ? cueAt(seconds) : null;
    if (this.ui.panel.hidden) {this.cue=cue;return;}
    if (cue && !groupContains(this.group,cue)) {
      this.cue=cue;
      this.group=this.layout(cueIndex(cue));
      this.emit('automaticPage');
      this.load();
    } else if (cue!==this.cue) {
      this.cue=cue;
      this.renderHighlight();
    }
  }

  setVisible(visible) {
    const changed=this.ui.panel.hidden===visible;
    this.ui.panel.hidden=!visible;
    if(changed)this.emit(visible?'open':'close');
    if (visible) {
      this.update(this.seconds);
      this.resize();
      if (this.state === 'idle') this.load();
    }
    this.render();
  }

  go(direction) {
    if (this.ui.panel.hidden || this.following) return;
    if(direction!==-1&&direction!==1)return;
    const {start,count,total}=this.group;
    const next=direction<0?Math.max(0,start-count):Math.min(total-count,start+count);
    if(next===start)return;
    this.group={...this.group,start:next};
    this.emit('page');
    this.load();
  }

  zoom(direction) {
    const next = this.zoomIndex + direction;
    if (this.ui.panel.hidden || !Number.isInteger(next) || next < 0 || next >= ZOOM_LEVELS.length) return;
    this.zoomIndex = next;
    try{this.storage?.setItem(SCORE_ZOOM_KEY,String(ZOOM_LEVELS[next]));}catch{/* Session-only zoom. */}
    this.emit('zoom');
    this.resize();
  }

  load() {
    const image = this.makeImage();
    this.image = image;
    this.state = 'loading';
    image.alt = `Old 100th, lines ${this.group.start+1}–${this.group.start+this.group.count} of ${this.group.total}`;
    image.decoding = 'async';
    image.onclick=event=>this.selectNote(image,event);
    image.onload = () => {
      if (this.image !== image) return;
      this.state = 'ready';
      this.emit('loaded');
      this.render();
    };
    image.onerror = () => {
      if (this.image !== image) return;
      this.state = 'error';
      this.emit('error');
      this.render();
    };
    this.ui.imageSlot.replaceChildren(image);
    this.ui.viewport.scrollLeft = 0;
    this.ui.viewport.scrollTop = 0;
    this.render();
    image.src = groupAsset(this.group);
  }

  // Marks follow the displayed layout independently of the playback cursor.
  setMarks(a,b) {
    const first=cueAt(a),end=cueAt(b);
    if(first===this.markA && end===this.markB)return;
    this.markA=first;
    this.markB=end;
    this.renderMarks();
  }

  renderMarks() {
    for(const key of ['markA','markB']){
      const node=this.ui[key];
      if(!node)continue;
      const rect=this.associated && this.state==='ready' && this[key] &&
        groupRect(this.group,this[key]);
      node.hidden=!rect;
      if(rect){
        const [x,y,w,h]=rect.map(v=>v*100);
        Object.assign(node.style,{left:x+'%',top:y+'%',width:w+'%',height:h+'%'});
      }
    }
  }

  renderHighlight() {
    this.renderMarks();
    const {ui,cue}=this;
    const rect=cue&&groupRect(this.group,cue);
    const show=Boolean(rect && this.state==='ready' && !ui.panel.hidden && this.following);
    ui.highlight.hidden=!show;
    if(!show)return;
    const [x,y,w,h]=rect.map(v=>v*100);
    Object.assign(ui.highlight.style,{left:x+'%',top:y+'%',width:w+'%',height:h+'%'});
    // At large zoom, keep the current note in horizontal view.
    const left=rect[0]*ui.sheet.offsetWidth, right=(rect[0]+rect[2])*ui.sheet.offsetWidth;
    if(left<ui.viewport.scrollLeft || right>ui.viewport.scrollLeft+ui.viewport.clientWidth)
      ui.viewport.scrollLeft=Math.max(0,left-ui.viewport.clientWidth/3);
  }

  /** Presentation only. Source cue timing remains in musical seconds. */
  setTempoPercent(percent) {
    this.tempoPercent=percent;
    this.render();
  }

  render() {
    const {ui} = this;
    ui.followLabel.hidden=!this.associated;
    if(ui.tempo){ui.tempo.hidden=!this.associated;ui.tempo.textContent=`♩ = ${Math.round(TEMPO_BPM*(this.tempoPercent??100)/100)} BPM`;}
    ui.description.textContent=this.associated?'Old 100th · Touch a note while playing or paused to seek.':'Display test only — not synchronized with the selected audio.';
    ui.previous.disabled = this.following || this.group.start===0;
    ui.next.disabled = this.following || this.group.start+this.group.count===this.group.total;
    ui.zoomOut.disabled = this.zoomIndex === 0;
    ui.zoomIn.disabled = this.zoomIndex === ZOOM_LEVELS.length - 1;
    ui.page.textContent = `Lines ${this.group.start+1}–${this.group.start+this.group.count} / ${this.group.total}`;
    ui.sheet.setAttribute("data-start-system",this.group.start);
    ui.sheet.setAttribute("data-system-count",this.group.count);
    ui.zoom.textContent = `${ZOOM_LEVELS[this.zoomIndex]}%`;
    ui.retry.hidden = this.state !== 'error';
    ui.status.textContent = this.state === 'loading' ? 'Loading score…' :
      this.state === 'error' ? 'Score lines unavailable. Try again.' : '';
    ui.sheet.style.width="100%";
    ui.sheet.setAttribute("data-notes-per-line",this.group.columns);
    ui.sheet.setAttribute("data-layout-width",this.group.width);
    if (this.image) this.image.hidden = this.state !== 'ready';
    this.renderSeekHint();
    this.renderHighlight();
  }
}
