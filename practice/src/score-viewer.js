// SPDX-License-Identifier: Apache-2.0
import {cueAt} from './score-timing.js';
/** Audio-independent presentation. Receives only a read-only playback position. */
const PAGES = Object.freeze([
  './examples/score/page-1.png', './examples/score/page-2.png'
]);
const ZOOM_LEVELS = Object.freeze([100, 125, 150, 200]);

export class ScoreViewer {
  constructor(ui, makeImage = () => document.createElement('img'), onEvent=()=>{}) {
    this.ui = ui;
    this.makeImage = makeImage;
    this.onEvent=onEvent;
    this.page = 0;
    this.zoomIndex = 0;
    this.image = null;
    this.state = 'idle';
    this.associated=false;
    this.following=false;
    this.cue=null;
    this.seconds=0;
    ui.toggle.onclick = () => this.toggle();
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

  emit(action){this.onEvent(action,this.page+1,ZOOM_LEVELS[this.zoomIndex]);}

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
    if (cue && cue.page!==this.page) {
      this.cue=cue;
      this.page=cue.page;
      this.emit('automaticPage');
      this.load();
    } else if (cue!==this.cue) {
      this.cue=cue;
      this.renderHighlight();
    }
  }

  toggle() {
    const {panel, layout} = this.ui;
    panel.hidden = !panel.hidden;
    layout.classList.toggle('score-open', !panel.hidden);
    this.emit(panel.hidden?'close':'open');
    if (!panel.hidden) {
      this.update(this.seconds);
      if (this.state === 'idle') this.load();
    }
    this.render();
  }

  go(direction) {
    if (this.ui.panel.hidden || this.following) return;
    const next = this.page + direction;
    if (!Number.isInteger(next) || next < 0 || next >= PAGES.length || next === this.page) return;
    this.page = next;
    this.emit('page');
    this.load();
  }

  zoom(direction) {
    const next = this.zoomIndex + direction;
    if (this.ui.panel.hidden || !Number.isInteger(next) || next < 0 || next >= ZOOM_LEVELS.length) return;
    this.zoomIndex = next;
    this.emit('zoom');
    this.render();
  }

  load() {
    const image = this.makeImage();
    this.image = image;
    this.state = 'loading';
    image.alt = `Old 100th, page ${this.page + 1} of ${PAGES.length}`;
    image.decoding = 'async';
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
    this.render();
    image.src = PAGES[this.page];
  }

  renderHighlight() {
    const {ui,cue}=this;
    const show=Boolean(cue && cue.page===this.page && this.state==='ready' && !ui.panel.hidden && this.following);
    ui.highlight.hidden=!show;
    if(!show)return;
    const [x,y,w,h]=cue.rect.map(v=>v*100);
    Object.assign(ui.highlight.style,{left:x+'%',top:y+'%',width:w+'%',height:h+'%'});
    // At large zoom, keep the current note in horizontal view.
    const left=cue.rect[0]*ui.sheet.offsetWidth, right=(cue.rect[0]+cue.rect[2])*ui.sheet.offsetWidth;
    if(left<ui.viewport.scrollLeft || right>ui.viewport.scrollLeft+ui.viewport.clientWidth)
      ui.viewport.scrollLeft=Math.max(0,left-ui.viewport.clientWidth/3);
  }

  render() {
    const {ui} = this;
    const visible = !ui.panel.hidden;
    ui.toggle.textContent = visible ? 'Hide score' : 'Show score';
    ui.toggle.setAttribute('aria-expanded', String(visible));
    ui.followLabel.hidden=!this.associated;
    ui.description.textContent=this.associated?'Old 100th · follows the matching demonstration audio.':'Display test only — not synchronized with the selected audio.';
    ui.previous.disabled = this.following || this.page === 0;
    ui.next.disabled = this.following || this.page === PAGES.length - 1;
    ui.zoomOut.disabled = this.zoomIndex === 0;
    ui.zoomIn.disabled = this.zoomIndex === ZOOM_LEVELS.length - 1;
    ui.page.textContent = `Page ${this.page+1} / ${PAGES.length}`;
    ui.zoom.textContent = `${ZOOM_LEVELS[this.zoomIndex]}%`;
    ui.retry.hidden = this.state !== 'error';
    ui.status.textContent = this.state === 'loading' ? 'Loading score…' :
      this.state === 'error' ? 'Score page unavailable. Try again.' : '';
    ui.sheet.style.width=`${ZOOM_LEVELS[this.zoomIndex]}%`;
    if (this.image) this.image.hidden = this.state !== 'ready';
    this.renderHighlight();
  }
}
