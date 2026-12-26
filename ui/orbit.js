// Project a moving, rippled sphere and two families of particles onto the same
// canvas. Coordinates are in CSS pixels; the camera has a mild perspective.
export default function ({parentElement}) {
  const canvas = parentElement.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const tau = 2 * Math.PI;
  let w, h, r, cx, cy, dpr, raf, last = 0, time = 0, visible = true;
  let tx = 0, ty = 0, yaw = 0, pitch = 0, seed = 1751;
  const random = () => ((seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296);
  const dust = Array.from({length: 1550}, () => [random(), random(), random(), random()]);
  const specks = Array.from({length: 3200}, () => [random(), random() - .5, random(), random()]);
  const points = Array.from({length: 9400}, () => {
    const lon = random() * tau, y = random() * 2 - 1, ring = Math.sqrt(1 - y*y);
    return [lon, ring, y, random()];
  });

  function glow(x, y, radius, color) {
    const g = ctx.createRadialGradient(x,y,0,x,y,radius);
    g.addColorStop(0, color);
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.fillRect(x-radius, y-radius, radius*2, radius*2);
  }
  function star(x, y, size, color) {
    glow(x,y,size*6,color+'82');
    ctx.fillStyle = '#e5f5ff';
    ctx.beginPath();
    ctx.arc(x,y,size,0,tau);
    ctx.fill();
  }

  function space(t) {
    glow(cx-r*.65,cy,r*3.9,'#5044d037');
    glow(cx+r*.72,cy,r*3.2,'#206fba2d');
    for (const [a,b,c,d] of dust) {
      const x = a*w, y = b*h;
      ctx.globalAlpha = (.24+.68*d)*Math.sin(Math.PI*b)*(.8+.2*Math.cos(a*72+t));
      ctx.fillStyle = c < .6 ? '#9bb0f1' : '#bab4ff';
      ctx.fillRect(x,y,.4+c*c*1.2,.4+c*c*1.2);
    }
    ctx.globalAlpha=1;
  }

  function stream(x, strand, t) {
    const u=(x-cx)/Math.max(w,780);
    const phase = 11*u + strand*2.5 + .36*Math.sin(t*.53);
    return cy + r*(.14 + .49*Math.sin(phase)*Math.cos(4*u+t*.22) +
      strand*(.48+Math.sin(17*u+.22*t)) + .22*Math.sin(25*u-t*.32+strand));
  }
  function waves(t) {
    const grad=ctx.createLinearGradient(0,0,w,0);
    ['#8765e4','#b09bfd','#7e7eff','#5bc6ff','#a19aff'].forEach((c,i)=>grad.addColorStop(i/4,c));
    ctx.strokeStyle = grad;
    ctx.lineWidth=.65;
    for(let i=0;i<54;i++) {
      const strand=i/53-.5;
      ctx.globalAlpha=.06+.16*Math.pow(Math.cos(strand*5),6);
      ctx.beginPath();
      for(let x=0;x<=w+4;x+=4) ctx.lineTo(x,stream(x,strand,t));
      ctx.stroke();
    }
    ctx.fillStyle=grad;
    for (const [a,b,c,d] of specks) {
      const x=(a+t*.005)%1*w;
      const y=stream(x,b,t)+(c-.5)*r*(.08+.45*d);
      const s=.4+1.2*d*d;
      ctx.globalAlpha=.14+.62*c;
      ctx.fillRect(x,y,s,s);
    }
    ctx.globalAlpha=1;
  }

  function globe(t) {
    ctx.save();
    ctx.translate(cx,cy);
    ctx.rotate(-.37 + .1*yaw);
    const spin=t*.145+yaw*.6, tilt=.34*Math.sin(.46*t)+pitch*.57;
    const ct=Math.cos(tilt), st=Math.sin(tilt);
    const colors=ctx.createLinearGradient(-r,-r,r,.6*r);
    ['#67c2ff','#7df1ff','#b4b2ff','#9b7aff','#ea92ff'].forEach((c,i)=>colors.addColorStop(i/4,c));
    function project(lon, ring, y, offset) {
      const x = ring*Math.cos(lon+spin), z = ring*Math.sin(lon+spin);
      const v = y*ct - z*st, depth = y*st + z*ct;
      const ripple = Math.sin(3*lon+6*y+t*.6)*ring + .6*Math.cos(7*x+4*depth+t*.35);
      const scale = r*(.94+.051*ripple+offset)/(1-.095*depth);
      return [x*scale, v*scale, depth];
    }
    glow(0,0,r*1.55,'#5349ff8f');
    ctx.globalCompositeOperation='source-over';
    const base=ctx.createRadialGradient(-.22*r,-.19*r,.1*r,0,0,r);
    base.addColorStop(0,'#100f3299');
    base.addColorStop(.65,'#211955ee');
    base.addColorStop(.92,'#4841bd8a');
    base.addColorStop(1,'#5b58ff00');
    ctx.fillStyle=base;
    ctx.fillRect(-r,-r,r*2,r*2);
    ctx.globalCompositeOperation='lighter';
    glow(-r*.65,-r*.27,r*.72,'#168aaf70');
    glow(r*.47,r*.41,r*.81,'#8c39d778');
    ctx.strokeStyle=colors;
    ctx.lineWidth=.68;
    // Continuous strands over the deformed globe. The turns fold around its back.
    for(let j=1;j<88;j++){
      let phi=(j/88-.5)*Math.PI;
      ctx.beginPath();
      for(let i=0;i<=124;i++){
        const u=tau*i/124;
        const a=phi+Math.cos(phi)*(.34*Math.sin(2*u+t*.44+phi*3)+.16*Math.cos(3*u-phi+t*.28));
        const [x,y]=project(u,Math.cos(a),Math.sin(a),0);
        ctx.lineTo(x,y);
      }
      ctx.globalAlpha=.083+.14*Math.pow(Math.cos(phi*5+t*.3),6);
      ctx.stroke();
    }
    ctx.fillStyle=colors;
    for(const [a,b,c,d] of points) {
      const [x,y,z]=project(a,b,c,.075*(d-.5));
      ctx.globalAlpha=(.16+.65*d)*(.76+.22*z);
      const size = (.38+d*d*1.18)*Math.min(1,r/92);
      ctx.fillRect(x,y,size,size);
    }
    ctx.globalAlpha=1;
    ctx.restore();
  }

  function orbit(t, direction, front) {
    const tilt=direction*.34 + .06*Math.sin(.29*t)+.08*pitch;
    const major=r*(direction===1?1.53:1.91), minor=r*(direction===1?.47:.36);
    ctx.save(); ctx.translate(cx,cy); ctx.rotate(tilt);
    const a=front ? 0 : Math.PI;
    ctx.beginPath();
    ctx.ellipse(0,0,major,minor,0,a,a+Math.PI);
    ctx.lineWidth=.8;
    ctx.strokeStyle=front?'#a1bcff88':'#887aff62';
    ctx.stroke();
    for(let i=0;i<3;i++) {
      const angle=direction*t*.17+i*tau/3+(direction===1?.5:2.9);
      if ((Math.sin(angle)>=0)===front)
        star(major*Math.cos(angle),minor*Math.sin(angle),i===0?2.8:1.75,direction===1?'#9ee9ff':'#d2abff');
    }
    ctx.restore();
  }
  function paint() {
    ctx.clearRect(0,0,w,h);
    ctx.globalCompositeOperation='lighter';
    space(time);
    waves(time);
    for(const d of [-1,1]) orbit(time,d,false);
    globe(time);
    for(const d of [-1,1]) orbit(time,d,true);
  }
  function animate(now) {
    if(now-last>=40) {
      time+=Math.min(.08,(now-last)/1000);
      last=now;
      yaw+=(tx-yaw)*.09;
      pitch+=(ty-pitch)*.09;
      paint();
    }
    raf=requestAnimationFrame(animate);
  }
  function schedule() {
    cancelAnimationFrame(raf);
    if(!motion.matches && visible && !document.hidden) raf=requestAnimationFrame(animate);
  }
  const resize=new ResizeObserver(()=>{
    w=canvas.clientWidth; h=canvas.clientHeight;
    if(!w || !h) return;
    dpr=Math.min(devicePixelRatio || 1,1.8);
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);
    cx=w/2;cy=h*.51;r=Math.min(h*.383,w*.20);
    paint();
    schedule();
  });
  const observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;schedule();});
  observer.observe(canvas);
  resize.observe(canvas);
  canvas.onpointermove=e=>{tx=e.offsetX/w*2-1;ty=e.offsetY/h*2-1;};
  canvas.onpointerleave=()=>{tx=0;ty=0;};
  motion.addEventListener('change',schedule);
  document.addEventListener('visibilitychange',schedule);
  return ()=>{
    cancelAnimationFrame(raf);
    resize.disconnect();observer.disconnect();
    motion.removeEventListener('change',schedule);
    document.removeEventListener('visibilitychange',schedule);
    canvas.onpointermove=canvas.onpointerleave=null;
  };
}
