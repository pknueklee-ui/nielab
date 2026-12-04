// 인물 사진(img[data-face]) 원형 틀 맞추기: 얼굴 면적(머리털 끝~턱 끝, 양 볼)이 원 지름의 폭 64.5%·높이 81%, 원 가운데.
// 얼굴 면적은 tools/faces.py(GitHub Actions, 매시간)가 YuNet 얼굴 검출·랜드마크와 배경 분리로 계산해 faces.json에 둔다(키: 사진 data URI의 끝 24자).
// faces.json에 없는 사진(막 들어온 사진)은 배경색과 다른 영역에서 머리 끝·머리 폭을 찾아 머리 폭=지름 57%, 꼭대기=위 10%로 근사한다.
// 사진마다 한 번만 처리한다(load 대기 중 여러 번 예약되면 자른 사진을 다시 잘라 얼굴이 작아졌다).
// 위아래 검은 띠(폰 캡처)는 먼저 걷고, 사진이 모자라는 아래쪽은 맨 아랫줄을 늘여 채운다. 근사 방식은 배경이 단색이 아니면 손대지 않는다.
(()=>{
const HW=.57,TOP=.10,O=240;let FACES=null;
const fit=img=>{if(img._face)return;img._face=1;const go=()=>{img.removeAttribute('data-face');const W=img.naturalWidth,H=img.naturalHeight;if(!W)return;
  const n=100,m=Math.max(1,Math.round(H*n/W)),k=W/n,q=document.createElement('canvas');q.width=n;q.height=m;const x=q.getContext('2d');x.drawImage(img,0,0,n,m);
  let d;try{d=x.getImageData(0,0,n,m).data}catch(e){return}
  const px=(c,r)=>{const i=(r*n+c)*4;return[d[i],d[i+1],d[i+2]]};
  const bar=r=>{let s=0,s2=0;for(let c=0;c<n;c++){const v=px(c,r),g=(v[0]+v[1]+v[2])/3;s+=g;s2+=g*g}const mu=s/n;return mu<40&&Math.sqrt(Math.max(0,s2/n-mu*mu))<20};
  let t=0,b=m;while(t<m-1&&bar(t))t++;while(b>t+1&&bar(b-1))b--;
  const hh=b-t,bd=[];for(let c=0;c<n;c++)for(const r of[t,t+1])bd.push(px(c,r));for(let r=t;r<t+hh/2;r++)for(const c of[0,1,n-2,n-1])bd.push(px(c,r));
  const med=a=>{a=a.slice().sort((p,q)=>p-q);return a[a.length>>1]},bg=[0,1,2].map(j=>med(bd.map(v=>v[j])));
  const draw=(X,Y,S)=>{const f=O/S,sy=t*k,sh=(b-t)*k,dx=-X*f,dy=(sy-Y)*f,dw=W*f,dh=sh*f,c=document.createElement('canvas');c.width=c.height=O;const g=c.getContext('2d');
    g.fillStyle=`rgb(${bg})`;g.fillRect(0,0,O,O);g.drawImage(img,0,sy,W,sh,dx,dy,dw,dh);
    if(dy+dh<O)g.drawImage(img,0,sy+sh-1,W,1,dx,dy+dh,dw,O-dy-dh);
    img.src=c.toDataURL('image/jpeg',.9)};
  const fb=(FACES||{})[img.src.slice(-24)];if(fb)return draw(fb.x*W,fb.y*H,fb.s*W);
  const dist=v=>Math.hypot(v[0]-bg[0],v[1]-bg[1],v[2]-bg[2]),dv=bd.map(dist);
  if(med(dv)>18||dv.filter(v=>v<45).length<.7*dv.length)return;
  const fg=(c,r)=>dist(px(c,r))>45,cnt=[];for(let r=t;r<b;r++){let s=0;for(let c=0;c<n;c++)s+=fg(c,r);cnt.push(s)}
  const y0=cnt.findIndex(v=>v>6);if(y0<0)return;
  const hw0=Math.max(cnt[Math.min(hh-1,y0+Math.floor(.08*hh))],10),band=cnt.slice(y0+Math.floor(.2*hw0),y0+Math.floor(.6*hw0)+1),hw=band.length?med(band):hw0;
  let cs=0,cw=0;for(let r=y0+Math.floor(.2*hw);r<=Math.min(hh-1,y0+Math.floor(.6*hw));r++)for(let c=0;c<n;c++)if(fg(c,r+t)){cs+=c;cw++}
  const cx=cw?cs/cw:n/2,S=hw/HW*k;draw(cx*k-S/2,(y0+t)*k-TOP*S,S)};img.complete&&img.naturalWidth?go():img.addEventListener('load',go,{once:true})};
const scan=()=>{if(FACES)document.querySelectorAll('img[data-face]').forEach(fit)};
new MutationObserver(scan).observe(document.documentElement,{childList:true,subtree:true});
fetch('faces.json',{cache:'no-cache'}).then(r=>r.json()).catch(()=>({})).then(j=>{FACES=j||{};scan()});
})();
