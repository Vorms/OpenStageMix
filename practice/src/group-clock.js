// SPDX-License-Identifier: Apache-2.0
// All wire times in monotonic milliseconds. Offset = server minus client.
export function sample(t0,t1,t2,t3) {
  const rtt=(t3-t0)-(t2-t1);
  if(![t0,t1,t2,t3].every(Number.isFinite)||t2<t1||t3<t0||rtt<0||rtt>200)
    throw new Error('Bad clock sample');
  return {at:t3,rtt,offset:((t1-t0)+(t2-t3))/2};
}

export function estimate(samples,now) {
  const best=samples.filter(s=>now>=s.at && now-s.at<=3000)
    .sort((a,b)=>a.rtt-b.rtt).slice(0,3);
  if(best.length<3)throw new Error('Clock estimate expired');
  const {offset,rtt}=best[0];
  // Include dispersion and a conservative allowance for a 48 kHz render quantum.
  const uncertainty=Math.max(...best.map(s=>Math.abs(s.offset-offset)+s.rtt/2))+4;
  if(!Number.isFinite(uncertainty)||uncertainty>20)throw new Error('Clock uncertainty too high');
  return {offset,rtt,uncertainty};
}

export function deadline(samples,target,now,audio) {
  const clock=estimate(samples,now);
  const remaining=target-clock.offset-now;
  if(!Number.isFinite(remaining)||remaining<1100+clock.uncertainty||remaining>2600)
    throw new Error('Late or invalid deadline');
  return {...clock,when:audio+remaining/1000};
}

// A suspended or stalling render clock invalidates an otherwise good network estimate.
// Evaluate rolling observations, never fire a source from a timer.
export function stableMapping(points) {
  if(points.length<5 || points.at(-1).at-points[0].at<600)return false;
  const first=points[0],last=points.at(-1);
  const slope=(last.audio-first.audio)*1000/(last.at-first.at);
  return Math.abs(slope-1)<=0.02 && mappingRange(points)<=15;
}

export function mappingRange(points) {
  const offsets=points.map(p=>p.at-1000*p.audio);
  return Math.max(...offsets)-Math.min(...offsets);
}

export function projectionValid(plan,wall,audio) {
  return Math.abs(wall+plan.offset+(plan.when-audio)*1000-plan.target)<=18;
}
