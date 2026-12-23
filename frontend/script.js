const canvas = document.querySelector('#calibration'), ctx = canvas.getContext('2d');
const status = document.querySelector('#status'), monitor = document.querySelector('#monitor');
const confidence = document.querySelector('#confidence'), confidenceValue = document.querySelector('#confidenceValue');
let preview = new Image(), screen = {width: 1, height: 1}, region = [0, 0, 1, 1], start = null;
const say = text => status.textContent = text;
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
function scaledRegion(){ const sx=canvas.width/screen.width, sy=canvas.height/screen.height; return region.map((v,i)=>v*(i%2?sy:sx)); }
function draw(){ if(!preview.complete) return; ctx.clearRect(0,0,canvas.width,canvas.height);ctx.drawImage(preview,0,0,canvas.width,canvas.height);const [l,t,r,b]=scaledRegion();ctx.fillStyle='rgba(41,121,255,.2)';ctx.fillRect(l,t,r-l,b-t);ctx.strokeStyle='#66a2ff';ctx.lineWidth=3;ctx.strokeRect(l,t,r-l,b-t); }
function point(event){const box=canvas.getBoundingClientRect();return [(event.clientX-box.left)*canvas.width/box.width,(event.clientY-box.top)*canvas.height/box.height];}
function updateRegion(from,to){const sx=screen.width/canvas.width,sy=screen.height/canvas.height;region=[Math.round(Math.min(from[0],to[0])*sx),Math.round(Math.min(from[1],to[1])*sy),Math.round(Math.max(from[0],to[0])*sx),Math.round(Math.max(from[1],to[1])*sy)];draw();}
canvas.addEventListener('pointerdown',e=>{start=point(e);canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointermove',e=>{if(start)updateRegion(start,point(e))});canvas.addEventListener('pointerup',e=>{if(start)updateRegion(start,point(e));start=null});
confidence.addEventListener('input',()=>confidenceValue.value=confidence.value);
async function json(url,options){const r=await fetch(url,options);const data=await r.json();if(!r.ok)throw Error(data.error||'Request failed');return data;}
async function refreshPreview(){say('Capturing display…');const data=await json('/api/preview',{method:'POST'});screen={width:data.width,height:data.height};region=data.crop_region;preview.onload=()=>{const width=Math.min(1000,screen.width),height=Math.round(width*screen.height/screen.width);canvas.width=width;canvas.height=height;draw();say('Drag a rectangle around the card area.');};preview.src='/api/preview-image?'+Date.now();}
async function load(){const data=await json('/api/config');monitor.innerHTML=data.monitors.map(m=>`<option value="${m.index}">Display ${m.index} — ${m.width}×${m.height}</option>`).join('');monitor.value=data.config.display_index;confidence.value=data.config.confidence;confidenceValue.value=confidence.value;region=data.config.crop_region;await refreshPreview();}
document.querySelector('#preview').onclick=refreshPreview;monitor.onchange=refreshPreview;
document.querySelector('#save').onclick=async()=>{try{const data=await json('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({display_index:+monitor.value,crop_region:region,confidence:+confidence.value})});region=data.config.crop_region;say('Saved. Live capture and detection are active.');}catch(e){say(e.message)}};
document.querySelector('#snapshot').onclick=async()=>{try{say('Saving snapshot…');const data=await json('/api/snapshots',{method:'POST'});say(`Saved ${data.filename} in snapshots.`);}catch(e){say('Could not save snapshot: '+e.message)}};
const suits=[['S','♠','black'],['H','♥','red'],['D','♦','red'],['C','♣','black']], ranks=['A','2','3','4','5','6','7','8','9','10','J','Q','K'];
let removed=JSON.parse(localStorage.getItem('feras-card-tracker-removed')||'{}'), previous={};
function buildDeck(){document.querySelector('#cards').innerHTML=suits.flatMap(([code,symbol,color])=>ranks.map(rank=>`<div class="card-pair">${[1,2].map(copy=>`<span class="playing-card ${color}" data-card="${rank}${code}" data-copy="${copy}" title="${rank}${symbol} — copy ${copy}">${rank}${symbol}</span>`).join('')}</div>`)).join('');}
function renderDeck(){const used={};document.querySelectorAll('.playing-card').forEach(card=>{const code=card.dataset.card;used[code]=(used[code]||0)+1;card.classList.toggle('detected',used[code]<=(removed[code]||0));});}
function updateDeck(cards){const counts={};cards.map(value=>String(value).toUpperCase().replace(/\s/g,'')).forEach(card=>counts[card]=(counts[card]||0)+1);Object.entries(counts).forEach(([code,count])=>{const added=Math.max(0,count-(previous[code]||0));if(added)removed[code]=Math.min(2,(removed[code]||0)+added);});previous=counts;localStorage.setItem('feras-card-tracker-removed',JSON.stringify(removed));renderDeck();}
async function poll(){try{const data=await json('/api/cards');updateDeck(data.cards);document.querySelector('#live').src='/api/live-view?'+Date.now();}catch(e){say('Detection error: '+e.message);}}
document.querySelector('#new-round').onclick=()=>{removed={};previous={};localStorage.removeItem('feras-card-tracker-removed');renderDeck();say('New round started.');};
buildDeck();renderDeck();load().catch(e=>say(e.message));setInterval(poll,2000);
