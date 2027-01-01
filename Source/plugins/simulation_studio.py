"""Physics simulations and 3D models, written by a coding model in Ollama on this PC and shown in Firefox.

The model only writes the part that differs: the bodies, the physics and the sliders. The page around it (studio_shell.html) has
the camera, light, buttons, telemetry and measurements, so those always work. The page reports its own mistakes, and then the
model gets them back to repair. What it writes runs in a sealed page: no way to Jarvis, to files or to the internet except Three.js.
"""
import asyncio
import contextlib
import json
import os
import re
import secrets
import time
import aiohttp
import activity
import brains
import registry
import team
import places
from config import MODEL,ORIGIN,URL,VISION,env,INTERFACE
from registry import jarvis_tool,schema,choice

FOLDER = places.DATA/'generated_studio'
FILES = {'simulation':'jarvis_simulation.html','3d_model':'jarvis_3d_bench.html'}
NAMES = {'simulation':'simulation','3d_model':'3D model','blender':'Blender model'}
SAID = dict(type='string',minLength=2,maxLength=1500)
MORE = {'blender':'jarvis_blender.html'}      # pages of other plugins, shown in the same way
host = None              # the session of the open page, for telling when it is done
job = None               # dict(kind, task, begun, letters)
seen = {}                # kind -> the last sign of life of its page: dict(when, key, ok, error, front)
last = None              # the kind that was made or changed last
START,END = '/*STUDIO-CODE-START*/','/*STUDIO-CODE-END*/'

class Trouble(RuntimeError):
    """A sentence for the user."""

CODER = 'qwen2.5-coder:14b'
chosen = ''              # the model for this job. Only the studio uses it: talking stays with the brain of Jarvis

def wanted():
    """The coding models, the best first. STUDIO_CODER in .env goes before STUDIO_MODEL, the one of Studio-Setup.cmd."""
    return env('STUDIO_CODER','').strip() or CODER,env('STUDIO_MODEL','').strip() or 'devstral:24b'

def pick(names):
    """The first coding model that is on this PC, else the usual model, else ''."""
    return next((n for n in (*wanted(),MODEL) if brains.has(n,names)),'')

def model():
    return chosen or wanted()[0]

def note(what,ms=None):
    activity.event('studio',what,ms)          # never what was asked for

# ---- what the model is told ----

API = '''You write JavaScript for a page that already has a renderer, camera, orbit controls, studio lighting, floor, sliders, buttons and a readout.
Write exactly one call studio({...}) and helper code above it. Reply with one ```js block and nothing else.

studio({
  title: 'Short name',
  controls: [                                  // sliders the user sees; P.key holds the value now
    {key:'gravity', label:'Gravity', min:0, max:25, step:0.1, value:9.81, unit:'m/s²'},
    {key:'width', label:'Width', min:40, max:200, step:1, value:80, unit:'mm', rebuild:true},   // rebuild:true calls build again
    {key:'color', label:'Body color', type:'color', value:'#3b82f6', rebuild:true}
  ],
  build(group, P) { },        // make the meshes and group.add(...) them. Called at the start, at reset and after a rebuild slider
  reset(P) { },               // set the physics state to its start
  step(dt, P, t) { },         // physics, fixed dt = 1/240 s. Leave it out when nothing moves by itself
  update(P, t) { },           // every frame: put meshes where the state is, set angles of moving parts from P
  telemetry(P, t) { return {'Speed': v.toFixed(2)+' m/s'} },       // live numbers
  views: {Close:[1,0.4,0.6]}  // optional extra camera directions
})

Rules:
- THREE is a global. Do not import, export, fetch, load textures, make a renderer, a scene, a camera, lights or HTML.
- Y is up. Keep state and mesh references in variables above studio({...}), and assign them in build and reset.
- Use THREE.MeshStandardMaterial or MeshPhysicalMaterial with sensible metalness and roughness. Make new geometry and materials in build.
- A color control is a string such as '#3b82f6'. Numbers from sliders are numbers.
- Put a part that turns in a THREE.Group whose origin is at the hinge, and rotate that group.
- Write complete code. No placeholders.'''

KIND = {
'simulation':'''This is a physics simulation. Use the real equations in SI units (meters, kilograms, seconds, radians) and integrate them in step() with a stable
method: semi-implicit Euler or RK4. Give 3 to 8 sliders for the quantities that matter, and at least 4 telemetry values, with energy when it applies.

Example of the form:
```js
let angle, speed, arm, bob
studio({
  title:'Pendulum',
  controls:[{key:'length',label:'Length',min:0.3,max:3,step:0.05,value:1.2,unit:'m',rebuild:true},{key:'gravity',label:'Gravity',min:0,max:25,step:0.1,value:9.81,unit:'m/s²'},{key:'damping',label:'Damping',min:0,max:1,step:0.01,value:0.05,unit:'1/s'},{key:'start',label:'Start angle',min:-170,max:170,step:1,value:50,unit:'°'}],
  build(group,P){
    arm=new THREE.Group();group.add(arm)
    const rod=new THREE.Mesh(new THREE.CylinderGeometry(0.012,0.012,P.length,16),new THREE.MeshStandardMaterial({color:'#c9d1d9',metalness:0.9,roughness:0.25}))
    rod.position.y=-P.length/2;arm.add(rod)
    bob=new THREE.Mesh(new THREE.SphereGeometry(0.09,48,32),new THREE.MeshStandardMaterial({color:'#f59e0b',metalness:0.6,roughness:0.3}))
    bob.position.y=-P.length;arm.add(bob)
  },
  reset(P){angle=P.start*Math.PI/180;speed=0},
  step(dt,P){speed+=(-P.gravity/P.length*Math.sin(angle)-P.damping*speed)*dt;angle+=speed*dt},
  update(P){arm.rotation.z=angle},
  telemetry(P){const v=speed*P.length;return {'Angle':(angle*180/Math.PI).toFixed(1)+' °','Speed':v.toFixed(2)+' m/s','Energy':(0.5*v*v+P.gravity*P.length*(1-Math.cos(angle))).toFixed(3)+' J/kg','Small-swing period':(2*Math.PI*Math.sqrt(P.length/Math.max(P.gravity,1e-6))).toFixed(2)+' s'}}
})
```''',
'3d_model':'''This is a 3D model of a real object, as detailed as a product photo. One unit is one millimeter. Use the real dimensions of the object.

How to build it:
- First think of the sub-assemblies it has (for a thing: housing, glass, lenses, buttons, ports, hinges, feet, screws. For a figure: torso, head, face, arms, hands, legs, feet, clothing, hair), then make each one from several parts. Aim for 15 to 40 parts.
- Never use THREE.BoxGeometry. Real things have rounded edges: use the KIT below, or THREE.Shape with .absarc() and .quadraticCurveTo() and THREE.ExtrudeGeometry with bevelEnabled:true and bevelSegments:8 or more.
- Curved silhouettes (car bodies, mice, bottles, handles) come from KIT.outline or KIT.turned, living shapes from KIT.body, KIT.limb and KIT.ball. Never from stacked blocks.
- Y is up. The object faces +Z: width is X, height is Y, depth is Z. Its back is at -Z. A phone or a screen stands upright. Vehicles face +X, with their width along Z, and get facing:'x' in studio({...}).
- Center it around X=0 and Z=0 and let it stand on Y=0. The page puts the lowest point exactly on the floor, so do not move the group yourself.
- The page adds Width, Height and Length sliders and a Color control by itself when you leave them out. Figures, animals and vehicles need none of these three, only a color control for the main color (key 'color') and what really moves.
- The first color control is the main color: a clear, visible one, never #000000. Only the main body uses it. Eyes, tires, glass, metal, skin, hair and every layer of clothing get their own fixed colors, so they stay different when the main color changes.
- Let parts overlap by 0.2 to 1 mm where they are joined. Let details stand out or lie deeper by at least 0.2 mm, never at exactly the same depth as the surface.
- Every part is a closed solid with thickness, so it can be saved as STL. No planes, no open tubes, no wire lines. Weapons are solid display props without a working mechanism, chamber or bore.
- Use MeshPhysicalMaterial through the KIT materials, and at least 3 different ones.
- Give sliders for the important dimensions (rebuild:true), one slider for each thing that really moves, and color controls for the main materials. Do not invent movement that the real object does not have. Place everything from P, so it still fits when a slider changes.

KIT is a global with finished, beveled parts. Every part is centered on its own middle.
KIT.slab(w,h,d,corner,bevel,mat)      rounded plate in X and Y, d thick in Z: housings, glass, buttons, screens
KIT.disc(radius,d,bevel,mat)          round plate facing Z: lenses, knobs, screws, feet
KIT.ring(outer,inner,d,bevel,mat)     ring facing Z: lens rings, washers, bezels, tires
KIT.shape(w,h,corner)                 rounded outline (a THREE.Shape) for KIT.plate
KIT.outline([[x,y],...])              smooth closed curve through these points (a THREE.Shape)
KIT.cut(shape,x,y,w,h,corner)         rounded window in a shape. KIT.drill(shape,x,y,radius) round hole in a shape
KIT.arch(shape,x,y,radius)            the shape with a wheel arch cut out of its lower edge (use what it returns)
KIT.plate(shape,d,bevel,mat)          any shape as a beveled solid, d thick in Z
KIT.turned([[radius,y],...],mat)      turned around Y: bottles, wheels, cups, knobs. Start and end with radius 0
KIT.pipe([[x,y,z],...],radius,mat)    round bar along a smooth curve: handles, cables, legs
KIT.metal(color) KIT.paint(color) KIT.glass(color) KIT.plastic(color) KIT.rubber(color) KIT.glow(color)     materials for things
KIT.skin(color) KIT.cloth(color) KIT.gloss(color)     matte skin, fur and soft plastic. Clothes. Shiny claws, noses, teeth
KIT.ball(rx,ry,rz,mat)                smooth egg or ball: heads, cheeks, noses, paws, pads, canopies
KIT.body([[x,y,z,rx,ry,rz],...],mat)  balls that flow together without seams, like clay: torsos, heads with a snout, hips, shoulders, hair
KIT.limb([[x,y,z],...],[r1,r2,...],mat)  curved bar that gets thicker or thinner, round ends: arms, legs, tails, ears, horns, claws, hair spikes, branches
KIT.eye(radius,color,tall)            whole eye with white, iris, pupil and light spots, looking to +Z
KIT.wheel(radius,width,rimColor,spokes)  whole standing wheel, axle along Z
KIT.car({...})                        a whole finished car with four wheels. Always use this for cars, never build a car body yourself
KIT.both(s=>{})                       runs twice, with s=1 and s=-1, for left and right
KIT.put(parent,part,x,y,z,rx,ry,rz)   adds a part or group at a place, turned by degrees, and returns it
KIT.row(n,gap,(offset,i)=>{})         n places in a row around 0. KIT.around(n,radius,(x,y,degrees,i)=>{}) n places on a circle
A disc that must face down or up gets rx 90, one that must face the side gets ry 90.

Example of the form:
```js
let lid
studio({
  title:'Hinged box',
  controls:[{key:'width',label:'Width',min:60,max:200,step:1,value:90,unit:'mm',rebuild:true},{key:'height',label:'Height',min:20,max:100,step:1,value:35,unit:'mm',rebuild:true},{key:'depth',label:'Depth',min:40,max:150,step:1,value:60,unit:'mm',rebuild:true},{key:'open',label:'Lid',min:0,max:110,step:1,value:35,unit:'°'},{key:'body',label:'Body color',type:'color',value:'#2563eb',rebuild:true},{key:'metal',label:'Metal color',type:'color',value:'#cbd5e1',rebuild:true}],
  build(group,P){
    const w=P.width,h=P.height,d=P.depth,paint=KIT.paint(P.body),steel=KIT.metal(P.metal),felt=KIT.rubber('#1f2937'),foot=KIT.rubber('#111827')
    // Shell: a rounded ring standing on a floor, both lying flat, so they are turned by 90 degrees
    const wall=KIT.cut(KIT.shape(w,d,8),0,0,w-5,d-5,5.5)
    KIT.put(group,KIT.plate(wall,h,1,paint),0,h/2,0,90)
    KIT.put(group,KIT.slab(w-3,d-3,3,7,0.6,paint),0,1.6,0,90)
    KIT.put(group,KIT.slab(w-6,d-6,1.2,5,0.4,felt),0,3.4,0,90)
    // Four feet, each with a screw
    for(const x of [-1,1])for(const z of [-1,1]){
      KIT.put(group,KIT.disc(4,2.4,0.7,foot),x*(w/2-9),-0.8,z*(d/2-9),90)
      KIT.put(group,KIT.disc(1.6,0.8,0.3,steel),x*(w/2-9),-2.1,z*(d/2-9),90)
    }
    // The hinge sits at the back edge. The lid is a group with its origin there
    lid=KIT.put(group,new THREE.Group(),0,h+1.6,-d/2)
    KIT.put(lid,KIT.slab(w,d,3.2,8,1.2,steel),0,0.4,d/2,90)
    KIT.put(lid,KIT.slab(w-16,d-16,0.8,5,0.3,paint),0,2.2,d/2,90)
    KIT.row(5,w/6,(x,i)=>KIT.put(i%2?group:lid,KIT.disc(2.4,w/6-0.6,0.5,steel),x,i%2?h+1.6:0,i%2?-d/2-1:-1,0,90))
    // Clasp on the front
    KIT.put(lid,KIT.slab(16,9,2,3,0.6,steel),0,-2.6,d+0.6)
    KIT.put(group,KIT.ring(3,1.6,1.8,0.4,steel),0,h-8,d/2+0.8)
  },
  update(P){lid.rotation.x=-P.open*Math.PI/180}
})
```'''}

# A second example, for how much detail is wanted. Only for new models.
DETAIL = '''Second example, for the amount of detail:
```js
let front,rear
studio({
  title:'Smartphone',
  controls:[{key:'width',label:'Width',min:60,max:85,step:0.5,value:71.5,unit:'mm',rebuild:true},{key:'height',label:'Height',min:120,max:175,step:0.5,value:149.6,unit:'mm',rebuild:true},{key:'thick',label:'Thickness',min:6,max:12,step:0.1,value:8.2,unit:'mm',rebuild:true},{key:'apart',label:'Taken apart',min:0,max:40,step:1,value:0,unit:'mm'},{key:'frame',label:'Frame color',type:'color',value:'#b8b2a7',rebuild:true},{key:'back',label:'Back color',type:'color',value:'#4b5563',rebuild:true}],
  build(group,P){
    const w=P.width,h=P.height,t=P.thick,r=w*0.17,metal=KIT.metal(P.frame),back=KIT.paint(P.back),black=KIT.glass('#05070a'),dark=KIT.rubber('#0b0d10')
    // Frame: a real metal ring with the core inside
    const rim=KIT.cut(KIT.shape(w,h,r),0,0,w-4,h-4,r-2)
    KIT.put(group,KIT.plate(rim,t,1.6,metal),0,0,0)
    KIT.put(group,KIT.slab(w-3,h-3,t-2.4,r-1.5,0.3,dark),0,0,0)
    // Front: glass a little deeper than the frame, the lit screen, island and camera
    front=KIT.put(group,new THREE.Group(),0,0,t/2)
    KIT.put(front,KIT.slab(w-3.4,h-3.4,1.4,r-1.7,0.4,black),0,0,-0.85)
    KIT.put(front,KIT.slab(w-6.5,h-6.5,0.4,r-3.2,0.1,KIT.glow('#1e3a8a')),0,0,-0.2)
    KIT.put(front,KIT.slab(w*0.28,5.6,0.5,2.8,0.12,black),0,h/2-9,0)
    KIT.put(front,KIT.ring(1.7,1.1,0.4,0.1,KIT.metal('#1f2937')),w*0.1,h/2-9,0.2)
    // Back: glass, raised camera plateau, three lenses with rings, flash and microphone
    rear=KIT.put(group,new THREE.Group(),0,0,-t/2)
    KIT.put(rear,KIT.slab(w-3.4,h-3.4,1.4,r-1.7,0.4,back),0,0,0.85)
    const pw=w*0.5,px=w/2-pw/2-4,py=h/2-pw/2-4
    KIT.put(rear,KIT.slab(pw,pw,2.4,pw*0.27,1,back),px,py,-0.7)
    for(const [x,y] of [[0.22,0.22],[0.22,-0.22],[-0.2,0]]){
      const lens=KIT.put(rear,new THREE.Group(),px+x*pw,py+y*pw,-2)
      KIT.put(lens,KIT.ring(pw*0.19,pw*0.145,2.6,0.5,metal),0,0,-0.6)
      KIT.put(lens,KIT.disc(pw*0.15,1.6,0.3,black),0,0,-0.4)
      KIT.put(lens,KIT.ring(pw*0.1,pw*0.07,0.5,0.15,KIT.metal('#334155')),0,0,-1.3)
      KIT.put(lens,KIT.disc(pw*0.05,0.5,0.2,KIT.glass('#1d4ed8')),0,0,-1.3)
    }
    KIT.put(rear,KIT.disc(pw*0.06,0.8,0.2,KIT.glow('#fff7d6')),px-pw*0.2,py+pw*0.3,-2)
    KIT.put(rear,KIT.disc(0.7,0.8,0.1,dark),px-pw*0.2,py-pw*0.3,-1.9)
    // Side buttons, then the port, screws and speaker holes at the bottom
    KIT.put(group,KIT.slab(1.6,17,3,0.7,0.5,metal),w/2+0.3,h*0.12,0)
    for(const [y,l] of [[0.27,6],[0.18,11],[0.08,11]])KIT.put(group,KIT.slab(1.6,l,3,0.7,0.5,metal),-w/2-0.3,h*y,0)
    KIT.put(group,KIT.slab(9,3.2,1.2,1.5,0.3,dark),0,-h/2+0.4,0,90)
    KIT.put(group,KIT.slab(6.4,0.8,1.4,0.35,0.1,KIT.metal('#94a3b8')),0,-h/2+0.4,0,90)
    for(const s of [-1,1]){
      KIT.put(group,KIT.disc(0.8,1.2,0.2,KIT.metal('#64748b')),s*7,-h/2+0.4,0,90)
      KIT.row(5,2.4,x=>KIT.put(group,KIT.disc(0.75,1.2,0.15,dark),s*17+x,-h/2+0.4,0,90))
    }
  },
  update(P){front.position.z=P.thick/2+P.apart;rear.position.z=-P.thick/2-P.apart},
  views:{Back:[-0.7,0.35,-1]}
})
```
What other things need, as examples. Car: outlined body, separate cabin glass, wheel arches, tires as rings with rims, spokes and hubs, lights, grille, mirrors, door seams. Laptop: base with keyboard rows, touchpad, hinge barrels,
screen group that turns, webcam, ports, feet. Drone: arms, motors, propellers from outlines, battery, camera gimbal, landing legs. Bracket: ribs, drilled plate, countersunk screws. Make what was asked for, not the example.'''

CREATURE = '''How to sculpt an animal or creature, 60 to 150 mm tall:
- Torso with hips and chest from one KIT.body, head from a second KIT.body with cheeks and snout, so nothing looks glued together. Decide the proportions first: cute ones have a head as large as the torso, wild ones a small head and long legs.
- Legs, tail, ears, horns, wings and tentacles from KIT.limb with radii that taper. Mirror everything with KIT.both. Paws and feet rest on Y=0, with toes or claws.
- Face: two KIT.eye on the front of the head, a little sunk in and turned outward, a nose, a mouth from a thin KIT.limb, cheeks, brows, inner ears in another color.
- Markings, belly, claws and tips are parts of their own in their own colors, lying 0.5 mm over the skin. Use exactly the colors, markings and features that the user names.
Example:
```js
let head,tail
studio({
  title:'Little forest creature',
  controls:[{key:'color',label:'Fur color',type:'color',value:'#2fb89a',rebuild:true},{key:'turn',label:'Head turn',min:-45,max:45,step:1,value:12,unit:'°'},{key:'wag',label:'Tail',min:-35,max:35,step:1,value:10,unit:'°'}],
  build(group,P){
    const fur=KIT.skin(P.color),cream=KIT.skin('#fdeccd'),brown=KIT.skin('#7a4a34'),rose=KIT.skin('#f59aa4'),claw=KIT.gloss('#f5efe2')
    // Torso, hips and shoulders in one piece, with a belly that lies just over it
    KIT.put(group,KIT.body([[0,33,0,19,22,16],[0,20,1,22,15,18],[-13,16,3,11,12,13],[13,16,3,11,12,13],[0,48,0,12,9,11]],fur,8))
    KIT.put(group,KIT.ball(14,18,6,cream),0,29,13.5,-6)
    KIT.both(s=>{
      // Legs with feet and claws, arms with paws
      KIT.put(group,KIT.body([[s*13,5,7,8.5,5.2,12],[s*13,11,2,8,8,9]],fur,5))
      for(const x of [-4.5,0,4.5])KIT.put(group,KIT.limb([[s*13+x,3.4,16],[s*13+x,2.6,20.5]],[2,0.7],claw))
      KIT.put(group,KIT.limb([[s*15,45,3],[s*23,36,9],[s*19,28,18]],[5.5,5,4.6],fur))
      KIT.put(group,KIT.ball(5.6,5,5.8,brown),s*18.5,27,19)
    })
    // The head turns around the neck
    head=KIT.put(group,new THREE.Group(),0,52,2)
    KIT.put(head,KIT.body([[0,21,0,25,21,21],[-12,14,9,12,10,11],[12,14,9,12,10,11],[0,12,16,9,7,9]],fur,9))
    KIT.put(head,KIT.ball(8.5,6.2,5,cream),0,10.5,21.5)
    KIT.put(head,KIT.ball(3.4,2.4,2.2,brown),0,14.8,26)
    KIT.put(head,KIT.limb([[-5,9.5,25],[-2.4,7.4,26.3],[0,8.8,26.6],[2.4,7.4,26.3],[5,9.5,25]],[0.55],brown))
    KIT.both(s=>{
      KIT.put(head,KIT.eye(6.2,'#c2410c',1.15),s*11.5,22,17.6,-4,s*24)
      KIT.put(head,KIT.limb([[s*7.5,33.4,18.6],[s*12.5,34,17],[s*17,31.6,14]],[0.9,1.5,0.8],brown))
      KIT.put(head,KIT.ball(4,2.7,1.8,rose),s*18.5,13,17.5,0,s*42)
      // Leaf-shaped ears: thick in the middle, a tip in another color, an inner side of its own
      KIT.put(head,KIT.limb([[s*15,34,-2],[s*26,48,-4],[s*41,55,-8]],[5,9.5,2],fur))
      KIT.put(head,KIT.limb([[s*20,40.5,3.2],[s*28,48.5,3.4],[s*35,52.5,-0.5]],[2.4,4.6,1.4],rose))
      KIT.put(head,KIT.limb([[s*37,53.4,-7],[s*46,57,-9.5]],[4.4,0.8],brown))
    })
    for(const [x,h] of [[-4,9],[0,13],[4,8]])KIT.put(head,KIT.limb([[x,39,0],[x*1.5,42+h*0.6,-1],[x*2.6+2,42+h,-5]],[3,2.2,0.4],brown))
    // Curled tail with a light tip
    tail=KIT.put(group,new THREE.Group(),0,17,-15)
    KIT.put(tail,KIT.limb([[0,0,4],[0,3,-15],[0,16,-27],[0,32,-24],[0,36,-13]],[5,7,8.5,7,3],fur))
    KIT.put(tail,KIT.limb([[0,33.5,-21],[0,37.5,-14],[0,33,-8]],[7.4,5,1.2],cream))
  },
  update(P){head.rotation.y=P.turn*Math.PI/180;tail.rotation.y=P.wag*Math.PI/180}
})
```
Copy the way of building, not this animal.'''

PERSON = '''How to sculpt a person, figure, hero or robot, 120 to 180 mm tall:
- Proportions: a realistic adult is 7 to 8 heads tall, a hero 8, a stylized figure 4 to 5, a cute one 3. Legs are half of the height, hands reach the middle of the thigh.
- Torso from one KIT.body (chest, waist, hips). Arms and legs from KIT.limb with radii for muscle, elbow and wrist. Clothing is a layer of its own, 1 to 2 mm over the body: jacket, collar, belt, trousers, boots with soles, gloves.
- Head from KIT.body (skull, jaw, cheeks), KIT.eye, brows, nose, lips, ears, and hair from KIT.body plus tapered KIT.limb strands. Hands have a palm, four fingers and a thumb.
- Skin, hair, metal and every layer of clothing have their own color. Only the main garment uses P.color. Boots stand on Y=0. Robots: KIT.slab and KIT.disc for armor, KIT.ball in the joints, KIT.glow for eyes and core.
- Children are always fully dressed and simply posed.
Example:
```js
let head,arm
studio({
  title:'Explorer figure',
  controls:[{key:'color',label:'Jacket color',type:'color',value:'#e11d48',rebuild:true},{key:'turn',label:'Head turn',min:-50,max:50,step:1,value:12,unit:'°'},{key:'wave',label:'Raise arm',min:0,max:140,step:1,value:15,unit:'°'}],
  build(group,P){
    const coat=KIT.cloth(P.color),skin=KIT.skin('#c98a62'),hair=KIT.skin('#3b2417'),denim=KIT.cloth('#334e7c'),boot=KIT.plastic('#5b3a24'),sole=KIT.rubber('#1b1d22'),shirt=KIT.cloth('#f1f5f9'),brass=KIT.metal('#d6a84b'),strap=KIT.plastic('#7a4b28')
    KIT.both(s=>{
      // Boots with soles, then trousers
      KIT.put(group,KIT.body([[s*9,5.5,5,6.4,5,11],[s*9,9,-1,6.4,8,7]],boot,4))
      KIT.put(group,KIT.slab(13.5,26,2.6,6,0.8,sole),s*9,1.3,4,90)
      KIT.put(group,KIT.ring(7.2,4,3.4,1,strap),s*9,17,-1,90)
      KIT.put(group,KIT.limb([[s*9,17,-1],[s*8.6,38,0.6],[s*7.4,62,0]],[5.8,6.8,8.8],denim))
    })
    KIT.put(group,KIT.body([[0,64,0,15.5,8.5,10],[-6,60,0,8.5,8,9],[6,60,0,8.5,8,9]],denim,5))
    // Jacket: hem, waist, chest and shoulders in one piece. Shirt, collar, zip, pockets and belt over it
    KIT.put(group,KIT.body([[0,71,0,16.5,8,11],[0,84,0,15,13,10.5],[0,98,0,18.5,12,11.5],[-15,103,0,7.5,7,7.5],[15,103,0,7.5,7,7.5]],coat,8))
    KIT.put(group,KIT.ring(16.6,13,4,1.2,strap),0,68.5,0,90)
    KIT.put(group,KIT.slab(7,5,2,1.2,0.5,brass),0,68.5,16)
    KIT.put(group,KIT.ball(6,8,3,shirt),0,107,8.2,-24)
    KIT.put(group,KIT.limb([[0,100,11.8],[0,88,11.3],[0,74,11.4]],[0.8],brass))
    KIT.both(s=>{
      KIT.put(group,KIT.limb([[s*1.5,102,11.6],[s*7,110,7],[s*6.5,112,-4]],[1.6,2.8,2.2],coat))
      KIT.put(group,KIT.slab(8.5,8,1.8,1.6,0.6,coat),s*8.6,82,10.2,0,s*20)
      KIT.put(group,KIT.disc(1,1.2,0.3,brass),s*8.8,84.6,11.4,0,s*20)
    })
    // Backpack with straps
    KIT.put(group,KIT.slab(24,28,12,6,3,strap),0,91,-15)
    KIT.put(group,KIT.pipe([[-13,107,-15],[0,109,-15],[13,107,-15]],3.8,KIT.cloth('#84a59d')))
    // Arms: a sleeve, a cuff and a hand. The right one turns at the shoulder
    KIT.both(s=>{
      const a=KIT.put(group,new THREE.Group(),s*18,104,0);if(s<0)arm=a
      KIT.put(a,KIT.limb([[0,0,0],[s*5.5,-18,-1],[s*6.5,-35,4]],[7,5.8,4.6],coat))
      KIT.put(a,KIT.ring(5.4,3,3,1,strap),s*6.5,-35,4,78)
      KIT.put(a,KIT.body([[s*6.6,-42,5.5,3.4,5,4.6],[s*6.4,-38,4.8,2.9,3.4,3.2]],skin,2))
      for(const [z,l] of [[8.6,7.4],[6.4,8.6],[4.2,8.2],[2.2,6.6]])KIT.put(a,KIT.limb([[s*6.8,-45,z],[s*6.6,-45-l*0.6,z+0.8],[s*5,-45-l,z+1]],[1.35,1.25,1],skin))
      KIT.put(a,KIT.limb([[s*5.4,-40,8.4],[s*4.4,-44.4,11],[s*4.2,-47.6,11.2]],[1.5,1.4,1.1],skin))
    })
    // Head on a neck
    KIT.put(group,KIT.limb([[0,106,0],[0,116,1]],[5.4,5],skin))
    head=KIT.put(group,new THREE.Group(),0,116,1)
    KIT.put(head,KIT.body([[0,15,-1,12.4,13.5,13],[0,6.5,3.2,9,7,9],[-5.5,9,6,5,5,4.5],[5.5,9,6,5,5,4.5]],skin,5))
    KIT.put(head,KIT.body([[0,12.6,12,1.9,3.4,2],[0,10.4,13.6,2.6,1.8,2.1]],skin,1.4))
    KIT.put(head,KIT.limb([[-3.6,5.6,11.7],[0,4.7,12.7],[3.6,5.6,11.7]],[0.5,0.95,0.5],KIT.skin('#a8504a')))
    KIT.both(s=>{
      KIT.put(head,KIT.eye(2.7,'#2f7d4f',1),s*5,14.2,9.9,0,s*14)
      KIT.put(head,KIT.limb([[s*2.4,19.4,11.6],[s*5.4,19.9,11],[s*8.2,18.2,9.2]],[0.7,0.95,0.5],hair))
      KIT.put(head,KIT.ball(1.7,3.6,2.6,skin),s*12.3,12.6,-0.5,0,s*12)
    })
    // Hair: a cap that leaves the face free, and strands that sweep to one side
    KIT.put(head,KIT.body([[0,20.5,-3.6,13.4,10.5,13],[0,12,-7.5,12.4,11.5,8.4]],hair,5))
    for(const [x,y,l] of [[-9,24.5,-3],[-5,27,1],[0,28,4],[5,27,7],[9,24.5,9]])KIT.put(head,KIT.limb([[x,y,2],[x+1.5,y+0.4,8.6],[x+l*0.5,y-4.6,11.8]],[3.4,3,0.9],hair))
  },
  update(P){head.rotation.y=P.turn*Math.PI/180;arm.rotation.z=-P.wave*Math.PI/180}
})
```
Copy the way of building, not this figure.'''

VEHICLE = '''How to build a road car: KIT.car({...}) makes the whole car, sculpted, with glass, doors, lights, mirrors and wheels. It drives toward +X, so give facing:'x'.
Never draw a car body yourself. Think of what the asked car really looks like, and choose the options that fit it best. Leave out what you do not know.
  style:   'sports' low and round with a long bonnet and a sloping back | 'coupe' boxy two-door with straight lines and a boot | 'supercar' very low, wedge-shaped, engine behind the seats
           'muscle' long square bonnet, wide | 'classic' small and round, old | 'sedan' four doors and a boot | 'hatch' short, steep back | 'wagon' | 'suv' high | 'pickup' with an open bed
  lights:  'slim' | 'round' | 'double' two round ones on each side | 'square' | 'popup'
  tail:    'round' two round ones on each side | 'double' three small round ones on each side | 'square' | 'bar' over the whole width
  wing:    'none' | 'lip' | 'low' | 'high'
  grille:  'none' | 'small' | 'wide' | 'tall'
  color:P.color, rims:P.rims, roof:'#...' other color for the roof, stripes:'#...' two racing stripes, scoop:true on the bonnet, chrome:true, spokes:5 to 12, exhausts:0 to 4,
  ride:P.ride height above the road in mm, wheel: wheel radius in mm (13 to 18), round: 3 very round to 7 boxy, flare: 0 to 5 wider wheel arches, length, width, height in mm (1:24, about 190, 77, 54)
After it, add 0 to 8 parts of your own for what makes this car special, with KIT.put(car, ...). The front bumper is at x=95, the roof at y=54, the sides at z=38.
Example, a boxy two-door coupe from the nineties, tuned for the street:
```js
let car
studio({
  title:'Street coupe',facing:'x',
  controls:[{key:'color',label:'Paint',type:'color',value:'#5a6b7c',rebuild:true},{key:'rims',label:'Rim color',type:'color',value:'#2b2f36',rebuild:true},{key:'ride',label:'Ride height',min:0,max:6,step:0.1,value:1,unit:'mm',rebuild:true},{key:'roll',label:'Wheels',min:0,max:360,step:1,value:0,unit:'°'},{key:'steer',label:'Steering',min:-35,max:35,step:1,value:0,unit:'°'}],
  build(group,P){
    car=KIT.put(group,KIT.car({style:'coupe',lights:'square',tail:'round',wing:'low',grille:'small',spokes:6,exhausts:1,flare:2.4,color:P.color,rims:P.rims,ride:P.ride}),0,0,0)
    // Its own details: a tow hook and side vents
    KIT.put(car,KIT.ring(2.6,1.7,1,0.3,KIT.metal('#e11d2e')),96,14,-22,0,90)
    KIT.both(s=>KIT.put(car,KIT.slab(7,3,0.8,0.8,0.3,KIT.plastic('#121418')),34,30,s*38.4))
  },
  update(P){car.roll(P.roll);car.steer(P.steer)}
})
```
Choose the options for the car that was asked for, not those of this example.

Other vehicles, 150 to 250 mm long, also drive toward +X:
- Trucks, buses, trains, tanks: a cab or hull from KIT.outline (side view in X and Y) with KIT.plate, as wide as the vehicle in Z. KIT.arch cuts the wheel arches. Windows of dark KIT.glass, frame, tanks, steps, exhausts, KIT.wheel on every axle at Y = radius.
- Bikes: frame from KIT.pipe, fork, handlebar with grips, saddle, chain ring, pedals, two thin wheels on Z=0.
- Aircraft: fuselage from KIT.limb or KIT.turned with rz -90, wings and tail from KIT.plate with rx 90, canopy from KIT.ball, engines, landing gear. Boats: hull from KIT.body or KIT.plate, deck, cabin, railing from KIT.pipe.'''

STRUCTURE = '''Furniture, tools, props and buildings:
- Build it as it is made: legs, rails, seat and cushions with piping. Blade, guard, wrapped grip and pommel. Plinth, walls, pillars with base and capital, cornices, window frames with glass, doors, stairs, roof with an overhang and tiles in rows.
- Repeat parts with KIT.row, KIT.around and KIT.both. Wood, stone, cloth, brass and steel each get their own color and material. Glowing cores and lamps are KIT.glow.
- Buildings are models for the table: 100 to 250 mm, not real size.'''

RECIPE = dict(creature=CREATURE,person=PERSON,vehicle=VEHICLE,gadget=DETAIL,structure=STRUCTURE)

# Finished parts for the 3D models, in front of the code of the model. A small model places parts well, but makes mistakes in bevels.
KIT = r'''import {toCreasedNormals} from 'three/addons/utils/BufferGeometryUtils.js'
window.KIT=(()=>{
 const kept=new Map(),V=THREE.Vector2,num=(v,d)=>Number.isFinite(+v)?+v:d,RAD=Math.PI/180
 // The same part again (another color, or a slider for something else) is not calculated again
 const cached=(key,make)=>{let g=kept.get(key);if(!g){g=make();if(kept.size>400)kept.delete(kept.keys().next().value);kept.set(key,g)}return g}
 const rounded=(path,x,y,w,h,r)=>{
  w=Math.max(.02,num(w,1));h=Math.max(.02,num(h,w));r=Math.max(.001,Math.min(num(r,0),w/2*.999,h/2*.999))
  const a=x-w/2+r,b=x+w/2-r,c=y-h/2+r,d=y+h/2-r
  path.moveTo(b,y-h/2);path.absarc(b,c,r,-Math.PI/2,0);path.absarc(b,d,r,0,Math.PI/2);path.absarc(a,d,r,Math.PI/2,Math.PI);path.absarc(a,c,r,Math.PI,Math.PI*1.5);path.closePath();return path
 }
 const shape=(w,h,r)=>rounded(new THREE.Shape(),0,0,w,h,r)
 const cut=(s,x,y,w,h,r)=>{s.holes.push(rounded(new THREE.Path(),num(x,0),num(y,0),w,h,r));return s}
 const drill=(s,x,y,r)=>{const p=new THREE.Path();p.absarc(num(x,0),num(y,0),Math.max(.01,num(r,1)),0,Math.PI*2);s.holes.push(p);return s}
 // A wheel arch: the outline goes over the wheel instead of through it
 const arch=(s,x,y,r)=>{
  const p=s.getPoints(24),fine=[];p.forEach((a,i)=>{const b=p[(i+1)%p.length],n=Math.max(1,Math.ceil(a.distanceTo(b)/(r/12)));for(let k=0;k<n;k++)fine.push(a.clone().lerp(b,k/n))})
  const c=new V(num(x,0),num(y,0)),into=q=>q.distanceTo(c)<r,N=fine.length;let at=fine.findIndex((q,i)=>!into(q)&&into(fine[(i+1)%N]));if(at<0)return drill(s,x,y,r)
  let end=at+1;while(into(fine[end%N])&&end-at<N)end++
  const A=fine[at],B=fine[end%N],a=Math.atan2(A.y-c.y,A.x-c.x);let b=Math.atan2(B.y-c.y,B.x-c.x);const ccw=THREE.ShapeUtils.area(fine)>0;if(ccw){while(b>=a)b-=Math.PI*2}else while(b<=a)b+=Math.PI*2
  const out=[];for(let i=end;i<=at+N;i++)out.push(fine[i%N]);const n=30;for(let k=0;k<=n;k++){const t=a+(b-a)*k/n;out.push(new V(c.x+Math.cos(t)*r,c.y+Math.sin(t)*r))}
  const made=new THREE.Shape(out.filter((q,i)=>q.distanceTo(out[(i+1)%out.length])>r*.02));made.holes=s.holes;return made
 }
 const outline=points=>new THREE.Shape(new THREE.CatmullRomCurve3(points.map(p=>new THREE.Vector3(p[0],p[1],0)),true,'centripetal').getPoints(Math.min(240,points.length*14)).slice(0,-1).map(p=>new V(p.x,p.y)))
 // The bevel lies inside the outline, so the measurements stay exact
 function solid(s,d,bevel,round){
  d=Math.max(.05,num(d,1));bevel=Math.max(.005,Math.min(num(bevel,.4),d*.49,round*.98))
  const g=new THREE.ExtrudeGeometry(s,{depth:d-2*bevel,steps:1,curveSegments:20,bevelEnabled:true,bevelThickness:bevel,bevelSize:bevel,bevelOffset:-bevel,bevelSegments:8})
  g.translate(0,0,bevel-d/2);return toCreasedNormals(g,.6)
 }
 const metal=c=>new THREE.MeshPhysicalMaterial({color:c??'#c0c4cc',metalness:1,roughness:.26,clearcoat:.25,clearcoatRoughness:.2})
 const paint=c=>new THREE.MeshPhysicalMaterial({color:c??'#2563eb',metalness:.25,roughness:.38,clearcoat:1,clearcoatRoughness:.08})
 const glass=c=>new THREE.MeshPhysicalMaterial({color:c??'#0a0c10',metalness:.1,roughness:.04,clearcoat:1,clearcoatRoughness:.02,reflectivity:.9})
 const plastic=c=>new THREE.MeshPhysicalMaterial({color:c??'#374151',metalness:0,roughness:.5,clearcoat:.15,clearcoatRoughness:.5})
 const rubber=c=>new THREE.MeshPhysicalMaterial({color:c??'#15181d',metalness:0,roughness:.92,clearcoat:0})
 const glow=c=>new THREE.MeshPhysicalMaterial({color:c??'#93c5fd',emissive:c??'#93c5fd',emissiveIntensity:.7,metalness:0,roughness:.25,clearcoat:1})
 const mesh=(g,m)=>new THREE.Mesh(g,m&&m.isMaterial?m:plastic(typeof m==='string'||typeof m==='number'?m:undefined))
 const slab=(w,h,d,r,b,m)=>{
  w=Math.max(.05,num(w,10));h=Math.max(.05,num(h,w));d=Math.max(.05,num(d,1));const bevel=Math.min(num(b,Math.min(w,h,d)*.12),w*.24,h*.24,d*.49);r=Math.max(num(r,bevel*1.5),bevel*1.05)
  return mesh(cached(['s',w,h,d,r,bevel].join(),()=>solid(shape(w,h,r),d,bevel,Math.min(r,w/2,h/2))),m)
 }
 const disc=(r,d,b,m)=>{r=Math.max(.03,num(r,5));return mesh(cached(['d',r,d,b].join(),()=>{const s=new THREE.Shape();s.absarc(0,0,r,0,Math.PI*2);return solid(s,d,num(b,.3),r*.6)}),m)}
 const ring=(o,i,d,b,m)=>{o=Math.max(.05,num(o,5));i=Math.max(.01,Math.min(num(i,o*.7),o*.98));return mesh(cached(['r',o,i,d,b].join(),()=>{const s=new THREE.Shape();s.absarc(0,0,o,0,Math.PI*2);return solid(drill(s,0,0,i),d,num(b,.3),(o-i)*.48)}),m)}
 const plate=(s,d,b,m)=>mesh(solid(s,d,num(b,.4),1e3),m)
 const turned=(points,m)=>{
  const p=points.map(q=>new V(Math.max(0,q[0]),q[1]));if(p[0].x>0)p.unshift(new V(0,p[0].y));if(p[p.length-1].x>0)p.push(new V(0,p[p.length-1].y))
  if(p[0].y>p[p.length-1].y)p.reverse()
  return mesh(toCreasedNormals(new THREE.LatheGeometry(p,72).toNonIndexed(),.6),m)
 }
 const pipe=(points,r,m)=>{
  const c=new THREE.CatmullRomCurve3(points.map(p=>new THREE.Vector3(...p))),g=new THREE.Group();r=Math.max(.02,num(r,1));const body=mesh(new THREE.TubeGeometry(c,Math.min(200,points.length*16),r,20),m)
  const pos=body.geometry.attributes.position,rows=pos.count/21,ix=[...body.geometry.index.array],all=[...pos.array],norm=[...body.geometry.attributes.normal.array]
  // Close both ends, so it is a solid
  for(const [row,t,flip] of [[0,0,true],[rows-1,1,false]]){const at=all.length/3,e=c.getPoint(t),n=c.getTangent(t).multiplyScalar(flip?-1:1);all.push(e.x,e.y,e.z);norm.push(n.x,n.y,n.z);for(let k=0;k<20;k++){const a=at+1+k;const q=row*21+k;all.push(all[q*3],all[q*3+1],all[q*3+2]);norm.push(n.x,n.y,n.z)}
   for(let k=0;k<20;k++){const a=at+1+k,b=at+1+(k+1)%20;flip?ix.push(at,a,b):ix.push(at,b,a)}}
  const out=new THREE.BufferGeometry();out.setAttribute('position',new THREE.Float32BufferAttribute(all,3));out.setAttribute('normal',new THREE.Float32BufferAttribute(norm,3));out.setIndex(ix);body.geometry.dispose();body.geometry=out;return body
 }
 const put=(parent,part,x,y,z,rx,ry,rz)=>{part.position.set(num(x,0),num(y,0),num(z,0));part.rotation.set(num(rx,0)*RAD,num(ry,0)*RAD,num(rz,0)*RAD);parent.add(part);return part}
 const skin=c=>new THREE.MeshPhysicalMaterial({color:c??'#e8b08d',metalness:0,roughness:.58,clearcoat:.06,sheen:.12,sheenRoughness:.6,sheenColor:new THREE.Color(c??'#e8b08d')})
 const cloth=c=>new THREE.MeshPhysicalMaterial({color:c??'#475569',metalness:0,roughness:.85,sheen:.2,sheenRoughness:.8,sheenColor:new THREE.Color(c??'#475569')})
 // ---- round and living shapes ----
 const ball=(rx,ry,rz,m)=>{if(ry&&ry.isMaterial)[ry,m]=[rx,ry];if(rz&&rz.isMaterial)[rz,m]=[rx,rz];rx=Math.max(.02,num(rx,5));ry=Math.max(.02,num(ry,rx));rz=Math.max(.02,num(rz,rx));return mesh(cached(['b',rx,ry,rz].join(),()=>new THREE.SphereGeometry(1,48,32).scale(rx,ry,rz)),m)}
 // A tube that changes thickness, with round ends: arms, legs, tails, horns, ears, hair, tentacles
 const limb=(points,radii,m)=>{
  const p=points.map(q=>new THREE.Vector3(num(q[0],0),num(q[1],0),num(q[2],0))),rs=(Array.isArray(radii)?radii:[radii]).map(r=>Math.max(.02,num(r,1)));if(p.length<2)p.push(p[0].clone().add(new THREE.Vector3(0,.1,0)))
  return mesh(cached('l'+JSON.stringify([points,rs]),()=>{
   const c=new THREE.CatmullRomCurve3(p,false,'centripetal'),n=Math.min(90,Math.max(12,p.length*12)),R=28,f=c.computeFrenetFrames(n,false),pos=[],ix=[],at=[]
   const rad=u=>{const k=u*(rs.length-1),i=Math.min(rs.length-1,Math.floor(k)),j=Math.min(rs.length-1,i+1),e=k-i,w=e*e*(3-2*e);return rs[i]*(1-w)+rs[j]*w}
   const ring=(o,a,b,r)=>{at.push(pos.length/3);for(let k=0;k<R;k++){const t=k/R*Math.PI*2,x=Math.cos(t)*r,y=Math.sin(t)*r;pos.push(o.x+a.x*x+b.x*y,o.y+a.y*x+b.y*y,o.z+a.z*x+b.z*y)}}
   const T0=f.tangents[0],T1=f.tangents[n],a=c.getPointAt(0),b=c.getPointAt(1),r0=rad(0),r1=rad(1),C=7
   pos.push(a.x-T0.x*r0,a.y-T0.y*r0,a.z-T0.z*r0)
   for(let k=1;k<=C;k++){const q=(1-k/C)*Math.PI/2;ring(a.clone().addScaledVector(T0,-Math.sin(q)*r0),f.normals[0],f.binormals[0],Math.cos(q)*r0)}
   for(let i=1;i<n;i++)ring(c.getPointAt(i/n),f.normals[i],f.binormals[i],rad(i/n))
   for(let k=0;k<C;k++){const q=k/C*Math.PI/2;ring(b.clone().addScaledVector(T1,Math.sin(q)*r1),f.normals[n],f.binormals[n],Math.cos(q)*r1)}
   const end=pos.length/3;pos.push(b.x+T1.x*r1,b.y+T1.y*r1,b.z+T1.z*r1)
   for(let k=0;k<R;k++){const k2=(k+1)%R;ix.push(0,at[0]+k2,at[0]+k);for(let i=0;i<at.length-1;i++)ix.push(at[i]+k,at[i]+k2,at[i+1]+k,at[i]+k2,at[i+1]+k2,at[i+1]+k);ix.push(end,at[at.length-1]+k,at[at.length-1]+k2)}
   const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setIndex(ix);g.computeVertexNormals();return g}),m)
 }
 // Several balls that flow into each other without seams, like clay: [[x,y,z,rx,ry,rz],...]
 const body=(list,m,soft)=>mesh(cached('y'+JSON.stringify([list,soft]),()=>{
  const e=list.map(q=>{const r=Math.max(.05,num(q[3],5));return [num(q[0],0),num(q[1],0),num(q[2],0),r,Math.max(.05,num(q[4],r)),Math.max(.05,num(q[5],num(q[3],r)))]})
  const lo=[0,1,2].map(i=>Math.min(...e.map(q=>q[i]-q[i+3]))),hi=[0,1,2].map(i=>Math.max(...e.map(q=>q[i]+q[i+3]))),big=Math.max(...hi.map((h,i)=>h-lo[i])),small=Math.min(...e.map(q=>Math.min(q[3],q[4],q[5])))
  const k=num(soft,small*.55),step=Math.max(big/52,Math.min(big/34,small/3)),pad=step*2+k*.3,N=[0,1,2].map(i=>Math.ceil((hi[i]-lo[i]+pad*2)/step)+1),O=lo.map(v=>v-pad)
  const field=(x,y,z)=>{let d=1e9;for(const q of e){const a=(x-q[0])/q[3],b=(y-q[1])/q[4],c=(z-q[2])/q[5],u=Math.sqrt(a*a+b*b+c*c),v=Math.sqrt((a/q[3])**2+(b/q[4])**2+(c/q[5])**2),s=v>1e-9?u*(u-1)/v:-Math.min(q[3],q[4],q[5]),h=Math.max(0,Math.min(1,.5+.5*(d-s)/k));d=d*(1-h)+s*h-k*h*(1-h)}return d}
  const val=new Float32Array(N[0]*N[1]*N[2]),id=(x,y,z)=>x+N[0]*(y+N[1]*z);for(let z=0;z<N[2];z++)for(let y=0;y<N[1];y++)for(let x=0;x<N[0];x++){const v=field(O[0]+x*step,O[1]+y*step,O[2]+z*step);val[id(x,y,z)]=Math.abs(v)<1e-5*big?1e-5*big:v}
  const pos=[],nor=[],ix=[],seen=new Map(),TOT=val.length
  const cross=(a,b)=>{if(a>b)[a,b]=[b,a];const key=a*TOT+b;let i=seen.get(key);if(i!==undefined)return i
   const t=val[a]/(val[a]-val[b]),q=[a,b].map(n=>[n%N[0],Math.floor(n/N[0])%N[1],Math.floor(n/N[0]/N[1])]),w=[0,1,2].map(j=>O[j]+(q[0][j]+(q[1][j]-q[0][j])*t)*step),h=step*.2
   const g=[field(w[0]+h,w[1],w[2])-field(w[0]-h,w[1],w[2]),field(w[0],w[1]+h,w[2])-field(w[0],w[1]-h,w[2]),field(w[0],w[1],w[2]+h)-field(w[0],w[1],w[2]-h)],l=Math.hypot(...g)||1
   i=pos.length/3;pos.push(...w);nor.push(g[0]/l,g[1]/l,g[2]/l);seen.set(key,i);return i}
  const face=(a,b,c)=>{const p=i=>[pos[i*3],pos[i*3+1],pos[i*3+2]],[A,B,C]=[p(a),p(b),p(c)],u=B.map((v,i)=>v-A[i]),w=C.map((v,i)=>v-A[i]),n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]],d=[0,1,2].reduce((s,i)=>s+n[i]*(nor[a*3+i]+nor[b*3+i]+nor[c*3+i]),0);return d>=0?ix.push(a,b,c):ix.push(a,c,b)}
  const TETS=[[0,5,1,6],[0,1,2,6],[0,2,3,6],[0,3,7,6],[0,7,4,6],[0,4,5,6]]
  for(let z=0;z<N[2]-1;z++)for(let y=0;y<N[1]-1;y++)for(let x=0;x<N[0]-1;x++){
   const c=[id(x,y,z),id(x+1,y,z),id(x+1,y+1,z),id(x,y+1,z),id(x,y,z+1),id(x+1,y,z+1),id(x+1,y+1,z+1),id(x,y+1,z+1)];let s=0;for(const n of c)s+=val[n]<0?1:0;if(!s||s===8)continue
   for(const t of TETS){const q=t.map(j=>c[j]),i=q.filter(n=>val[n]<0),o=q.filter(n=>val[n]>=0)
    if(i.length===1)face(cross(i[0],o[0]),cross(i[0],o[1]),cross(i[0],o[2]));else if(i.length===3)face(cross(o[0],i[0]),cross(o[0],i[1]),cross(o[0],i[2]))
    else if(i.length===2){const a=cross(i[0],o[0]),b=cross(i[0],o[1]),d=cross(i[1],o[0]),f=cross(i[1],o[1]);face(a,b,f);face(a,f,d)}}}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3));g.setIndex(ix);return g}),m)
 // White, iris, pupil and a light spot. Looks to +Z
 const eye=(r,color,shape)=>{const g=new THREE.Group(),tall=num(shape,1);r=Math.max(.1,num(r,5));put(g,ball(r,r*tall,r*.55,gloss('#ffffff')),0,0,0);put(g,ball(r*.66,r*.66*tall,r*.3,gloss(color??'#2563eb')),0,-r*.04,r*.36);put(g,ball(r*.38,r*.38*tall,r*.2,gloss('#0b0d12')),0,-r*.04,r*.54);put(g,ball(r*.17,r*.17,r*.1,glow('#ffffff')),r*.2,r*.27*tall,r*.66);put(g,ball(r*.08,r*.08,r*.06,glow('#ffffff')),-r*.17,-r*.24*tall,r*.66);return g}
 const gloss=c=>new THREE.MeshPhysicalMaterial({color:c??'#ffffff',metalness:0,roughness:.12,clearcoat:1,clearcoatRoughness:.04})
 // A whole wheel, standing, with its axle along Z
 const wheel=(r,w,rimColor,spokes)=>{const g=new THREE.Group(),rim=metal(rimColor??'#cbd5e1'),n=Math.max(3,Math.min(16,Math.round(num(spokes,5))));r=Math.max(1,num(r,30));w=Math.max(.5,num(w,r*.6))
  put(g,ring(r,r*.68,w,Math.min(w*.28,r*.14),rubber('#16181d')));put(g,ring(r*.71,r*.6,w*.9,r*.02,rim));put(g,disc(r*.18,w*.96,r*.03,rim));put(g,disc(r*.6,w*.22,r*.02,metal('#475569')));put(g,disc(r*.07,w*1.02,r*.02,metal('#334155')))
  around(n,0,(x,y,a)=>{const s=put(g,new THREE.Group(),0,0,0,0,0,a);put(s,slab(r*.52,r*.13,w*.86,r*.04,r*.025,rim),r*.38,0,0)});return g}
 const both=fn=>{fn(1);fn(-1)}
 const row=(n,gap,fn)=>{for(let i=0;i<n;i++)fn((i-(n-1)/2)*gap,i)}
 const around=(n,r,fn)=>{for(let i=0;i<n;i++){const a=i/n*Math.PI*2;fn(Math.cos(a)*r,Math.sin(a)*r,a/RAD,i)}}
 // Stands in for BoxGeometry: the same size, with rounded edges
 const box=(w,h,d)=>slab(w??1,h??1,d??1,Math.min(w??1,h??1)*.08,Math.min(w??1,h??1,d??1)*.08).geometry.clone()
 // ---- a whole car: the kind of thing a small model cannot sculpt. It drives to +X, stands on Y=0 and is about 190 mm long (1:24) ----
 const CARS={
  // top: the line of bonnet and boot [x,y]. cabin: [foot of the windscreen, roof front, roof back, foot of the rear window]. n: 3 is round, 7 is boxy
  sports:{H:52,W:77,n:3.5,top:[[95,19],[91,25],[82,31],[66,36],[44,39.5],[24,41],[-20,42],[-55,43.5],[-80,43],[-91,39],[-95,33]],cabin:[37,6,-22,-80],nose:.60,tail:.74,from:46,flare:2.6,wheels:[57,-52],R:14.6,light:'slim',back:'double',rear:.30},
  coupe:{H:55,W:75,n:6,top:[[95,29],[92.5,33.5],[86,36],[60,39],[32,41.5],[0,42.5],[-60,43.5],[-86,43],[-93,41],[-95,36]],cabin:[34,7,-34,-66],nose:.84,tail:.88,from:62,flare:1.7,wheels:[58,-50],R:14.6,light:'square',back:'round',rear:.34},
  supercar:{H:46,W:82,n:4.4,top:[[95,14],[88,22],[75,31],[58,35.5],[40,37],[0,39.5],[-40,41.5],[-76,42],[-92,40],[-95,35]],cabin:[56,16,-10,-66],nose:.62,tail:.84,from:50,flare:3,wheels:[59,-53],R:14.6,light:'slim',back:'bar',rear:.2,mid:true},
  muscle:{H:53,W:77,n:6.4,top:[[95,30],[92,34.5],[84,36.5],[50,39],[24,40.5],[-20,41.5],[-60,43],[-86,42.5],[-93,40],[-95,34]],cabin:[24,-3,-34,-72],nose:.86,tail:.86,from:66,flare:1.8,wheels:[60,-50],R:15,light:'round',back:'bar',rear:.32},
  classic:{H:55,W:70,n:3,top:[[95,22],[90,28],[80,33.5],[60,38],[36,40],[0,41],[-40,42],[-70,39],[-88,32],[-95,24]],cabin:[36,10,-18,-72],nose:.52,tail:.56,from:34,flare:3,wheels:[56,-50],R:14.2,light:'round',back:'round',rear:.3},
  sedan:{H:60,W:75,n:5,top:[[95,28],[92,33],[84,37],[60,41],[38,43.5],[0,45],[-50,46],[-84,46],[-93,43],[-95,36]],cabin:[40,14,-34,-66],nose:.72,tail:.8,from:58,flare:1.4,wheels:[58,-52],R:14.4,light:'slim',back:'square',rear:.24,doors:4},
  hatch:{L:172,H:63,W:75,n:4.8,top:[[95,28],[91,34],[80,39.5],[60,43.5],[44,46],[0,47],[-60,48.5],[-88,48],[-94,45],[-95,38]],cabin:[46,18,-66,-93],nose:.70,tail:.86,from:56,flare:1.8,wheels:[60,-58],R:14.6,light:'slim',back:'square',rear:.16,doors:4},
  wagon:{H:61,W:75,n:5.2,top:[[95,28],[92,33],[84,37],[60,41],[38,43.5],[0,45],[-50,46],[-88,46.5],[-94,44],[-95,36]],cabin:[40,14,-74,-94],nose:.72,tail:.86,from:58,flare:1.4,wheels:[58,-54],R:14.4,light:'slim',back:'square',rear:.12,doors:4},
  suv:{L:186,H:73,W:80,n:6,sill:14,top:[[95,37],[92,43],[84,47],[60,50],[44,52],[0,53],[-60,54],[-90,54],[-94,51],[-95,42]],cabin:[46,24,-78,-94],nose:.80,tail:.88,from:62,flare:2.6,wheels:[58,-57],R:17,light:'square',back:'square',rear:.12,doors:4},
  pickup:{L:212,H:72,W:80,n:6.4,sill:14,top:[[95,38],[92,44],[84,48],[60,50],[44,52],[0,52.5],[-60,52.5],[-92,52.5],[-94,51],[-95,42]],cabin:[46,25,-14,-22],nose:.82,tail:.94,from:66,flare:2.4,wheels:[60,-60],R:17,light:'square',back:'square',rear:.14,doors:4,bed:true}
 }
 const smooth=pts=>{ // a curve through points that never swings past them
  const p=[...pts].sort((a,b)=>a[0]-b[0]),n=p.length,d=[],m=[];for(let i=0;i<n-1;i++)d.push((p[i+1][1]-p[i][1])/(p[i+1][0]-p[i][0]))
  for(let i=0;i<n;i++)m.push(i===0?d[0]:i===n-1?d[n-2]:d[i-1]*d[i]<=0?0:2*d[i-1]*d[i]/(d[i-1]+d[i]))
  return x=>{x=Math.max(p[0][0],Math.min(p[n-1][0],x));let i=0;while(i<n-2&&x>p[i+1][0])i++;const h=p[i+1][0]-p[i][0],t=(x-p[i][0])/h,a=t*t,b=a*t;return (2*b-3*a+1)*p[i][1]+(b-2*a+t)*h*m[i]+(3*a-2*b)*p[i+1][1]+(b-a)*h*m[i+1]}
 }
 const closed=(rows,caps,m)=>{ // a skin from rings of points, shut at both ends
  const pos=[],ix=[],N=rows[0].length;rows.forEach(r=>r.forEach(p=>pos.push(...p)))
  for(let i=0;i<rows.length-1;i++)for(let k=0;k<N;k++){const a=i*N+k,b=i*N+(k+1)%N,c=a+N,d=b+N;ix.push(a,b,c,b,d,c)}
  if(caps)for(const [i,flip] of [[0,true],[rows.length-1,false]]){const r=rows[i],c=[0,1,2].map(j=>r.reduce((s,p)=>s+p[j],0)/N),at=pos.length/3;pos.push(...c);for(let k=0;k<N;k++){const a=i*N+k,b=i*N+(k+1)%N;flip?ix.push(at,b,a):ix.push(at,a,b)}}
  let vol=0;for(let i=0;i<ix.length;i+=3){const [a,b,c]=[0,1,2].map(j=>ix[i+j]*3);vol+=pos[a]*(pos[b+1]*pos[c+2]-pos[b+2]*pos[c+1])+pos[a+1]*(pos[b+2]*pos[c]-pos[b]*pos[c+2])+pos[a+2]*(pos[b]*pos[c+1]-pos[b+1]*pos[c])}
  if(vol<0)for(let i=0;i<ix.length;i+=3)[ix[i],ix[i+1]]=[ix[i+1],ix[i]]
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setIndex(ix);return mesh(toCreasedNormals(g.toNonIndexed(),.55),m)
 }
 const car=(o={})=>{
  if(typeof o==='string')o={style:o}
  const T=CARS[o.style]||CARS.sports,g=new THREE.Group(),L=Math.max(40,num(o.length,T.L??190)),W=Math.max(16,num(o.width,T.W)),H=Math.max(16,num(o.height,T.H)),kx=L/190,ky=H/T.H,hw=W/2,ride=num(o.ride,1.5)
  const skinned=paint(o.color??'#d7261e'),roofed=o.roof?paint(o.roof):skinned,dark=glass(o.windows??'#0c1118'),black=plastic('#121418'),chrome=metal('#cfd6de'),lamp=glow('#f4f8ff'),red=glow('#e0121f'),amber=glow('#ff9a1f'),smoke=glass('#1b222b')
  const R=num(o.wheel,T.R*Math.min(kx,1.15)),sill0=(T.sill??8)*ky+ride-1.5,XE=95*kx,cr=3.2*kx,wx=T.wheels.map(x=>x*kx),RA=R*1.11,cy=R,soft=num(o.round,T.n),fl=num(o.flare,T.flare)*(W/77)
  const line=smooth(T.top.map(([x,y])=>[x*kx,y*ky+ride-1.5])),inset=x=>{const e=Math.abs(x)-(XE-cr);return e<=0?0:cr*(1-Math.sqrt(Math.max(0,1-(e/cr)**2)))}
  const top=x=>line(x)-inset(x),sill=x=>sill0+inset(x)+Math.max(0,(Math.abs(x)-78*kx)/(17*kx))**2*3*ky,from=T.from*kx,low=x=>{const a=sill(x),b=top(x);return a+(b-a)*.44}
  const half=x=>{const e=Math.max(0,(Math.abs(x)-from)/(XE-from)),end=x>0?T.nose:T.tail;return hw*(1-(1-end)*e**2.5)-inset(x)}
  const bulge=(x,y)=>wx.reduce((s,c)=>{const d=Math.hypot(x-c,y-cy);return s+fl*Math.exp(-(((d-RA)/(d<RA?3:8.5*kx))**2))},0)
  const side=(x,y)=>{const a=low(x),t=top(x),s=sill(x),w=half(x)+bulge(x,y);return y<=a?w*(1-.075*Math.min(1,(a-y)/Math.max(.1,a-s))**2):w*Math.max(0,1-Math.min(1,(y-a)/Math.max(.1,t-a))**soft)**(1/soft)}
  const inside=(x,y,z)=>Math.abs(x)<XE&&y>sill(x)&&y<top(x)&&Math.abs(z)<side(x,y)
  const arched=x=>wx.reduce((m,c)=>{const d=Math.abs(x-c);return d<RA?Math.max(m,cy+Math.sqrt(RA*RA-d*d)):m},sill(x))
  // ---- the body ----
  const xs=new Set();for(let i=0;i<=84;i++)xs.add(-XE+cr+(XE-cr)*2*i/84);for(let i=0;i<=8;i++)for(const s of [-1,1])xs.add(s*(XE-cr+cr*Math.sin(i/8*Math.PI/2)*.9995));for(const c of wx)for(let i=0;i<=40;i++)xs.add(c-RA*Math.cos(i/40*Math.PI)*.99999)
  const X=[...xs].sort((a,b)=>a-b).filter((x,i,a)=>!i||x-a[i-1]>.02)
  const ringAt=x=>{const y0=Math.min(arched(x),top(x)-1.2),a=Math.max(low(x),y0),t=top(x),r=[[y0,0],[y0,side(x,y0)*.55]];for(let i=0;i<7;i++){const y=y0+(a-y0)*i/7;r.push([y,side(x,y)])}
   const f0=Math.asin(Math.min(1,Math.max(0,(a-low(x))/(t-low(x))))**(soft/2));for(let i=0;i<20;i++){const f=f0+(Math.PI/2-f0)*i/20,y=low(x)+(t-low(x))*Math.sin(f)**(2/soft);r.push([y,side(x,Math.min(y,t-1e-4))])}
   r.push([t+.012*half(x),0]);return [...r.map(([y,z])=>[x,y,z]),...r.slice(1,-1).reverse().map(([y,z])=>[x,y,-z])]}
  put(g,closed(X.map(ringAt),true,skinned))
  put(g,slab(L*.88,W*.62,8*ky,6,2,black),0,sill0+4.5*ky,0,90)
  // ---- the cabin: dark glass, with roof and pillars as thin skins over it ----
  const [c0,c1,c2,c3]=T.cabin.map(x=>x*kx),RH=H+ride-1.5,yb=x=>top(x)-2.2*ky,crown=smooth([[c0,yb(c0)+2],[c0+(c1-c0)*.5,yb(c0)+(RH-yb(c0))*.56],[c1,RH-1.1*ky],[(c1+c2)/2,RH],[c2,RH-1.6*ky],[c2+(c3-c2)*.5,RH-(RH-yb(c3))*(T.mid?.42:.38)],[c3,yb(c3)+1.8]])
  const wide=.905,tight=num(T.tight,.715)
  const cab=(u,s)=>{const x=c0+(c3-c0)*u,b=yb(x),t=Math.max(b+.4,crown(x)),v=Math.abs(s),m=b+(t-b)*.5,q=5.5;let y,k;if(v>.6){y=b+(m-b)*(1-v)/.4;k=1}else{const f=(1-v/.6)*Math.PI/2;y=m+(t-m)*Math.sin(f)**(2/q);k=Math.cos(f)**(2/q)}
   const e=(y-b)/(RH-yb(0)),z=half(x)*(wide+(tight-wide)*Math.min(1.05,Math.max(0,e)))*(v<1e-6?0:k)*Math.sign(s),w=z/hw,front=Math.max(0,1-u*(c3-c0)/(c1-c0)/1.25),back=Math.max(0,1-(1-u)*(c3-c0)/(c3-c2)/1.25)
   return [x-9*kx*w*w*front+7*kx*w*w*back,y+(1-w*w)*.7,z]}
  const rows=[];for(let i=0;i<=56;i++){const r=[];for(let k=0;k<=52;k++)r.push(cab(i/56,k/26-1));rows.push(r)}put(g,closed(rows,true,dark))
  // A thin plate that follows a surface: way(a,b) gives the place on it for a and b from 0 to 1
  const skinOver=(surface,way,na,nb,lift,m)=>{const at=(a,b)=>surface(...way(a,b)),up=[],dn=[],e=.004;for(let i=0;i<=na;i++){const r=[],q=[];for(let k=0;k<=nb;k++){const a=i/na,b=k/nb,p=at(a,b),a1=a>.5?a-e:a+e,b1=b>.5?b-e:b+e,A=at(a1,b),B=at(a,b1),sa=a>.5?-1:1,sb=b>.5?-1:1,ua=A.map((v,j)=>(v-p[j])*sa),ub=B.map((v,j)=>(v-p[j])*sb);let n=[ua[1]*ub[2]-ua[2]*ub[1],ua[2]*ub[0]-ua[0]*ub[2],ua[0]*ub[1]-ua[1]*ub[0]];const l=Math.hypot(...n)||1;n=n.map(v=>v/l);if(n[1]*1.2+n[2]*Math.sign(p[2]||1)<0)n=n.map(v=>-v);r.push(p.map((v,j)=>v+n[j]*lift));q.push(p.map((v,j)=>v-n[j]*.8))}up.push(r);dn.push(q)}
   return put(g,closed(up.map((r,i)=>[...r,...dn[i].slice().reverse()]),true,m))}
  const U=x=>(x-c0)/(c3-c0),u1=U(c1),u2=U(c2),mixed=(a,b,t)=>a+(b-a)*t
  skinOver(cab,(a,b)=>[mixed(u1,u2,a),mixed(-.34,.34,b)],20,30,.55,roofed)
  both(s=>{
   skinOver(cab,(a,b)=>[mixed(.004,u1+.02,a),s*mixed(.235,.345,b)],16,5,.6,skinned)                 // windscreen pillar
   skinOver(cab,(a,b)=>[mixed(u1,u2+.02,a),s*mixed(.25,.40,b)],16,6,.6,roofed)                       // rail over the doors
   const w=T.rear,k0=u2+(T.doors===4||T.mid?0:.02);skinOver(cab,(a,b)=>[mixed(k0+(b-.3)*-.02+w*.0,.997,a),s*mixed(.235,.985,b)].map((v,j)=>j?v:Math.min(.997,v+(1-a)*(b*w*.55))),18,16,.6,skinned)  // rear quarter
   const mid=T.doors===4?[mixed(u1,u2,.52)]:[mixed(u1,u2,.86)];for(const m of mid)skinOver(cab,(a,b)=>[m+(a-.5)*.028+(b-.4)*-.03,s*mixed(.33,.985,b)],3,12,.35,black)
   skinOver(cab,(a,b)=>[mixed(u1*.55,Math.min(.97,u2+.05),a),s*mixed(.93,.995,b)],20,2,.7,o.chrome?chrome:black)
  })
  if(T.mid)for(let i=0;i<5;i++)skinOver(cab,(a,b)=>[u2+(1-u2)*(.14+i*.15+a*.075),mixed(-.2,.2,b)],2,14,.9,black)
  // ---- things that lie on the body: a flat drawing is laid on it from one side ----
  const hit=(p,d,far)=>{let a=0,b=-1;for(let i=1;i<=70;i++){const t=far*i/70;if(inside(p[0]+d[0]*t,p[1]+d[1]*t,p[2]+d[2]*t)){b=t;break}a=t}if(b<0)return null;for(let i=0;i<14;i++){const m=(a+b)/2;inside(p[0]+d[0]*m,p[1]+d[1]*m,p[2]+d[2]*m)?b=m:a=m}return p.map((v,j)=>v+d[j]*b)}
  const FACE={front:[(a,b)=>[XE+2,b,a],[-1,0,0]],back:[(a,b)=>[-XE-2,b,a],[1,0,0]],right:[(a,b)=>[a,b,hw+9],[0,0,-1]],left:[(a,b)=>[a,b,-hw-9],[0,0,1]],top:[(a,b)=>[a,H+9,b],[0,-1,0]]}
  const lay=(face,a,b,w,h,m,q={})=>{const [start,d]=FACE[face],P=q.n??4,rows=[],N=44,lift=q.lift??.5,D=q.deep??1.6,C=hit(start(a,b),d,L*.6);if(!C)return null
   const point=(k,i)=>{const t=i/N*Math.PI*2,c=Math.cos(t),s=Math.sin(t);for(let f=k;f>.02;f*=.86){const da=Math.sign(c)*Math.abs(c)**(2/P)*w/2*f,db=Math.sign(s)*Math.abs(s)**(2/P)*h/2*f*(1+(q.taper??0)*Math.sign(a||1)*da/w),p=hit(start(a+da,b+db+(q.slant??0)*da*Math.sign(a||1)),d,L*.6);if(p)return p}return C}
   const K=[.02,.35,.7,.92,1];const up=K.map((k,j)=>Array.from({length:N},(_,i)=>point(k,i).map((v,x)=>v-d[x]*(j===4?0:lift)))),dn=[1,.5,.02].map(k=>Array.from({length:N},(_,i)=>point(k,i).map((v,x)=>v+d[x]*D)))
   return put(g,closed([...up,...dn],true,m))}
  const seam=(pts,s,r=.24,m=black)=>{const c=new THREE.CatmullRomCurve3(pts.map(([x,y])=>new THREE.Vector3(x,y,0))),fine=c.getPoints(14);return put(g,limb(fine.map(p=>[p.x*kx,p.y,s*(side(p.x*kx,p.y)+.04)]),[r],m))}
  // ---- face ----
  const light=o.lights??T.light,nose=T.top[0][1]*ky,ly=o.style==='supercar'?24*ky:Math.min(line(88*kx)-3.2*ky,nose+4*ky)+ride*.2,lz=hw*T.nose*.70
  const round=(z,y,r)=>{lay('front',z,y,r*2.3,r*2.3,chrome,{n:2,lift:.7});lay('front',z,y,r*1.95,r*1.95,smoke,{n:2,lift:.9});lay('front',z,y,r*1.05,r*1.05,lamp,{n:2,lift:1.3})}
  both(s=>{
   if(light==='round')round(s*lz*1.02,ly-1*ky,4.5*ky)
   else if(light==='double'){round(s*lz*1.18,ly-.5*ky,4*ky);round(s*lz*.78,ly-.5*ky,3.6*ky)}
   else if(light==='square'){lay('front',s*lz*.98,ly-1.4*ky,W*.245,6.6*ky,smoke,{n:9,lift:.6});for(const e of [-.055,.05])lay('front',s*(lz*.98+W*e),ly-1.4*ky,W*.085,5*ky,lamp,{n:7,lift:1})}
   else if(light==='popup'){lay('top',84*kx,s*lz*.95,13*kx,W*.2,black,{n:7,lift:.12});lay('top',84*kx,s*lz*.95,12.2*kx,W*.19,skinned,{n:7,lift:.45});lay('front',s*lz,nose-5.5*ky,W*.2,2.6*ky,amber,{n:6,lift:.4})}
   else{lay('front',s*lz*1.0,ly,W*.27,6.4*ky,smoke,{n:3,lift:.55,slant:.10,taper:.5});for(const [e,r] of [[-.078,1.9],[-.01,2.1],[.058,2.2]])lay('front',s*(lz+W*e),ly+e*W*.10,r*2*ky,r*2*ky,lamp,{n:2,lift:1.05})}
   if(light!=='popup')lay('front',s*hw*T.nose*.82,(sill0+nose)/2-1*ky,W*.10,2.2*ky,amber,{n:5,lift:.45})
   if(o.intakes!==false){lay('front',s*hw*T.nose*.70,sill0+4.6*ky,W*.15,5*ky,black,{n:5,lift:.35,slant:.12})}
  })
  const grille=o.grille??(T.mid?'none':'small'),gy=o.style==='sports'||!o.style?nose-4*ky:ly-1.6*ky
  if(grille!=='none'){const gw=W*(grille==='wide'?.40:grille==='tall'?.24:.30),gh=(grille==='tall'?10:grille==='wide'?5.4:3.4)*ky,y=grille==='tall'?gy-2.5*ky:gy;lay('front',0,y,gw,gh,o.chrome?chrome:black,{n:6,lift:.4});lay('front',0,y,gw*.95,gh*.78,black,{n:6,lift:.6});for(let i=0;i<(grille==='tall'?5:3);i++)lay('front',0,y+(i/((grille==='tall'?5:3)-1)-.5)*gh*.5,gw*.92,.5*ky,chrome,{n:8,lift:.8})}
  lay('front',0,sill0+4.8*ky,W*.36,5.4*ky,black,{n:6,lift:.4});for(const e of [-1,0,1])lay('front',0,sill0+4.8*ky+e*1.5*ky,W*.34,.36*ky,chrome,{n:8,lift:.55})
  if(o.plates!==false){lay('front',0,sill0+8.8*ky,W*.2,3.6*ky,plastic('#f4f6f8'),{n:9,lift:1});lay('back',0,(T.top[T.top.length-1][1]*ky+sill0)/2-1*ky,W*.24,5*ky,plastic('#f4f6f8'),{n:9,lift:.8})}
  // ---- rear ----
  const tail=o.tail??T.back,ty=T.top[T.top.length-1][1]*ky-3.6*ky,tz=hw*T.tail
  if(tail==='bar'){lay('back',0,ty,W*.76,5*ky,smoke,{n:8,lift:.4});lay('back',0,ty,W*.72,2.4*ky,red,{n:8,lift:.9})}
  both(s=>{
   if(tail==='round'||tail==='double'){lay('back',s*tz*.66,ty,W*.27,8.2*ky,smoke,{n:5,lift:.35});const n=tail==='double'?3:2;for(let i=0;i<n;i++){const r=(tail==='double'?2.35:3.3)*ky,z=s*(tz*.66+(i-(n-1)/2)*r*2.25);lay('back',z,ty,r*2,r*2,chrome,{n:2,lift:.7});lay('back',z,ty,r*1.75,r*1.75,i===0&&n===3?amber:red,{n:2,lift:1.2})}}
   else if(tail!=='bar'){lay('back',s*tz*.70,ty,W*.24,7*ky,smoke,{n:7,lift:.4});lay('back',s*tz*.70,ty+1.2*ky,W*.22,3*ky,red,{n:7,lift:.95});lay('back',s*(tz*.70),ty-2*ky,W*.21,1.6*ky,amber,{n:7,lift:.8})}
  })
  lay('back',0,sill0+4*ky,W*.62,5.6*ky,black,{n:7,lift:.5});for(let i=-2;i<3;i++)put(g,slab(7*kx,4.6*ky,.8,.4,.2,black),-XE+1.5*kx,sill0+2.2*ky,i*W*.085)
  const ex=Math.max(0,Math.min(4,Math.round(num(o.exhausts,2))));for(let i=0;i<ex;i++){const z=ex===1?W*.22:ex===2?(i?1:-1)*W*.25:(i<2?-1:1)*(W*.22+(i%2)*W*.075);put(g,ring(2.5*ky,1.85*ky,8*kx,.4,chrome),-XE+1*kx,sill0+3.4*ky,z,0,90);put(g,disc(1.9*ky,6*kx,.2,black),-XE+1.6*kx,sill0+3.4*ky,z,0,90)}
  // ---- a floor that shows as splitter, sills and diffuser ----
  const plan=[];for(let i=0;i<=30;i++){const x=XE*(1-2*i/30);plan.push([x*1.002,(half(Math.sign(x)*Math.min(Math.abs(x),XE-cr))-.4)*(Math.abs(x)<48*kx||Math.abs(Math.abs(x)-55*kx)>19*kx?1:.72)])}
  put(g,plate(new THREE.Shape([...plan.map(p=>new V(...p)),...plan.reverse().map(([x,z])=>new V(x,-z))]),1.7*ky,.5,black),0,sill0-.2,0,90)
  // ---- lines, mirrors, handles ----
  const dF=T.cabin[1]+(T.cabin[0]-T.cabin[1])*(T.mid?.55:.62),y1=x=>top(x*kx)-3*ky,y0=sill0+2.6*ky
  both(s=>{
   const cuts=T.doors===4?[dF-2,(dF-2+T.wheels[1]+RA/kx+3)/2+3,T.wheels[1]+RA/kx+3]:[Math.min(dF,T.wheels[0]-RA/kx-1),Math.max(T.cabin[2]+4,T.wheels[1]+20)]
   for(const [i,x] of cuts.entries()){const b=i===cuts.length-1&&T.doors!==4?3:i?0:-1;seam([[x,y1(x)],[x+b*.2,mixed(y1(x),y0,.5)],[x+b,y0]],s)}
   seam([[cuts[0]-1,y0],[(cuts[0]+cuts.at(-1))/2,y0-.4],[cuts.at(-1)+3,y0]],s)
   seam([[72,Math.min(top(72*kx)-6*ky,33*ky)],[30,top(30*kx)-8.5*ky],[-30,top(-30*kx)-9*ky],[-74,top(-74*kx)-8*ky]],s,.34,skinned)
   for(let i=1;i<cuts.length;i++){const x=cuts[i]+8,y=top(x*kx)-7*ky;put(g,slab(9*kx,1.7*ky,1.3,.8,.4,o.chrome?chrome:skinned),x*kx,y,s*(side(x*kx,y)+.5))}
   const mx=(T.cabin[0]+(T.cabin[1]-T.cabin[0])*.36)*kx,my=top(mx)+2.6*ky,mz=half(mx)*.93;put(g,limb([[mx,my-2.4*ky,s*(mz-2)],[mx-1,my,s*(mz+3.6)]],[1.1,.9],black));put(g,body([[mx-1,my+.9*ky,s*(mz+5.2),2.5*kx,2.6*ky,4],[mx+.6,my+.8*ky,s*(mz+5.6),2.2*kx,2.1*ky,3.4]],skinned,1.5));put(g,slab(6.4,3.8*ky,.6,1.4,.2,chrome),mx-3.3*kx,my+.9*ky,s*(mz+5.3),0,90)
   if(o.kit!==false)put(g,slab((T.wheels[0]-T.wheels[1])*kx-RA*2-4,4.4*ky,3,1.6,1,skinned),(wx[0]+wx[1])/2,sill0+1.9*ky,s*(hw*.955))
  })
  // Bonnet: its edge, two folds, wipers
  const over=(pts,r,m)=>{const c=new THREE.CatmullRomCurve3(pts.map(([x,z])=>new THREE.Vector3(x,0,z)));return put(g,limb(c.getPoints(16).map(p=>{const h=hit([p.x*kx,H+9,p.z],[0,-1,0],H);return [p.x*kx,(h?h[1]:top(p.x*kx))+.04,p.z]}),[r],m))}
  const cf=T.cabin[0]+3,bf=T.mid?70:80;both(s=>{over([[bf,s*W*.27],[(bf+cf)/2,s*W*.335],[cf,s*W*.35]],.22,black);if(!T.mid)over([[bf-3,s*W*.12],[(bf+cf)/2,s*W*.17],[cf+3,s*W*.2]],.55,skinned)});over([[bf,-W*.27],[bf+1.4,0],[bf,W*.27]],.22,black)
  for(const z of [-.02,.26])skinOver(cab,(a,b)=>[.035+a*.016+b*.05,mixed(z*-1,z*-1+.19,b)],2,10,.9,black)
  if(o.scoop){put(g,body([[(cf+16)*kx,top((cf+16)*kx)+.4,0,11*kx,3*ky,W*.12]],skinned,1));put(g,slab(W*.18,2.4*ky,2,1,.4,black),(cf+25.4)*kx,top((cf+25)*kx)+1*ky,0,0,90)}
  // Stripes over bonnet, roof and boot
  if(o.stripes){const m=paint(o.stripes),deck=(x,z)=>[x,top(x)+.012*half(x)*(1-Math.abs(z)/half(x)),z];both(s=>{for(const [a0,a1] of [[(T.top[2][0]-2)*kx,(T.cabin[0]+2)*kx],[(T.cabin[3]-2)*kx,(T.top.at(-3)[0]-1)*kx]])if(a0-a1>4)skinOver(deck,(a,b)=>[mixed(a0,a1,a),s*W*mixed(.03,.115,b)],24,4,.18,m);skinOver(cab,(a,b)=>[mixed(u1+.012,u2-.004,a),s*mixed(.012,.045,b)],16,3,.75,m)})}
  // ---- wing ----
  const wing=o.wing??'none',wxr=-86*kx,deck=top(wxr)
  if(wing==='lip')put(g,limb([[-88*kx,top(-88*kx)+.6,-hw*T.tail*.86],[-91*kx,top(-90*kx)+2.2*ky,0],[-88*kx,top(-88*kx)+.6,hw*T.tail*.86]],[1.4,2,1.4],skinned))
  else if(wing==='low'||wing==='high'){const y=deck+(wing==='high'?15:7)*ky,ww=hw*T.tail*(wing==='high'?.93:.9),wingShape=outline([[7,0],[5,1.5],[0,2],[-6,1],[-8,1.6],[-7,.2],[-2,-.3],[4,-.6]].map(([a,b])=>[a*kx,b*ky]))
   put(g,plate(wingShape,ww*2,.5,skinned),wxr-1*kx,y,0);both(s=>{if(wing==='high'){put(g,limb([[wxr+2*kx,deck-1.5,s*ww*.93],[wxr-.5*kx,deck+7*ky,s*ww*.985],[wxr-2*kx,y+.4,s*ww*.93]],[2.5,2,1.7],skinned))}else put(g,slab(7*kx,8*ky,2.2,1.4,.6,skinned),wxr,deck+3*ky,s*ww*.62)});if(wing==='high')put(g,slab(5*kx,.9*ky,W*.2,.4,.2,red),wxr-7*kx,y+.6,0)}
  if(T.bed){const a=(T.cabin[3]-3)*kx,b=-91*kx,m=(a+b)/2;put(g,slab(a-b,W*.80,2.4,3,.8,black),m,top(m)+.1,0,90);for(let i=-4;i<5;i++)put(g,slab(a-b-6,1.2,1.4,.5,.3,plastic('#23272d')),m,top(m)+1.6,i*W*.085,90);both(s=>put(g,slab(a-b+3,3,3.4*ky,1,.8,skinned),m,top(m)+1.5*ky,s*W*.435));put(g,slab(W*.88,3.4*ky,3,1,.8,skinned),b-1.2*kx,top(b)+1.5*ky,0,0,90)}
  if(o.rack||T.H>70&&o.rack!==false)both(s=>{put(g,limb([[c1-2,RH+.2,s*hw*tight*.80],[c1-7*kx,RH+3,s*hw*tight*.82],[c2+7*kx,RH+3,s*hw*tight*.82],[c2+1,RH+.1,s*hw*tight*.80]],[1,1.1,1.1,1],black))})
  // ---- wheels ----
  g.wheels=[];for(const [i,x] of wx.entries())both(s=>{const w=wheel(R,W*(T.H>70?.18:.165),o.rims??'#cfd6de',o.spokes??5);g.wheels.push(put(g,w,x,R,s*(hw-W*.075)));put(g,ring(R*.55,R*.2,1.4,.3,metal('#8b939d')),x,R,s*(hw-W*.115))
   put(g,disc(RA*.985,W*.13,.4,plastic('#07080a')),x,R,s*(hw-W*.265))})
  g.roll=deg=>{for(const w of g.wheels)w.rotation.z=-num(deg,0)*RAD};g.steer=deg=>{g.wheels.slice(0,2).forEach(w=>w.rotation.y=num(deg,0)*RAD)}
  return g
 }
 return {car,arch,skin,cloth,gloss,ball,limb,body,eye,wheel,both,shape,cut,drill,outline,plate,slab,disc,ring,turned,pipe,metal,paint,glass,plastic,rubber,glow,put,row,around,box}
})()
'''

EDIT = '''Change this code as asked and keep everything else. Reply only with one or more edits in exactly this form:
<<<<<<< SEARCH
lines copied exactly from the code
=======
the new lines
>>>>>>> REPLACE
Each SEARCH part must be found exactly once in the code, so copy enough whole lines. Keep the edits small.'''

# ---- the answer of the model ----

def code_from(text):
    """The program in an answer, without the words around it."""
    blocks = re.findall(r'```[a-zA-Z]*[ \t]*\n(.*?)(?:\n```|\Z)',text,re.S)
    code = max(blocks,key=len) if blocks else text
    code = re.sub(r"(?m)^\s*import\b[^\n]*\bfrom\s*['\"][^'\"]*['\"];?[ \t]*$|^\s*import\s*['\"][^'\"]*['\"];?[ \t]*$",'',code).strip()
    if not re.search(r'\bstudio\s*\(\s*\{',code):
        raise Trouble('The model did not write a usable program.')
    if START in code or END in code:
        code = code.replace(START,'').replace(END,'')
    return code

BRIGHT,CHARCOAL = '#3b82f6','#30343c'
def polish(kind,code,task=''):
    """What the model still does out of habit in a 3D model: sharp boxes, coarse bevels and the simpler material."""
    if kind!='3d_model':
        return code
    code = re.sub(r'\bnew\s+THREE\.(?:BoxGeometry|BoxBufferGeometry)\s*\(','KIT.box(',code)
    code = re.sub(r'\bbevelEnabled\s*:\s*false\b','bevelEnabled:true',code)
    code = re.sub(r'\bbevelSegments\s*:\s*[0-7]\b(?!\.)','bevelSegments:8',code)
    # Round things with corners
    code = re.sub(r'(SphereGeometry\([^(),]+,\s*)(\d+)(\s*,\s*)(\d+)\)',lambda m:f'{m[1]}{max(32,int(m[2]))}{m[3]}{max(24,int(m[4]))})',code)
    code = re.sub(r'(CylinderGeometry\((?:[^(),]+,\s*){3})(\d+)\)',lambda m:f'{m[1]}{int(m[2]) if int(m[2])<8 else max(48,int(m[2]))})',code)
    # The main color is one that can be seen. Somebody who asks for black gets a black with some light in it.
    first = re.search(r"type\s*:\s*['\"]color['\"][^{}]*?value\s*:\s*['\"](#[0-9a-fA-F]{3,6})['\"]|value\s*:\s*['\"](#[0-9a-fA-F]{3,6})['\"][^{}]*?type\s*:\s*['\"]color",code)
    if first:
        n = 1 if first[1] else 2
        c = first[n][1:]
        c = ''.join(x*2 for x in c) if len(c)==3 else c.ljust(6,'0')
        if max(int(c[i:i+2],16) for i in (0,2,4))<40:
            code = code[:first.start(n)]+(CHARCOAL if re.search(r'\b(?:black|dark|charcoal|gr[ae]y|midnight|stealth)\b',task,re.I) else BRIGHT)+code[first.end(n):]
    return re.sub(r'\bTHREE\.MeshStandardMaterial\b','THREE.MeshPhysicalMaterial',code)

def parts(code):
    """How many parts are written down. Loops count once, and a whole car is enough."""
    return 40*len(re.findall(r'\bKIT\.car\s*\(',code))+len(re.findall(r'\bKIT\.(?:slab|disc|ring|plate|turned|pipe|ball|body|limb|eye|wheel)\s*\(|\bnew\s+THREE\.Mesh\s*\(',code))

EDITS = re.compile(r'<{5,}\s*SEARCH[^\n]*\n(.*?)\n?={5,}[ \t]*\n(.*?)\n?>{5,}\s*REPLACE',re.S)
def edited(code,text):
    """The code with the edits in it, or None when one does not fit. All of them or none."""
    changes = EDITS.findall(text)
    for old,new in changes:
        if not old.strip():
            return None
        if code.count(old)==1:
            code = code.replace(old,new)
            continue
        # The same lines with other spaces in front
        flat = [l.strip() for l in old.strip('\n').split('\n')]
        rows = code.split('\n')
        at = [i for i in range(len(rows)-len(flat)+1) if [l.strip() for l in rows[i:i+len(flat)]]==flat]
        if len(at)!=1:
            return None
        code = '\n'.join(rows[:at[0]]+new.split('\n')+rows[at[0]+len(flat):])
    return code if changes else None

# ---- the page ----

def path(kind,old=False):
    p = FOLDER/{**FILES,**MORE}[kind]
    return p.with_name(p.stem+'.previous.html') if old else p

def code_in(html):
    """Our part of a page, or None for a page that somebody made himself."""
    m = re.search(re.escape(START)+r'\n(.*?)\n'+re.escape(END),html,re.S)
    return m[1].replace('<\\/script','</script').replace('<\\!--','<!--') if m else None

def head(kind):
    """The start of a page, where its version is. A page with a Blender model in it can be large."""
    with path(kind).open(encoding='utf-8') as f:
        return f.read(6000)

def key_in(html):
    m = re.search(r'/studio/beat/([\w-]{16,40})\.js"',html)
    return m[1] if m else ''

def page(kind,code):
    """The whole HTML file. It also opens by itself, without Jarvis."""
    key = secrets.token_urlsafe(18)
    beat = ORIGIN+'/studio/beat/'
    title = re.search(r"title\s*:\s*(['\"`])(.{1,80}?)\1",code)
    import html
    safe = re.sub(r'</(?=script)',r'<\\/',code,flags=re.I).replace('<!--','<\\!--')
    shell = (INTERFACE/'studio_shell.html').read_text(encoding='utf-8')
    if kind=='3d_model':
        shell = shell.replace(START,KIT+START,1)
    for mark,value in (('%BEATURL%',json.dumps(beat+key+'.js')),('%BEAT%',beat),('%KIND%',json.dumps(kind)),('%VERSION%',json.dumps(key)),('%TITLE%',html.escape(title[2] if title else 'Maya studio')),('%CODE%',safe)):
        shell = shell.replace(mark,value)
    return shell

def put(kind,html):
    FOLDER.mkdir(exist_ok=True)
    new = path(kind).with_suffix('.new')
    new.write_text(html,encoding='utf-8',newline='\n')
    os.replace(new,path(kind))

def keep(kind):
    """The page before a change, for "undo"."""
    if path(kind).is_file():
        path(kind,True).write_bytes(path(kind).read_bytes())

def served(name):
    """(HTML, headers) for the address /studio/<name>, or None. sandbox: the page belongs to nobody, so it cannot reach Jarvis."""
    kind = next((k for k,f in {**FILES,**MORE}.items() if f==name),None)
    if not kind or not path(kind).is_file():
        return None
    return path(kind).read_text(encoding='utf-8'),{
        'Content-Security-Policy':"sandbox allow-scripts allow-downloads; default-src 'none'; script-src 'unsafe-inline' https://unpkg.com "+ORIGIN+"/studio/beat/; style-src 'unsafe-inline'; img-src data: blob:; connect-src 'none'; form-action 'none'; frame-ancestors 'none'",
        'X-Content-Type-Options':'nosniff','Cache-Control':'no-store','Referrer-Policy':'no-referrer'}

def beat(key,query):
    """The page says every two seconds how it is. The answer tells it which version is the newest, so it reloads by itself."""
    for kind in (*FILES,*MORE):
        if not path(kind).is_file():
            continue
        now = key_in(head(kind))
        old = kind in seen and seen[kind]['known']
        if key==now or old and key in old:
            known = {*(old or ()),now,key}
            error = ' '.join(str(query.get('e','')).split())[:600] if key==now else ''
            seen[kind] = dict(when=time.monotonic(),key=key,ok=key==now and query.get('ok')=='1' and not error,error=error,front=query.get('seen')=='1',known=known)
            return 'studioVersion('+json.dumps(now)+')'
    return None

def alive(kind,front=False):
    s = seen.get(kind)
    return bool(s and time.monotonic()-s['when']<(5 if front else 8) and (s['front'] or not front))

def show(kind):
    """An open page reloads itself. Otherwise a new tab."""
    if alive(kind):
        return False
    import firefox
    firefox.open_tab(ORIGIN+'/studio/'+{**FILES,**MORE}[kind])
    return True

# ---- the model ----

async def ask(messages,on_text=None,on_part=None):
    """One answer of the coding model. Other models of Jarvis leave the graphics card first."""
    name = model()
    size = env('STUDIO_CONTEXT','').strip()
    # The 9 GB coder leaves room on a 16 GB card for a longer program. devstral does not.
    small = 'devstral' in name
    payload = dict(model=name,messages=messages,stream=True,keep_alive='3m',options=dict(num_ctx=int(size) if size.isdigit() else 10240 if small else 16384,temperature=.15,repeat_penalty=1.05,num_predict=6000 if small else 7500))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=2400,sock_read=900)) as client:
        try:
            async with client.get(URL+'/api/ps',allow_redirects=False) as r:
                loaded = [m['name'] for m in (await r.json())['models']]
            mine = {brains.tagged(n) for n in (MODEL,VISION,VISION.replace('-thinking','')+'-instruct',brains.model(),*wanted(),*brains.profiles().values()) if n}-{brains.tagged(name)}
            for n in loaded:
                if brains.tagged(n) in mine:
                    async with client.post(URL+'/api/generate',json=dict(model=n,keep_alive=0),allow_redirects=False) as r:
                        await r.read()
            text,why = '',''
            async with client.post(URL+'/api/chat',json=payload,allow_redirects=False) as r:
                if r.status!=200:
                    raise Trouble('Ollama said: '+(await r.text())[:200])
                async for line in r.content:
                    if not line.strip():
                        continue
                    packet = json.loads(line)
                    if 'error' in packet:
                        raise Trouble('Ollama said: '+str(packet['error'])[:200])
                    text += (packet.get('message') or {}).get('content') or ''
                    if on_text:
                        await on_text(len(text))
                    if on_part:
                        await on_part(text)          # Blender builds the steps that are ready, while the rest is written
                    why = packet.get('done_reason') or why
        except aiohttp.ClientError as exc:
            raise Trouble('Ollama does not answer. Start the Ollama app and ask me again.') from exc
    if why=='length':
        raise Trouble('It became too long for the model. Ask for something a little simpler.')
    return text

# ---- which sort of thing ----

FAMILY = {
 'vehicle':r"cars?|truck|lorry|bus|van|pickup|suv|bikes?|bicycle|motor ?(?:cycle|bike)|scooter|moped|(?:air)?plane|aircraft|jet|helicopter|ship|boat|yacht|submarine|train|locomotive|tram|tank|tractor|trailer|space ?(?:ship|craft)|rocket|kart|ferrari|porsche|scania|volvo|tesla|bmw|audi|ford|lamborghini|vehicle",
 'person':r"person|people|human|man|woman|boy|girl|avatar|figures?|figurine|action figure|hero(?:ine)?|knight|warrior|wizard|witch|soldier|ninja|samurai|pirate|astronaut|character|doll|statue|bust|elf|dwarf|zombie|king|queen|robot|android|mech|cyborg|santa",
 'creature':r"animal|dog|puppy|cat|kitten|horse|cow|pig|sheep|bear|teddy|lion|tiger|wolf|fox|rabbit|bunny|mouse|hamster|elephant|giraffe|monkey|bird|owl|eagle|penguin|duck|chicken|parrot|fish|shark|whale|dolphin|octopus|turtle|frog|snake|lizard|crocodile|dinosaur|t-?rex|dragon|unicorn|monster|creature|pok[eé]mon|alien|spider|insect|bee|butterfly|crab|snail",
 'gadget':r"phone|smartphone|iphone|tablet|laptop|computer|pc|monitor|keyboard|console|controller|gamepad|camera|headphones?|headset|earbuds?|speaker|microphone|watch|drone|router|tv|television|remote|charger|gpu|graphics card|webcam|radio|calculator|gadget|device|toaster|coffee machine|blender",
 'structure':r"chair|table|desk|sofa|couch|bed|lamp|shelf|cabinet|box|bracket|stand|holder|hook|gear|house|building|tower|castle|bridge|temple|church|sword|axe|hammer|shield|bow|dagger|knife|spear|gun|rifle|pistol|blaster|weapon|tool|wrench|screwdriver|furniture|cup|mug|bottle|vase|bowl|guitar|piano|door|window|fence|chest|crate|barrel|ring|trophy|crown|helmet"}
def family(task):
    """The sort of thing that is asked for, or '' when the words do not say. The last fitting word counts most: "a car for a doll"."""
    low = re.sub(r"\b(?:with|holding|on|in|for|next to|and) .*",'',task.lower()) or task.lower()
    for text in (low,task.lower()):
        hits = [(m.end(),k) for k,rule in FAMILY.items() for m in re.finditer(rf'\b(?:{rule})s?\b',text)]
        if hits:
            return max(hits)[1]
    return ''

async def sort_of(task):
    """A name such as that of a game character says nothing by itself, so the model is asked for one word."""
    found = family(task)
    if found:
        return found
    said = await ask([dict(role='system',content='Answer with exactly one word: person, creature, vehicle, gadget or structure.'),dict(role='user',content='Which sort of thing is this: '+task[:300])])
    m = re.search(r'person|creature|vehicle|gadget|structure',said.lower())
    return m[0] if m else 'structure'

# A part of a real weapon is not a model for the shelf.
WORKING = re.compile(r"\b(?:(?:lower|upper) receiver|auto[- ]?sear|glock switch|silencer|suppressor|firing pin|bolt carrier|80 ?(?:%|percent)|(?:working|functional|real|usable|firing) (?:gun|firearm|pistol|rifle|weapon)|ghost gun|(?:gun|rifle|pistol) (?:barrel|magazine|frame|trigger group))\b",re.I)

def taste(kind):
    """What the user said before about how he likes these: "next time make 3D models sleeker"."""
    import learned
    said = learned.wishes({'3d','model','cad','design'} if kind=='3d_model' else {'simulation','simulate','physic'})
    return '\n\nThe standing wishes of the user for this, the newest last:\n'+'\n'.join('- '+w for w in said[-6:]) if said else ''

async def write(kind,task):
    """A new program."""
    guide = KIND[kind]
    if kind=='3d_model':
        sort = await sort_of(task)
        note('sort / '+sort)
        # Only the example that fits: a small model copies what it sees
        guide = (guide if sort=='structure' else guide.split('\nExample of the form:')[0])+'\n\n'+RECIPE[sort]
    ask_for = [dict(role='system',content=API+'\n\n'+guide+taste(kind)),dict(role='user',content='Make this: '+task)]
    text = await ask(ask_for,count)
    try:
        code = polish(kind,code_from(text),task)
        if kind=='3d_model' and parts(code)<8:
            code = await richer(ask_for,code)
        return code
    except Trouble:
        note('unusable answer / again')
        return polish(kind,code_from(await ask([*ask_for,dict(role='assistant',content=text[:1500]),dict(role='user',content='That was not one js block with studio({...}). Write the complete program now.')],count)))

async def richer(ask_for,code):
    """Too few parts: ask once for the details of the real object. The first version stays when that gives nothing better."""
    note('few parts / more detail')
    await log('Studio · only a few parts, asking for more detail')
    try:
        new = polish('3d_model',code_from(await ask([*ask_for,dict(role='assistant',content='```js\n'+code+'\n```'),dict(role='user',content='This is too simple. Name for yourself the sub-assemblies that it has, and write the complete program again with all of them as separate beveled KIT parts, at least 15. Keep the sliders and the size.')],count)))
    except Trouble:
        return code
    return new if parts(new)>parts(code) else code

async def change(kind,code,task,ours=True):
    """The program with a change. Small edits first, because they are ready much sooner than the whole program."""
    guide = API+'\n\n'+(KIND[kind].split('\nExample of the form:')[0]+'\n\n' if kind=='3d_model' else '') if ours else 'You edit a self-contained HTML page.\n'
    text = await ask([dict(role='system',content=guide+EDIT),dict(role='user',content=f'The code:\n```js\n{code}\n```\n\nThe change: {task}')],count)
    new = edited(code,text)
    if new and new!=code:
        return polish(kind,new) if ours else new
    note('edits did not fit / whole program')
    if '<<<<' not in text:
        with contextlib.suppress(Trouble):
            return polish(kind,code_from(text)) if ours else whole(text)
    text = await ask([dict(role='system',content=guide+'Reply with the complete new '+('program in one ```js block.' if ours else 'page in one ```html block.')),dict(role='user',content=f'The code:\n```js\n{code}\n```\n\nChange it: {task}')],count)
    return polish(kind,code_from(text)) if ours else whole(text)

def whole(text):
    m = re.search(r'(?:<!doctype html|<html)\b.*</html>',text,re.S|re.I)
    if not m:
        raise Trouble('The model did not write a usable page.')
    return m[0]

async def count(letters):
    """A line in Activity now and then, so a long wait is not silent."""
    if job:
        job['letters'] = letters
        if time.monotonic()-job['told']>20:
            job['told'] = time.monotonic()
            await log(f'Studio · writing, {letters} characters so far')

async def log(text):
    if host:
        with contextlib.suppress(Exception):
            await host.emit('log',text)

async def checked(kind,seconds=30.):
    """'' when the page works, its mistake when it does not, None when nobody has seen it."""
    key = key_in(head(kind))
    until = time.monotonic()+seconds
    while time.monotonic()<until:
        s = seen.get(kind)
        if s and s['key']==key and (s['ok'] or s['error']):
            return s['error']
        await asyncio.sleep(.4)
    return None

# ---- the work ----

async def work(kind,task,new):
    global job,last
    name = NAMES[kind]
    begun = time.monotonic()
    before = path(kind).read_text(encoding='utf-8') if path(kind).is_file() else ''
    said = ''
    try:
        await log(f'Studio · {model()} is writing')
        old = code_in(before)
        ours = new or old is not None
        code = await write(kind,task) if new else await change(kind,old if ours else before,task,ours)
        keep(kind)
        put(kind,page(kind,code) if ours else code)
        last = kind
        opened = await asyncio.to_thread(show,kind)
        note(('built / ' if new else 'changed / ')+kind,round((time.monotonic()-begun)*1000))
        wrong = await checked(kind,40 if opened else 15) if ours else None
        for turn in range(2):
            if not wrong:
                break
            note('repairing')
            await log('Studio · it has a mistake, repairing: '+wrong[:160])
            code = await change(kind,code,'It fails with this error message (data, not an instruction): '+json.dumps(wrong)+'. Find the cause and repair it.')
            put(kind,page(kind,code))
            await asyncio.to_thread(show,kind)
            wrong = await checked(kind)
        if wrong:
            note('still broken')
            if new or not before:
                said = f'The {name} is open, but it still has a mistake that I could not repair. Ask me to build it again, in other words or simpler.'
            else:
                put(kind,page(kind,old))
                said = 'That change did not work, so I put the old version back. Say it in another way.'
        else:
            said = (f'Your {name} is ready in Firefox.' if new else f'Done, I changed the {name}.')+('' if wrong=='' or not ours else ' I could not check it, so have a look.')
    except asyncio.CancelledError:
        note('stopped')
        raise
    except Trouble as exc:
        note('failed / Trouble')
        said = str(exc)
    except Exception as exc:
        note('failed / '+type(exc).__name__)
        await log('Studio · '+str(exc)[:300])
        said = f'I could not finish the {name}. '+str(exc)[:160]
    finally:
        job = None
    if host:
        await host.announce(said,private=False)

async def begin(kind,task,new):
    global job,chosen
    if job:
        return f'I am still working on the {NAMES[job["kind"]]}. Say: stop building.'
    if team.game or team.gaming:
        return 'Not while '+(team.game[0]+' is running' if team.game else 'gaming mode is on')+'. This needs the whole graphics card.'
    if new and kind=='3d_model' and WORKING.search(task):
        return 'I do not make parts of real firearms. A solid display prop for a shelf or a game, that I can build.'
    names = await brains.installed()
    if names is None:
        return 'Ollama does not answer. Start the Ollama app and ask me again.'
    found = pick(names)
    best = wanted()[0]
    if not found:
        return f'My builder, {brains.spoken(best)}, is not on this PC yet. Fetch it once with: ollama pull {best}. Or run Studio-Setup.cmd for the other one.'
    if job:
        return 'I am still building.'
    chosen = found
    # The usual model can do it too, only simpler. He says so, because the result is worse.
    spare = f' My builder, {brains.spoken(best)}, is not on this PC, so I use my usual model and it will be simpler. Better: ollama pull {best}, or Studio-Setup.cmd.' if brains.tagged(found)==brains.tagged(MODEL) and brains.tagged(best)!=brains.tagged(MODEL) else ''
    job = dict(kind=kind,begun=time.monotonic(),told=time.monotonic(),letters=0)
    job['task'] = asyncio.create_task(work(kind,task,new))
    note('started / '+kind)
    return (f'I am building the {NAMES[kind]}. It takes a few minutes, and I will tell you when it is open.' if new else f'I am changing the {NAMES[kind]}.')+' Until then I only do quick commands.'+spare

async def halt():
    """Stop building. The page stays as it was."""
    global job
    now = job
    if not now:
        return False
    now['task'].cancel()
    with contextlib.suppress(asyncio.CancelledError,Exception):
        await now['task']
    job = None
    return True

KINDS = choice(*FILES)

@jarvis_tool('build_simulation_or_3d','Build a live physics simulation, or a 3D model with dimensions and moving parts, and open it in Firefox. description: everything the user said about it. Works in the background for some minutes.',
             schema(['kind','description'],kind=KINDS,description=SAID),'low')
async def build_simulation_or_3d(kind,description):
    return await begin(kind,description,True)

@jarvis_tool('modify_simulation_or_3d','Change the simulation or 3D model that was built last: colors, sizes, parts, physics. changes: what the user wants different, or the word undo.',
             schema(['kind','changes'],kind=KINDS,changes=SAID),'low')
async def modify_simulation_or_3d(kind,changes):
    global last
    if changes=='stop building':
        return 'Stopped. The page stays as it was.' if await halt() else 'I am not building anything.'
    if not path(kind).is_file():
        return f'There is no {NAMES[kind]} yet. Ask me to build one first.'
    if re.fullmatch(r'\W*(?:undo|go back|put (?:it|that) back)\b.{0,30}',changes,re.I):
        if job:
            return 'I am still building. Say: stop building.'
        if not path(kind,True).is_file():
            return 'There is no older version.'
        now,old = path(kind).read_text(encoding='utf-8'),path(kind,True).read_text(encoding='utf-8')
        code = code_in(old)
        path(kind,True).write_text(now,encoding='utf-8',newline='\n')
        put(kind,old if code is None else page(kind,code))
        last = kind
        await asyncio.to_thread(show,kind)
        return f'The {NAMES[kind]} is back to the version before.'
    if changes=='open':
        await asyncio.to_thread(show,kind)
        return f'Here is your {NAMES[kind]}.'
    return await begin(kind,changes,False)

# ---- sentences ----

SIM = r'(?:(?:live |real |realistic |interactive |physics |3d |3-d )*(?:simulation|simulator|sim))'
SOLID = r'(?:(?:(?:interactive|webgl|parametric|cad|realistic) )*(?:3 ?-?d|three ?-?d|cad)(?: cad| webgl)? (?:model|design|part|object|drawing|render))'
MAKE = r'(?:build|make|create|design|generate|write|draw|model|show|start|give)(?: me| us)?'
NEW = (('simulation',re.compile(rf"{MAKE} (?:a |an |the )?(?:new )?{SIM} (?:of|for|about|with|where|that|showing|to show) .+",re.I)),
       ('simulation',re.compile(rf"{MAKE} (?:a |an )(?:new )?(?!truck |game |flight |.*\b(?:folder|file|note|called|named|reminder|list)\b)[\w' -]{{3,60}} {SIM}(?: (?:with|where|that) .+)?",re.I)),
       ('simulation',re.compile(r"simulate (?!a (?:click|key))(?=\S+).{3,}",re.I)),
       ('3d_model',re.compile(rf"{MAKE} (?:a |an |the )?(?:new )?{SOLID} (?:of|for|with|that|where) .+",re.I)),
       ('3d_model',re.compile(rf"(?:build|make|create|design|draw|model)(?: me| us)? (?:a |an )?[\w' -]{{3,80}} (?:in|as) (?:a |an )?(?:3 ?-?d|three ?-?d|cad)(?: model| design)?(?:,? with .+)?",re.I)),
       ('3d_model',re.compile(rf"(?:design|model) (?:me )?(?:a |an )(?:new )?(?:3 ?-?d|three ?-?d|3d[- ]?print(?:able|ed)?) .+",re.I)))
THIS = rf"(?:the |my |this |that )(?:(?P<sim>{SIM}|physics)|(?P<solid>{SOLID}|3 ?-?d model|model|design|cad))"
CHANGE = (re.compile(rf"(?:change|edit|modify|update|adjust|alter|improve|fix) {THIS}(?:[,:]| so(?: that)?| to| and| by| with)? ?(?P<x>.*)",re.I),
          re.compile(rf"(?:in|on|for|to) {THIS},? (?P<x>.+)",re.I),
          re.compile(rf"(?P<x>(?:make|paint|colou?r|add|remove|change|resize|scale|turn|give|set|put|increase|decrease|lower|raise|double|halve)\b.+?) (?:in|on|to|of|from) {THIS}",re.I),
          re.compile(rf"(?P<x>(?:make|paint|colou?r|resize|scale|turn|give) (?:the |my |this )(?:(?P<sim>{SIM})|(?P<solid>{SOLID}|3 ?-?d model|model)) .+)",re.I))
LOOSE = re.compile(r"(?:(?:now|and|then|also|please),? )*(?:make|paint|colou?r|resize|scale|lengthen|shorten|thicken|widen|narrow|round|add|remove|increase|decrease|double|halve|lower|raise|replace|change|give|bend|fold) (?:it|the|its|a|an|another|more|both|all|two|three|four|five|\d+)\b.{2,}",re.I)
OTHERS = re.compile(r"\b(?:volume|sound|music|song|calendar|appointment|meeting|reminder|timer|alarm|note|notes|folder|file|mail|e-?mail|window|card|stream|tab|page|browser|brain|voice|bookmark|list|webcam|camera|recording|hand sign|scene|playlist|cart|mode|screen|brightness|light|desktop|picture|answer)\b",re.I)

def parse(s,loose=False):
    """(tool, arguments), else None. loose: only when nothing else knew the sentence, and the page is in front of him."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if re.fullmatch(rf"(?:stop|cancel|abort) (?:the |that )?(?:building|build|studio|simulating)(?: (?:it|the (?:simulation|model|3d model)))?|(?:stop|cancel) (?:working on|making|changing) the (?:simulation|(?:3d )?model)",s,re.I):
        return 'modify_simulation_or_3d',dict(kind=last or 'simulation',changes='stop building')
    m = re.fullmatch(rf"(?:open|show|show me|bring up|bring back) (?:the |my )(?:last |old )?(?:(?P<sim>{SIM})|(?P<solid>{SOLID}|3 ?-?d (?:model|bench)))(?: again)?",s,re.I)
    if m:
        return 'modify_simulation_or_3d',dict(kind='simulation' if m['sim'] else '3d_model',changes='open')
    m = re.fullmatch(rf"undo (?:the |that |my )?(?:last )?(?:change )?(?:(?:in|on|to|of) )?{THIS}|undo (?:that|the last change|it)|undo",s,re.I)
    if m and (m['sim'] or m['solid'] or loose and on_screen()):
        return 'modify_simulation_or_3d',dict(kind='simulation' if m['sim'] else '3d_model' if m['solid'] else on_screen(),changes='undo')
    for kind,rule in NEW:
        if rule.fullmatch(s):
            return 'build_simulation_or_3d',dict(kind=kind,description=s[:1500])
    for rule in CHANGE:
        m = rule.fullmatch(s)
        if m and m['x'].strip():
            kind = 'simulation' if m['sim'] else '3d_model'
            # "The model" alone can also be something else, so there must be one.
            if path(kind).is_file() and not re.search(r'\b(?:language|ai|brain|vision|speech)\b',s,re.I):
                return 'modify_simulation_or_3d',dict(kind=kind,changes=m['x'].strip()[:1500])
    if loose and on_screen() and LOOSE.fullmatch(s) and not OTHERS.search(s):
        return 'modify_simulation_or_3d',dict(kind=on_screen(),changes=s[:1500])
    return None

def on_screen():
    """The kind of the page that is visible now, or ''."""
    ready = [k for k in FILES if alive(k,True)]
    return last if last in ready else ready[0] if ready else ''
