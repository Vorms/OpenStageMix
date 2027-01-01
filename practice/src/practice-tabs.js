// SPDX-License-Identifier: Apache-2.0
/** Presentation-only tab and fullscreen controller. Never recreates track
 * controls, owns audio state, or calls a transport operation. */
export class PracticeTabs {
  constructor(ui, score, screen=document) {
    this.ui=ui;
    this.score=null;
    this.screen=screen;
    this.active=null;
    this.expanded=false;
    this.pending=false;
    for(const name of ['score','mixer']){
      const tab=ui[name+'Tab'];
      tab.onclick=()=>this.select(name);
      tab.onkeydown=event=>{
        if(!this.score)return;
        let next;
        if(['ArrowLeft','ArrowRight'].includes(event.key))next=name==='score'?'mixer':'score';
        else if(event.key==='Home')next='score';
        else if(event.key==='End')next='mixer';
        else return;
        event.preventDefault();
        this.select(next);
        ui[next+'Tab'].focus();
      };
    }
    ui.expand.onclick=()=>void this.toggleExpanded();
    screen.addEventListener?.('fullscreenchange',()=>this.renderExpanded());
    this.setScore(score);
    this.renderExpanded();
  }

  setScore(score){
    this.score?.setVisible(false);
    this.score=score;
    this.ui.scoreTab.hidden=!score;
    this.active=null;
    this.select(score?'score':'mixer');
  }

  select(name){
    if(name==='score'&&!this.score)return;
    if(!['score','mixer'].includes(name)||this.active===name)return;
    this.active=name;
    for(const key of ['score','mixer']){
      const selected=name===key;
      this.ui[key+'Tab'].setAttribute('aria-selected',String(selected));
      this.ui[key+'Tab'].tabIndex=selected?0:-1;
    }
    this.ui.mixerPanel.hidden=name!=='mixer';
    this.score?.setVisible(name==='score');
  }

  async toggleExpanded(){
    if(this.pending)return;
    this.pending=true;
    try{
      if(this.screen.fullscreenElement===this.ui.main){
        await this.screen.exitFullscreen();
        this.expanded=false;
      }else if(this.expanded){
        this.expanded=false;
      }else{
        // Fullscreen must be requested from this explicit user gesture.
        // A local HTTP deployment or older browser may reject it.
        if(typeof this.ui.main.requestFullscreen==='function'){
          try{await this.ui.main.requestFullscreen();}
          catch{this.expanded=true;}
        }else this.expanded=true;
      }
    }catch{
      // Browser may refuse exit; the fullscreenchange event remains authoritative.
      this.expanded=false;
    }finally{this.pending=false;this.renderExpanded();}
  }

  renderExpanded(){
    const native=this.screen.fullscreenElement===this.ui.main;
    this.ui.main.classList.toggle('expanded',this.expanded||native);
    this.ui.expand.textContent=native?'Exit full screen':this.expanded?'Exit expanded view':'Full screen';
    this.ui.expand.setAttribute('aria-pressed',String(this.expanded||native));
  }
}
