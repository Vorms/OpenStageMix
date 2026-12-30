// SPDX-License-Identifier: Apache-2.0
import {SCORE_MAP} from './score-map.js';
import {NOTES,CLEF} from './score-notation.js';

/** Fit notation horizontally to the actual viewport; zoom scales the
 * musical symbols and minimum spacing, not the width of the sheet. */
export function layoutForNote(note,zoom,width=720,height=300){
  width=Math.max(1,Math.floor(width));
  const scale=zoom/100;
  const left=64*scale,right=14*scale,rowHeight=130*scale;
  const columns=Math.max(1,Math.min(NOTES.length,Math.floor((width-left-right)/(78*scale))));
  const total=Math.ceil(NOTES.length/columns);
  const count=Math.max(1,Math.min(total,Math.floor(height/rowHeight)));
  const start=Math.min(Math.floor(Math.floor(note/columns)/count)*count,total-count);
  return {start,count,total,columns,width,scale,left,right,rowHeight,height:count*rowHeight};
}
export function cueIndex(cue){return SCORE_MAP.cues.indexOf(cue);}
export function groupContains(group,cue){
  const row=Math.floor(cueIndex(cue)/group.columns);
  return row>=group.start&&row<group.start+group.count;
}
function cell(group,index){
  const {width,left,right,columns,rowHeight,start}=group;
  const step=Math.max(1,width-left-right)/columns;
  return {x:left+(index%columns+0.5)*step,y:(Math.floor(index/columns)-start)*rowHeight,step};
}
export function groupRect(group,cue){
  if(!groupContains(group,cue))return null;
  const {x,y,step}=cell(group,cueIndex(cue));
  const {width,height,scale}=group;
  const half=Math.min(step*0.48,25*scale);
  return [(x-half)/width,(y+15*scale)/height,2*half/width,95*scale/height];
}
export function cueAtGroupPoint(group,x,y){
  return SCORE_MAP.cues.find(cue=>{
    const rect=groupRect(group,cue);
    if(!rect)return false;
    const [left,top,w,h]=rect;
    return x>=left&&x<left+w&&y>=top&&y<top+h;
  })??null;
}

/** Lightweight vector engraving, no external renderer or audio dependency.
 * One image is rendered only when layout or visible system range changes. */
export function groupAsset(group){
  const {width,height,scale:s,start,count,columns}=group;
  const line=(x1,y1,x2,y2,w=0.9*s)=>`<path d="M${x1} ${y1} L${x2} ${y2}" stroke-width="${w}"/>`;
  let svg=`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="100%" height="100%" fill="white"/><g stroke="black" fill="none">`;
  for(let row=start;row<start+count;row++){
    const y=(row-start)*group.rowHeight, bottom=y+78*s;
    for(let i=0;i<5;i++)svg+=line(6*s,bottom-i*8*s,width-6*s,bottom-i*8*s);
    svg+=`<image x="${6*s}" y="${bottom-40*s}" width="${23*s}" height="${48*s}" xlink:href="${CLEF}"/>`;
    svg+=`<text x="${36*s}" y="${bottom-26*s}" fill="black" stroke="none" font-size="${18*s}" font-family="sans-serif">#</text>`;
    const end=Math.min(NOTES.length,(row+1)*columns);
    for(let index=row*columns;index<end;index++){
      const [pitch,half]=NOTES[index], {x}=cell(group,index), ny=bottom-pitch*4*s, rx=(half?5:6)*s;
      svg+=`<ellipse cx="${x}" cy="${ny}" rx="${rx}" ry="${3*s}" stroke-width="${1.4*s}"/>`;
      if(half)svg+=pitch>=4?line(x-rx,ny,x-rx,ny+24*s,1*s):line(x+rx,ny,x+rx,ny-24*s,1*s);
    }
    svg+=line(width-6*s,bottom,width-6*s,bottom-32*s);
  }
  return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg+'</g></svg>');
}
