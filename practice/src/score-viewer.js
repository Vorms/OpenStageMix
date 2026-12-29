// SPDX-License-Identifier: Apache-2.0
/** A small, audio-independent viewer for the bundled two-page demonstration.
 * Only the requested page is attached; zoom uses CSS, never a PDF decoder.
 * This is not a song association or a timing map.
 */
const PAGES = Object.freeze([
  './examples/score/page-1.png', './examples/score/page-2.png'
]);
const ZOOM_LEVELS = Object.freeze([100, 125, 150, 200]);

export class ScoreViewer {
  constructor(ui, makeImage = () => document.createElement('img')) {
    this.ui = ui;
    this.makeImage = makeImage;
    this.page = 0;
    this.zoomIndex = 0;
    this.image = null;
    this.state = 'idle';
    ui.toggle.onclick = () => this.toggle();
    ui.previous.onclick = () => this.go(-1);
    ui.next.onclick = () => this.go(1);
    ui.zoomOut.onclick = () => this.zoom(-1);
    ui.zoomIn.onclick = () => this.zoom(1);
    ui.retry.onclick = () => {
      if (!ui.panel.hidden && this.state === 'error') this.load();
    };
    this.render();
  }

  toggle() {
    const {panel, layout} = this.ui;
    panel.hidden = !panel.hidden;
    layout.classList.toggle('score-open', !panel.hidden);
    if (!panel.hidden && this.state === 'idle') this.load();
    this.render();
  }

  go(direction) {
    if (this.ui.panel.hidden) return;
    const next = this.page + direction;
    if (!Number.isInteger(next) || next < 0 || next >= PAGES.length || next === this.page) return;
    this.page = next;
    this.load();
  }

  zoom(direction) {
    const next = this.zoomIndex + direction;
    if (this.ui.panel.hidden || !Number.isInteger(next) || next < 0 || next >= ZOOM_LEVELS.length) return;
    this.zoomIndex = next;
    this.render();
  }

  load() {
    // Ignore stale events when a user changes page during a download.
    const image = this.makeImage();
    this.image = image;
    this.state = 'loading';
    image.alt = `Old 100th, page ${this.page + 1} of ${PAGES.length}`;
    image.decoding = 'async';
    image.onload = () => {
      if (this.image !== image) return;
      this.state = 'ready';
      this.render();
    };
    image.onerror = () => {
      if (this.image !== image) return;
      this.state = 'error';
      this.render();
    };
    this.ui.viewport.replaceChildren(image);
    this.ui.viewport.scrollLeft = 0;
    this.render();
    image.src = PAGES[this.page];
  }

  render() {
    const {ui} = this;
    const visible = !ui.panel.hidden;
    ui.toggle.textContent = visible ? 'Hide score' : 'Show score';
    ui.toggle.setAttribute('aria-expanded', String(visible));
    ui.previous.disabled = this.page === 0;
    ui.next.disabled = this.page === PAGES.length - 1;
    ui.zoomOut.disabled = this.zoomIndex === 0;
    ui.zoomIn.disabled = this.zoomIndex === ZOOM_LEVELS.length - 1;
    ui.page.textContent = `Page ${this.page+1} / ${PAGES.length}`;
    ui.zoom.textContent = `${ZOOM_LEVELS[this.zoomIndex]}%`;
    ui.retry.hidden = this.state !== 'error';
    ui.status.textContent = this.state === 'loading' ? 'Loading score…' :
      this.state === 'error' ? 'Score page unavailable. Try again.' : '';
    if (this.image) {
      this.image.hidden = this.state !== 'ready';
      this.image.style.width = `${ZOOM_LEVELS[this.zoomIndex]}%`;
    }
  }
}
