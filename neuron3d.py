"""3D neuron view for the Circuit Claim Auditor.

Takes the path rows that came back from the Relate queries and turns them into a small
Three.js scene: every neuron is drawn as a cell (soma + branching dendrites), every
structural hop as a synapse tube. The scene is only a picture of the query result:
layout is computed here, no numbers are invented. Dendrite shapes are decorative and are
generated from the neuron's name, they are NOT reconstructed morphology.
"""
import json
import math

THREE_URL = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"


def _layers(paths):
    layers = {}
    for p in paths:
        for i, n in enumerate(p["neurons"]):
            layers.setdefault(i, [])
            if n not in layers[i]:
                layers[i].append(n)
    return {i: sorted(v) for i, v in layers.items()}


def build_scene(paths, neurons, role_colors, removed=(), before_paths=None, src=None, dst=None):
    """paths: result rows to draw. before_paths: original rows, used to keep positions and to show removed neurons as ghosts."""
    layers = _layers(paths)
    n_layers = max(layers) + 1 if layers else 1
    shown = {n for p in paths for n in p["neurons"]}
    ghosts = set()
    for n in removed:
        for p in (before_paths or []):
            if n in p["neurons"]:
                i = min(max(p["neurons"].index(n), 1), max(n_layers - 2, 0)) if n_layers > 2 else 0
                if n not in layers.get(i, []):
                    layers.setdefault(i, []).append(n)
                    layers[i].sort()
                ghosts.add(n)
                break
    maxn = max((len(v) for v in layers.values()), default=1)
    dense = maxn > 6
    dy = 2.4 if not dense else max(1.15, 13.0 / maxn)
    height = (maxn - 1) * dy
    spacing = 5.2 if n_layers < 2 else max(5.2, min(15.0, 1.7 * height / (n_layers - 1)))
    zamp = 1.1 if not dense else 2.4
    nodes, pos = [], {}
    for i, ns in layers.items():
        n = len(ns)
        for j, name in enumerate(ns):
            x = (i - (n_layers - 1) / 2) * spacing
            y = -(j - (n - 1) / 2) * dy
            z = zamp * math.sin(j * 1.9 + i * 1.3)
            if name in pos:
                continue
            pos[name] = (x, y, z)
            if name in shown or name in ghosts:
                info = neurons.get(name, {})
                nodes.append({
                    "id": name, "p": [round(x, 3), round(y, 3), round(z, 3)],
                    "col": role_colors.get(info.get("role"), "#6B7280"),
                    "type": info.get("cell_type", ""), "desc": info.get("description", ""),
                    "ghost": name in ghosts and name not in shown,
                    "end": name in (src, dst),
                })
    edges, seen = [], set()
    for p in paths:
        for k in range(len(p["neurons"]) - 1):
            a, b = p["neurons"][k], p["neurons"][k + 1]
            kind, _, w = p["hops"][k].partition(" x")
            key = (a, b, kind)
            if key in seen:
                continue
            seen.add(key)
            edges.append({"a": a, "b": b, "kind": kind, "w": int(w or 1)})
    return {"nodes": nodes, "edges": edges, "dense": dense}


_TEMPLATE = r"""
<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
html,body{margin:0;height:100%;overflow:hidden;font-family:system-ui,-apple-system,Segoe UI,sans-serif}
#wrap{position:relative;width:100%;height:100%;border-radius:18px;overflow:hidden;border:3px solid #10231C;box-sizing:border-box;
 background:radial-gradient(circle at 30% 20%,#FFF6B8 0%,#C9F6E2 45%,#9ADFF5 100%)}
canvas{display:block;width:100%;height:100%;cursor:grab}
canvas:active{cursor:grabbing}
.pill{position:absolute;font-size:11.5px;font-weight:700;color:#10231C;background:rgba(255,255,255,.62);border-radius:999px;padding:4px 10px;pointer-events:none}
#legend{left:10px;top:10px}
#hint{left:10px;bottom:10px}
#tip{right:10px;bottom:10px;max-width:42%;display:none}
#spin{position:absolute;right:10px;top:10px;font-size:11.5px;font-weight:800;border:2px solid #10231C;border-radius:999px;background:#FFE066;color:#10231C;padding:3px 10px;cursor:pointer}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 3px 0 8px;vertical-align:-1px;border:1.5px solid #10231C}
#err{position:absolute;inset:0;display:none;align-items:center;justify-content:center;text-align:center;padding:30px;font-weight:700;color:#10231C}
</style></head><body>
<div id="wrap"><canvas id="c"></canvas>
<div class="pill" id="legend"><span class="dot" style="background:__SENS__;margin-left:0"></span>sensory<span class="dot" style="background:__INT__"></span>interneuron<span class="dot" style="background:__MOT__"></span>motor
 <span class="dot" style="background:#F77F00"></span>chemical synapse<span class="dot" style="background:#00A896"></span>gap junction</div>
<button id="spin">⟳ auto-rotate</button>
<div class="pill" id="hint">drag to rotate · scroll to zoom · moving dots show wiring direction, not activity</div>
<div class="pill" id="tip"></div>
<div id="err">The 3D view needs to load a graphics library from the internet. Switch to the flat map above.</div></div>
<script src="__THREE__"></script>
<script>
(function(){
if(typeof THREE==='undefined'){document.getElementById('err').style.display='flex';return;}
const DATA=__DATA__;
const wrap=document.getElementById('wrap'),canvas=document.getElementById('c'),tip=document.getElementById('tip');
const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
const scene=new THREE.Scene();
const camera=new THREE.PerspectiveCamera(42,1,.1,200);
scene.add(new THREE.HemisphereLight(0xffffff,0x9fd8c4,.95));
const sun=new THREE.DirectionalLight(0xffffff,1.1);sun.position.set(6,10,8);scene.add(sun);
const rim=new THREE.PointLight(0xfff0a0,.8,60);rim.position.set(-10,-4,6);scene.add(rim);

function rng(str){let h=1779033703^str.length;for(let i=0;i<str.length;i++){h=Math.imul(h^str.charCodeAt(i),3432918353);h=h<<13|h>>>19;}
 let a=h>>>0;return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;}}
function label(text,color,scale){const cv=document.createElement('canvas');const x=cv.getContext('2d');const f='800 64px system-ui,sans-serif';x.font=f;
 const w=Math.ceil(x.measureText(text).width)+40;cv.width=w;cv.height=128;
 x.font=f;x.textAlign='center';x.textBaseline='middle';x.lineWidth=14;x.strokeStyle='rgba(255,255,255,.95)';x.lineJoin='round';
 x.strokeText(text,w/2,64);x.fillStyle=color;x.fillText(text,w/2,64);
 const s=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(cv),depthTest:false,transparent:true}));s.scale.set(w/512*2.2*scale,.55*scale,1);s.renderOrder=10;return s;}

const nodes={},somas=[],pickables=[];
const many=DATA.nodes.length>12;const SC=DATA.dense?.7:1;
const root=new THREE.Group();scene.add(root);

function addDendrites(g,col,rand,r){
 const mat=new THREE.MeshStandardMaterial({color:col,roughness:.45,metalness:.05,emissive:col,emissiveIntensity:.12});
 const depth=many?2:3,prim=many?5:7;
 function branch(o,d,len,rad,lvl){
  const mid=o.clone().addScaledVector(d,len*.5).add(new THREE.Vector3(rand()-.5,rand()-.5,rand()-.5).multiplyScalar(len*.35));
  const end=o.clone().addScaledVector(d,len).add(new THREE.Vector3(rand()-.5,rand()-.5,rand()-.5).multiplyScalar(len*.3));
  const curve=new THREE.CatmullRomCurve3([o,mid,end]);
  g.add(new THREE.Mesh(new THREE.TubeGeometry(curve,8,rad,5,false),mat));
  const j=new THREE.Mesh(new THREE.SphereGeometry(rad*1.15,6,5),mat);j.position.copy(end);g.add(j);
  if(lvl<depth){const kids=2+(rand()>.6?1:0);
   for(let k=0;k<kids;k++){const nd=end.clone().sub(o).normalize().add(new THREE.Vector3(rand()-.5,rand()-.5,rand()-.5).multiplyScalar(1.3)).normalize();
    branch(end,nd,len*.62,rad*.68,lvl+1);}}
 }
 for(let i=0;i<prim;i++){
  const d=new THREE.Vector3(rand()*2-1,rand()*2-1,rand()*2-1).normalize();
  branch(d.clone().multiplyScalar(r*.85),d,(.55+rand()*.35)*SC,.062*SC,1);
 }
}
DATA.nodes.forEach(n=>{
 const rand=rng(n.id);const g=new THREE.Group();g.position.set(...n.p);
 const col=new THREE.Color(n.ghost?'#9AA5A0':n.col);
 const r=(n.end?.52:.42)*SC;
 const geo=n.ghost?new THREE.SphereGeometry(r,14,10):new THREE.SphereGeometry(r,48,32);const pa=geo.attributes.position;
 const ph=[rand()*6,rand()*6,rand()*6];
 for(let i=0;i<pa.count;i++){const x=pa.getX(i),y=pa.getY(i),z=pa.getZ(i);
  const k=1+.1*Math.sin(x*5+ph[0])*Math.cos(y*4+ph[1])+.07*Math.sin(z*6+ph[2]);pa.setXYZ(i,x*k,y*k,z*k);}
 let mat;
 if(n.ghost){mat=new THREE.MeshBasicMaterial({color:0xFF4F2E,wireframe:true,transparent:true,opacity:.55});}
 else{mat=new THREE.MeshPhysicalMaterial({color:col,roughness:.28,metalness:.05,clearcoat:1,clearcoatRoughness:.15,emissive:col,emissiveIntensity:.22});}
 const soma=new THREE.Mesh(geo,mat);soma.userData=n;g.add(soma);
 if(!n.ghost){
  const nuc=new THREE.Mesh(new THREE.SphereGeometry(r*.38,16,12),new THREE.MeshStandardMaterial({color:0xffffff,emissive:col,emissiveIntensity:.5,transparent:true,opacity:.75}));g.add(nuc);
  addDendrites(g,col,rand,r);pickables.push(soma);somas.push({soma,ph:ph[0]});
 }
 const lab=label(n.ghost?n.id+' ✕ removed':n.id,n.ghost?'#C62F12':'#10231C',(n.end?1.15:1)*(DATA.dense?.85:1));lab.position.set(0,r+.62*SC+.1,0);g.add(lab);
 root.add(g);nodes[n.id]={pos:new THREE.Vector3(...n.p),r:r};
});

const pulses=[];
DATA.edges.forEach((e,idx)=>{
 const A=nodes[e.a],B=nodes[e.b];if(!A||!B)return;
 const chem=e.kind==='CHEMICAL';const col=chem?0xF77F00:0x00A896;
 const dir=B.pos.clone().sub(A.pos);const len=dir.length();dir.normalize();
 const a=A.pos.clone().addScaledVector(dir,A.r+.05),b=B.pos.clone().addScaledVector(dir,-(B.r+.12));
 const side=new THREE.Vector3().crossVectors(dir,new THREE.Vector3(0,1,0));if(side.length()<.1)side.set(0,0,1);side.normalize();
 const bow=(chem?1:-1)*.12+((idx%3)-1)*.05;
 const mid=a.clone().add(b).multiplyScalar(.5).addScaledVector(side,bow*Math.min(len,5)*.5).add(new THREE.Vector3(0,.15*(chem?1:-1),0));
 const curve=new THREE.CatmullRomCurve3([a,mid,b]);
 const rad=Math.min(.06,.02+.008*Math.log2(e.w+1));
 const m=new THREE.MeshStandardMaterial({color:col,roughness:.35,emissive:col,emissiveIntensity:.12});
 root.add(new THREE.Mesh(new THREE.TubeGeometry(curve,28,rad,8,false),m));
 const tan=curve.getTangent(1).normalize();
 if(chem){const c=new THREE.Mesh(new THREE.ConeGeometry(rad*3,rad*7,12),m);c.position.copy(b);c.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),tan);root.add(c);}
 else{const t=new THREE.Mesh(new THREE.TorusGeometry(rad*3.2,rad*.9,8,16),m);t.position.copy(b);t.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),tan);root.add(t);}
 const np=e.w>20?2:1;
 for(let k=0;k<np;k++){const p=new THREE.Mesh(new THREE.SphereGeometry(rad*2.1,10,8),new THREE.MeshBasicMaterial({color:0xffffff}));root.add(p);
  const halo=new THREE.Mesh(new THREE.SphereGeometry(rad*4,10,8),new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:.35}));p.add(halo);
  pulses.push({m:p,curve,off:(idx*.17+k/np)%1,sp:.16+.05*((idx%3))});}
});

// framing
const box=new THREE.Box3();DATA.nodes.forEach(n=>box.expandByPoint(new THREE.Vector3(...n.p)));
const ctr=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3());
root.position.sub(ctr);
let th=0,ph_=1.38,auto=true,dist=Math.max((size.x+5)/1.4,(size.y+4.5)/.77,7);
const baseDist=dist;
function resize(){const w=wrap.clientWidth,h=wrap.clientHeight;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
window.addEventListener('resize',resize);resize();
function place(){camera.position.set(dist*Math.sin(ph_)*Math.sin(th),dist*Math.cos(ph_),dist*Math.sin(ph_)*Math.cos(th));camera.lookAt(0,0,0);}
let drag=false,lx=0,ly=0;
canvas.addEventListener('pointerdown',e=>{drag=true;lx=e.clientX;ly=e.clientY;auto=false;sp.textContent='⟳ auto-rotate';canvas.setPointerCapture(e.pointerId);});
canvas.addEventListener('pointerup',e=>{drag=false;});
canvas.addEventListener('pointermove',e=>{
 if(drag){th-=(e.clientX-lx)*.008;ph_=Math.min(Math.PI-.15,Math.max(.15,ph_-(e.clientY-ly)*.008));lx=e.clientX;ly=e.clientY;}
 const rc=canvas.getBoundingClientRect();mouse.x=((e.clientX-rc.left)/rc.width)*2-1;mouse.y=-((e.clientY-rc.top)/rc.height)*2+1;});
canvas.addEventListener('wheel',e=>{e.preventDefault();dist=Math.min(baseDist*2,Math.max(4,dist*(1+e.deltaY*.0012)));},{passive:false});
const sp=document.getElementById('spin');sp.onclick=()=>{auto=!auto;sp.textContent=auto?'⏸ pause':'⟳ auto-rotate';};sp.textContent='⏸ pause';
const ray=new THREE.Raycaster(),mouse=new THREE.Vector2(9,9);
function hover(){ray.setFromCamera(mouse,camera);const h=ray.intersectObjects(pickables,false)[0];
 if(h){const d=h.object.userData;tip.style.display='block';tip.textContent=d.id+' · '+(d.type||'')+(d.desc?' — '+d.desc:'');}else tip.style.display='none';}
let t0=performance.now();
function frame(now){
 const t=Math.max(0,(now-t0)/1000);
 if(auto&&!drag)th=.65*Math.sin(t*.35);
 place();
 somas.forEach(s=>{const k=1+.035*Math.sin(t*1.6+s.ph);s.soma.scale.set(k,k,k);});
 pulses.forEach(p=>{p.m.position.copy(p.curve.getPoint(((t*p.sp+p.off)%1+1)%1));});
 hover();renderer.render(scene,camera);
 if(!window.__still)requestAnimationFrame(frame);
}
window.__render=function(tt,theta,phi){window.__still=true;th=theta;ph_=phi;auto=false;frame(t0+tt*1000);};
requestAnimationFrame(frame);
})();
</script></body></html>
"""


def scene_html(scene, role_colors, three_url=THREE_URL):
    html = _TEMPLATE
    html = html.replace("__THREE__", three_url)
    html = html.replace("__SENS__", role_colors["sensory"]).replace("__INT__", role_colors["inter"]).replace("__MOT__", role_colors["motor"])
    html = html.replace("__DATA__", json.dumps(scene))
    return html
