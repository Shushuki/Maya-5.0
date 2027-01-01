"""The part of the Blender connection that runs inside Blender. Jarvis itself only uses check().

jk is a toolbox over the real Blender tools (Bevel, Mirror, Subdivision Surface, Remesh, Boolean, curves with bevel depth, Principled BSDF), because
a small model that writes bpy by itself makes many mistakes in it. One Blender unit is one millimeter, Z is up, and the front looks to -Y.
Used in two ways: blender --background --python blender_side.py -- job.json, and by setup/jarvis_live_bridge.py in an open window (Live, below).
"""
import ast
import json
import math
import os
import random
import re
import struct
import sys
import tempfile
import time
import traceback
import types

# ---- what a program from the model may do ----

MAY_IMPORT = ('bpy','bmesh','math','random','mathutils','colorsys')
BLOCKED = frozenset('''exec eval compile open input getattr setattr delattr vars globals locals __import__ breakpoint memoryview exit quit help object super type classmethod staticmethod'''.split())
# Names after a dot, whatever stands before it: files, programs, settings, add-ons, handlers, and other Blender files
NOT_AFTER_DOT = frozenset('''wm window_manager preferences script text texts texteditor console image images sound sounds sequencer movieclip movieclips libraries library fonts font_open volumes cache_files
 import_scene export_scene import_mesh export_mesh import_curve import_anim export_anim import_image file filepath filepath_raw directory load load_from_file save save_as save_render save_as_mainfile write open_mainfile
 as_module as_string from_string handlers timers driver_add driver_namespace register_class register_module unregister_class utils path extensions addon render_render app msgbus open_url url_open run_script script_file
 ptcache fluid drivers expression frame_change_pre rigidbody cloud os sys subprocess modules builtins loader spec'''.split())
# In an open window the things of the user stay as they are
NOT_LIVE = frozenset('remove delete batch_remove orphans_purge clear_geometry read_homefile read_factory_settings purge user_clear'.split())

def check(code,live=False):
    """'' when the program only builds, else what is wrong with it. It is read before it runs, and Blender runs it without files, network or other programs in reach."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f'SyntaxError: {exc.msg} (line {exc.lineno})'
    for n in ast.walk(tree):
        at = f' (line {getattr(n,"lineno",0)})'
        if isinstance(n,ast.Import):
            for a in n.names:
                if a.name.split('.')[0] not in MAY_IMPORT or a.name.startswith('bpy.') or a.asname:
                    return f'import {a.name} is not allowed. bpy, bmesh, math, random, mathutils and jk are there already'+at
        elif isinstance(n,ast.ImportFrom):
            if n.level or (n.module or '').split('.')[0] not in ('math','random','mathutils','colorsys'):
                return f'from {n.module} import is not allowed. bpy, bmesh, math, random, mathutils and jk are there already'+at
        elif isinstance(n,ast.Attribute):
            if n.attr.startswith('_') or n.attr in NOT_AFTER_DOT or live and n.attr in NOT_LIVE:
                return f'.{n.attr} is not allowed here. Only build objects; the scene is already empty and exporting happens afterwards'+at
        elif isinstance(n,ast.keyword) and re.search('file|director|path',n.arg or ''):
            return f'{n.arg}= is not allowed here'+f' (line {n.value.lineno})'
        elif isinstance(n,ast.Name) and (n.id in BLOCKED or n.id.startswith('__') and n.id!='__name__'):
            return f'{n.id} is not allowed'+at
        elif isinstance(n,(ast.AsyncFunctionDef,ast.Await)):
            return 'async is not allowed'+at
        elif isinstance(n,ast.While) and isinstance(n.test,ast.Constant) and n.test.value:
            return 'an endless loop is not allowed'+at
    return ''

# ---- shapes as plain numbers: these need no Blender, so they can be tested ----

def smooth(pts):
    """A curve through points that never swings past them."""
    p = sorted(pts)
    n = len(p)
    d = [(p[i+1][1]-p[i][1])/(p[i+1][0]-p[i][0]) for i in range(n-1)]
    m = [d[0] if i==0 else d[-1] if i==n-1 else 0 if d[i-1]*d[i]<=0 else 2*d[i-1]*d[i]/(d[i-1]+d[i]) for i in range(n)]
    def at(x):
        x = max(p[0][0],min(p[-1][0],x))
        i = 0
        while i<n-2 and x>p[i+1][0]:
            i += 1
        h = p[i+1][0]-p[i][0]
        t = (x-p[i][0])/h
        a,b = t*t,t*t*t
        return (2*b-3*a+1)*p[i][1]+(b-2*a+t)*h*m[i]+(3*a-2*b)*p[i+1][1]+(b-a)*h*m[i+1]
    return at

def volume(verts,faces):
    total = 0.
    for f in faces:
        a = verts[f[0]]
        for i in range(1,len(f)-1):
            b,c = verts[f[i]],verts[f[i+1]]
            total += a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
    return total/6

def outward(verts,faces):
    return verts,([f[::-1] for f in faces] if volume(verts,faces)<0 else faces)

def rings(rows):
    """A closed skin over rings with the same number of points."""
    n = len(rows[0])
    verts = [tuple(p) for r in rows for p in r]
    faces = [(i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k) for i in range(len(rows)-1) for k in range(n)]
    for i,flip in ((0,True),(len(rows)-1,False)):
        c = len(verts)
        verts.append(tuple(sum(p[j] for p in rows[i])/n for j in range(3)))
        for k in range(n):
            a,b = i*n+k,i*n+(k+1)%n
            faces.append((c,b,a) if flip else (c,a,b))
    return outward(verts,faces)

def through(points,n):
    """n+1 places on a smooth line through the points."""
    p = [tuple(map(float,q)) for q in points]
    if len(p)<2:
        p.append((p[0][0],p[0][1],p[0][2]+.1))
    out = []
    for k in range(n+1):
        u = k/n*(len(p)-1)
        i = min(len(p)-2,int(u))
        t = u-i
        a,b,c,d = p[max(0,i-1)],p[i],p[i+1],p[min(len(p)-1,i+2)]
        out.append(tuple(.5*(2*b[j]+(c[j]-a[j])*t+(2*a[j]-5*b[j]+4*c[j]-d[j])*t*t+(3*b[j]-a[j]-3*c[j]+d[j])*t**3) for j in range(3)))
    return out

def unit(v):
    l = math.sqrt(sum(q*q for q in v)) or 1
    return tuple(q/l for q in v)

def cross(a,b):
    return a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]

def tube(points,radii,sides=14):
    """A bar with round ends that gets thicker and thinner."""
    radii = list(radii) if isinstance(radii,(list,tuple)) else [radii]
    n = max(6,min(40,(len(points)-1)*7))
    line = through(points,n)
    def r(u):
        k = u*(len(radii)-1)
        i = min(len(radii)-1,int(k))
        j,e = min(len(radii)-1,i+1),k-i
        e = e*e*(3-2*e)
        return max(.02,radii[i]*(1-e)+radii[j]*e)
    way = [unit([line[min(n,i+1)][j]-line[max(0,i-1)][j] for j in range(3)]) for i in range(n+1)]
    side = unit(cross(way[0],(0,0,1) if abs(way[0][2])<.9 else (1,0,0)))
    rows = []
    def ring(o,a,b,q):
        rows.append([tuple(o[j]+(a[j]*math.cos(t)+b[j]*math.sin(t))*q for j in range(3)) for t in (k/sides*math.tau for k in range(sides))])
    for i in range(n+1):
        side = unit([side[j]-way[i][j]*sum(side[m]*way[i][m] for m in range(3)) for j in range(3)])
        up = cross(way[i],side)
        q = r(i/n)
        ends = [(-math.sin(t),math.cos(t)) for t in (1.35,.9,.45)] if i==0 else []
        for s,c in ends:
            ring([line[i][j]+way[i][j]*s*q for j in range(3)],side,up,c*q)
        ring(line[i],side,up,q)
        for s,c in ([(math.sin(t),math.cos(t)) for t in (.45,.9,1.35)] if i==n else []):
            ring([line[i][j]+way[i][j]*s*q for j in range(3)],side,up,c*q)
    return rings(rows)

def egg(rx,ry,rz,n=32,m=16):
    verts = [(0,0,-rz)]+[(rx*math.cos(k/n*math.tau)*math.cos(a),ry*math.sin(k/n*math.tau)*math.cos(a),rz*math.sin(a)) for a in (-math.pi/2+i/m*math.pi for i in range(1,m)) for k in range(n)]+[(0,0,rz)]
    top = len(verts)-1
    faces = [(0,1+(k+1)%n,1+k) for k in range(n)]+[(1+i*n+k,1+i*n+(k+1)%n,1+(i+1)*n+(k+1)%n,1+(i+1)*n+k) for i in range(m-2) for k in range(n)]+[(top,1+(m-2)*n+k,1+(m-2)*n+(k+1)%n) for k in range(n)]
    return outward(verts,faces)

def block(w,d,h):
    verts = [(x*w/2,y*d/2,z*h/2) for x in (-1,1) for y in (-1,1) for z in (-1,1)]
    return outward(verts,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])

def prism_shape(outline,depth):
    """A flat drawing in X and Z, made as deep as wanted in Y."""
    n = len(outline)
    verts = [(x,s*depth/2,z) for s in (-1,1) for x,z in outline]
    return outward(verts,[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(k,(k+1)%n+0,(k+1)%n+n,k+n)[::-1] for k in range(n)])

def turned(profile,n=64):
    """Turned around Z: [[radius,z],...]."""
    p = [[max(0.,float(r)),float(z)] for r,z in profile]
    p = [q for i,q in enumerate(p) if not i or q!=p[i-1]]
    rows = [[(max(r,.002)*math.cos(k/n*math.tau),max(r,.002)*math.sin(k/n*math.tau),z) for k in range(n)] for r,z in p]
    return rings(rows)

def rounded_outline(w,h,r,n=8):
    r = max(.01,min(r,w/2*.999,h/2*.999))
    return [(cx+r*math.cos(t),cz+r*math.sin(t)) for cx,cz,a in ((w/2-r,h/2-r,0),(-w/2+r,h/2-r,1),(-w/2+r,-h/2+r,2),(w/2-r,-h/2+r,3)) for t in ((a+k/n)*math.pi/2 for k in range(n+1))]

def spline_outline(points,n=10):
    """A closed smooth outline through [x,z] points."""
    p = [(q[0],q[1],0.) for q in points]
    m = len(p)
    out = []
    for i in range(m):
        out += [(q[0],q[1]) for q in through([p[i-1],p[i],p[(i+1)%m],p[(i+2)%m]],3*n)[n:2*n]]
    return out

# ---- an animal or small monster out of a few words about it ----

TRAITS = dict(stance=('sits','stands','upright'),ears=('none','pointed','round','long','floppy'),wings=('none','bat','feathers'),tail=('none','thin','thick','bushy','short'),snout=('none','short','long','beak'),horns=('none','small','large','one'),spikes=('no','yes'),mane=('no','yes'),feet=('paws','claws','hooves'))
def anatomy(stance='sits',body='#6f8f5a',belly='#e8dcb8',accent='#4a3b2c',eyes='#c98a1b',ears='none',wings='none',tail='thin',snout='short',horns='none',spikes='no',mane='no',feet='paws',head=1.2,plump=1.,tall=100.,wing=''):
    """(forms, where things are). A form is (kind, its numbers, color, name). It looks to -Y and stands on Z=0. About 100 high here; tall changes that at the end."""
    p,out = max(.65,min(1.5,float(plump))),[]
    put = lambda kind,data,color,name:out.append((kind,data,color,name))
    both = (('left',-1),('right',1))
    def row(places,sizes,n=16):
        """Balls so close together that they become one soft form. sizes: three numbers for each place."""
        line,size = through(places,n),through(sizes,n)
        return [[*a,*b] for a,b in zip(line,size)]
    R = {'sits':18.,'stands':15.,'upright':18.}[stance]*max(.75,min(1.6,float(head)))
    if stance=='stands':
        long = 1.12
        torso = [[0,-17*long,42,14*p,14,14.5*p],[0,3,42,14.5*p,19*long,14*p],[0,21*long,43,14*p,13,14*p]]
        hy,hz = -33*long-R*.25,62+R*.35
        neck = [[0,-24*long-(k/4)*(9*long-1),48+k/4*(hz-R*.4-48),(11.5-k*.9)*p**.5,11-k*.8,11-k*.6] for k in range(5)]
        back = [(-22*long,62),(-8,57+14*(p-1)),(8,57+14*(p-1)),(24*long,56+14*(p-1))]
        end,wing = (0,32*long,46),(9*p,-10,54)
        chest = [0,-20*long-2.6,37,10*p,13,12*p]
    elif stance=='sits':
        torso = [[0,6,25,19*p,19*p,24],[0,1,44,15.5*p,14.5*p,18],[0,-1,56,11.5*p**.5,11*p**.5,11]]
        hy,hz = -5-R*.12,58+R*.72
        neck,back = [],[(10.5*p**.5,62),(16*p,49),(23.5*p,34),(25*p,20)]
        end,wing = (0,18*p,9),(8*p,9*p,47)
        chest = [0,1-3.6*p,34,13.5*p,14*p,22]
    else:
        torso = [[0,3,32,20*p,18*p,22],[0,1,50,15.5*p,14*p,17],[0,0,61,11*p**.5,10.5*p**.5,10]]
        hy,hz = -3-R*.1,63+R*.74
        neck,back = [],[(10*p**.5,66),(15*p,54),(20*p,41),(20.5*p,28)]
        end,wing = (0,17*p,20),(8*p,9*p,52)
        chest = [0,3-4.2*p,38,14*p,14.6*p,20]
    limbs = []
    if stance=='sits':
        torso += [[s*14*p,4,13,9.5,15,12.5] for _,s in both]
        limbs = [(f'Front leg {n}',[(s*9*p,-7,42),(s*10.5*p,-12.5*p**.3,24),(s*10*p,-15,6)],[6.6,5.4,4.8],(s*10*p,-18,4)) for n,s in both]+[(f'Back foot {n}',None,None,(s*17.5*p,-9,4.4)) for n,s in both]
    elif stance=='stands':
        for word,y in (('Front',-18*long),('Back',21*long)):
            back_leg = word=='Back'
            limbs += [(f'{word} leg {n}',[(s*8.5*p,y,40),(s*9.5*p,y+(3 if back_leg else 0),22),(s*9.5*p,y+(1 if back_leg else -1),5)],[9 if back_leg else 8,5.6,4.6],(s*9.5*p,y-3,3.8)) for n,s in both]
    else:
        limbs = [(f'Leg {n}',[(s*10*p,2,24),(s*12.5*p,-1,14),(s*12.5*p,0,5)],[10,8,6.4],(s*12.5*p,-5,4.6)) for n,s in both]
        if wings!='feathers':
            arms = [(f'Arm {n}',[(s*13*p,-2,55),(s*20.5*p,-9,45),(s*18*p,-19,41)],[5.4,4.6,3.9]) for n,s in both]
            for n,points,radii in arms:
                put('limb',(points,radii),'body',n)
                put('ball',(4.9,5.2,4.7,points[-1]),'body',n.replace('Arm','Hand'))
    skull = [[0,hy,hz,R,R*.95,R*.92]]
    if snout!='none':
        skull += [[s*R*.36,hy-R*.42,hz-R*.3,R*.5,R*.48,R*.44] for _,s in both]
    tip = hy-R*.95                                       # how far the face comes to the front
    if snout=='short':
        skull += [[0,hy-R*.78,hz-R*.27,R*.5,R*.5,R*.36]]
        tip = hy-R*1.26
    elif snout=='long':
        skull += [[0,hy-R*.8,hz-R*.27,R*.52,R*.55,R*.36],[0,hy-R*1.25,hz-R*.31,R*.4,R*.45,R*.29]]
        tip = hy-R*1.68
    put('blob',(torso+neck,12),'body','Torso')
    put('blob',(skull,7),'body','Head')
    put('ball',(*chest[3:],chest[:3]),'belly','Belly')
    for name,points,radii,foot in limbs:
        if points:
            put('limb',(points,radii),'body',name)
        x,y,z = foot
        wide = 6.6 if stance!='stands' else 5.8
        if feet=='hooves':
            put('cone',(wide*.95,z*2,(x,y+2.6,z),.8),'accent',name+' hoof')
            continue
        put('ball',(wide,wide*1.35,z,(x,y,z)),'body',name+' paw')
        for k in (-1,0,1):
            at = (x+k*wide*.55,y-wide*(1.25 if not k else 1.05),2.1)
            if feet=='claws':
                put('limb',([(at[0],at[1]+1.6,2.6),(at[0],at[1]-1.2,2.2),(at[0],at[1]-3,.7)],[1.6,1.2,.25]),'accent',name+' claw')
            else:
                put('ball',(2.1,1.9,2.,at),'body',name+' toe')
    # Face
    for n,s in both:
        put('eye',(R*.25,(s*R*.47,hy-R*.77,hz+R*.2),1.2,s*24),'eyes',f'Eye {n}')
    if snout=='beak':
        put('limb',([(0,hy-R*.7,hz-R*.16),(0,hy-R*1.15,hz-R*.2),(0,hy-R*1.45,hz-R*.36)],[R*.3,R*.2,R*.03]),'accent','Beak')
        tip = hy-R*1.45
    elif snout!='none':
        lift,wide = hz-R*(.12 if snout=='short' else .18),R*(.17 if snout=='short' else .15)
        if wings=='bat' or horns!='none' and ears=='none' or spikes=='yes' or feet=='hooves':
            for n,s in both:
                put('ball',(R*.055,R*.05,R*.05,(s*wide,tip+R*.1,lift)),'dark',f'Nostril {n}')
        else:
            put('ball',(R*.17,R*.12,R*.12,(0,tip+R*.05,lift+R*.02)),'dark','Nose')
        low = hz-R*(.42 if snout=='short' else .44)
        put('limb',([(-R*.32,tip+R*.26,low+R*.15),(-R*.16,tip+R*.08,low+R*.05),(0,tip+R*.05,low+R*.02),(R*.16,tip+R*.08,low+R*.05),(R*.32,tip+R*.26,low+R*.15)],[R*.022]*5),'dark','Mouth')
    else:
        put('limb',([(-R*.2,hy-R*.87,hz-R*.3),(0,hy-R*.88,hz-R*.38),(R*.2,hy-R*.87,hz-R*.3)],[R*.024]*3),'dark','Mouth')
    for n,s in both:
        if ears=='pointed':
            e = .6 if snout=='beak' else 1.
            put('flat',([(-.34,-.1),(.34,-.1),(.3,.35),(.06,1.05),(-.04,1.05),(-.3,.4)],R*.2,(s*R*.58,hy+R*.06,hz+R*.66),(0,s*22,0),R*e),'body',f'Ear {n}')
            put('flat',([(-.2,0),(.2,0),(.17,.32),(.03,.8),(-.02,.8),(-.17,.36)],R*.1,(s*R*.58,hy-R*.04,hz+R*.66),(0,s*22,0),R*e),'belly',f'Inner ear {n}')
        elif ears=='round':
            put('ball',(R*.34,R*.15,R*.34,(s*R*.72,hy+R*.05,hz+R*.74)),'body',f'Ear {n}')
            put('ball',(R*.21,R*.08,R*.21,(s*R*.72,hy-R*.07,hz+R*.75)),'belly',f'Inner ear {n}')
        elif ears=='long':
            put('ball',(R*.24,R*.13,R*.85,(s*R*.42,hy+R*.12,hz+R*1.5)),'body',f'Ear {n}')
            put('ball',(R*.14,R*.07,R*.66,(s*R*.42,hy+R*.03,hz+R*1.5)),'belly',f'Inner ear {n}')
        elif ears=='floppy':
            put('blob',(row([(s*R*.7,hy+R*.04,hz+R*.62),(s*R*.98,hy,hz+R*.36),(s*R*1.08,hy-R*.04,hz-R*.1),(s*R*1.04,hy-R*.06,hz-R*.5)],[(R*.14,R*.2,R*.14),(R*.13,R*.3,R*.18),(R*.12,R*.34,R*.2),(R*.1,R*.24,R*.16)]),3),'accent',f'Ear {n}')
        if horns not in ('none','one'):
            k = .62 if horns=='small' else 1.15
            x,y,z = s*R*.4,hy+R*.22,hz+R*.74
            put('limb',([(x,y,z),(x+s*R*.14*k,y+R*.16*k,z+R*.38*k),(x+s*R*.2*k,y+R*.5*k,z+R*.72*k),(x+s*R*.14*k,y+R*.86*k,z+R*.86*k)],[R*.15,R*.125,R*.08,R*.012]),'accent',f'Horn {n}')
    if horns=='one':
        put('limb',([(0,hy-R*.52,hz+R*.66),(0,hy-R*.8,hz+R*1.2),(0,hy-R*1.05,hz+R*1.72)],[R*.13,R*.085,R*.012]),'accent','Horn')
    if mane=='yes':
        fall = [(0,hy-R*.2,hz+R*.92),(0,hy+R*.5,hz+R*.86),(0,hy+R*.96,hz+R*.25),(0,back[0][0]+(-4 if stance=='stands' else 3),back[0][1]+(3 if stance=='stands' else -8))]
        put('blob',(row(fall,[(R*.16,R*.22,R*.2),(R*.17,R*.27,R*.27),(R*.17,R*.27,R*.3),(R*.12,R*.18,R*.2)],20),2),'accent','Mane')
    # Tail: from the end of the back to the side, so that one sees it from the front too
    x,y,z = end
    if tail=='short':
        put('ball',(6.5,6.5,6.5,(x,y+3,z+5)),'body','Tail')
    elif tail!='none':
        ground = 5. if stance!='stands' else z
        if stance=='stands':
            way = [(0,y-4,z),(0,y+12,z+1),(3,y+25,z+7),(8,y+34,z+19)]
        else:
            way = [(0,y-7,z+1),(2,y+11,max(ground+3,z-7)),(13,y+22,ground+1.5),(28,y+19,ground),(38,y+7,ground+1)]
        if tail=='bushy':
            put('blob',(row([(a,b,c+(5 if stance!='stands' else 0)+k*2) for k,(a,b,c) in enumerate(way)],[(q,q,q) for q in ((4.5,8.5,10.5,9.5,6.) if len(way)>4 else (4.,7.5,8.5,5.5))]),3),'body' if mane=='no' else 'accent','Tail')
            a,b,c = way[-1]
            if mane=='no':
                put('ball',(5.6,5.6,6.6,(a+(3 if stance!='stands' else 2),b-(4 if stance!='stands' else -3),c+(8 if stance!='stands' else 8))),'belly','Tail tip')
        else:
            wide = (10*p,7.6,5.2,3.4,1.) if tail=='thick' else (4.4,3.4,2.8,2.3,1.5)
            put('limb',(way,list(wide[:len(way)-1])+[wide[-1]]),'body','Tail')
            if spikes=='yes' or wings=='bat':
                a,b,c = way[-1]
                put('spade',(5.2,(a,b,c)),'accent','Tail tip')
    if spikes=='yes':
        line = [(hy+R*.45,hz+R*.84),(hy+R*.85,hz+R*.42)]+back
        for k,(b,c) in enumerate(line):
            q = (4.6,5.4,5.6,6.4,5.6,4.4)[k%6]
            lean = (.35,.75,.7,.85,.95,1.)[k%6] if stance!='stands' else (.35,.75,.25,.1,.1,.25)[k%6]
            put('limb',([(0,b-1.5*lean,c-1.2),(0,b+q*.55*lean,c+q*.6*(1.2-lean*.8)),(0,b+q*1.25*lean,c+q*1.35*(1.25-lean*.8))],[q*.42,q*.25,.15]),'accent',f'Spike {k+1}')
    if wings!='none':
        size = 1. if stance!='stands' else 1.1
        for n,s in both:
            put(wings,(s,size,(s*wing[0],wing[1],wing[2])),'wing',f'Wing {n}')
    k = max(5.,float(tall))/100.
    where = dict(head=[0,hy*k,hz*k],head_radius=R*k,top_of_head=[0,hy*k,(hz+R*.9)*k],eyes=[0,(hy-R*.95)*k,(hz+R*.2)*k],neck=[0,(hy*.4)*k,(hz-R*.9)*k],chest=[0,(chest[1]-chest[4])*k,chest[2]*k],back=[0,back[1][0]*k if stance!='stands' else 0,back[1][1]*k])
    if stance=='upright' and wings!='feathers':
        where.update(left_hand=[-18*p*k,-19*k,41*k],right_hand=[18*p*k,-19*k,41*k])
    return out,{q:[round(v,1) for v in w] if isinstance(w,list) else round(w,1) for q,w in where.items()},k

# ---- loose parts: boxes are ([x,y,z] low, [x,y,z] high) ----

def gap(a,b):
    """How far a box has to move to touch the other one. Zeros when they touch already."""
    return [max(0.,b[0][j]-a[1][j])-max(0.,a[0][j]-b[1][j]) for j in range(3)]

def near(a,b,room):
    return all(abs(q)<=room for q in gap(a,b))

def islands(n,touch):
    """Groups of the numbers 0 to n-1 that hang together."""
    left,out = set(range(n)),[]
    while left:
        todo,group = [left.pop()],[]
        while todo:
            i = todo.pop()
            group.append(i)
            new = {j for j in left if touch(i,j)}
            left -= new
            todo += new
        out.append(sorted(group))
    return sorted(out)

def bulk(box):
    return math.prod(max(.01,box[1][j]-box[0][j]) for j in range(3))

def around(boxes):
    return [min(b[0][j] for b in boxes) for j in range(3)],[max(b[1][j] for b in boxes) for j in range(3)]

def plain(name):
    """'Front leg.001' and 'front_leg' are the same part."""
    return re.sub(r'[\W_]+',' ',re.sub(r'\.\d+$','',str(name))).strip().lower()

def matches(planned,name):
    a,b = plain(planned),plain(name)
    side = {'left','right','front','back','rear','l','r'}
    x,y = {w.rstrip('s') for w in a.split()},{w.rstrip('s') for w in b.split()}
    return a==b or bool(x-side) and bool(y-side) and (x-side<=y or y-side<=x)

def upside_down(pairs):
    """pairs: (height in the plan, height as built) of the middle of each part. True when the order is the other way round."""
    if len(pairs)<3:
        return False
    a,b = [sum(p[j] for p in pairs)/len(pairs) for j in (0,1)]
    x,y = sum((p[0]-a)**2 for p in pairs),sum((p[1]-b)**2 for p in pairs)
    return x>0 and y>0 and sum((p[0]-a)*(p[1]-b) for p in pairs)/math.sqrt(x*y)<-.6

def natural(color):
    """A screen color such as #ff0000 does not exist on a real thing, so it becomes a little deeper."""
    if not isinstance(color,str) or not re.fullmatch('#?[0-9a-fA-F]{6}|#?[0-9a-fA-F]{3}',color):
        return color
    c = color.lstrip('#')
    c = ''.join(q*2 for q in c) if len(c)==3 else c
    r,g,b = (int(c[i:i+2],16)/255 for i in (0,2,4))
    high,low = max(r,g,b),min(r,g,b)
    if high<.88 or (high-low)/high<.88:
        return color
    return '#'+''.join(f'{round(255*(high-(high-q)*.84)*.84):02x}' for q in (r,g,b))

# ---- a whole car ----
# top: the line of bonnet and boot [x forward, height]. cabin: foot of the windscreen, roof front, roof back, foot of the rear window. n: 3 round, 7 boxy
CARS = dict(
 sports=dict(H=52,W=77,n=3.5,top=[[95,19],[91,25],[82,31],[66,36],[44,39.5],[24,41],[-20,42],[-55,43.5],[-80,43],[-91,39],[-95,33]],cabin=[37,6,-22,-80],nose=.60,tail=.74,start=46,flare=2.6,wheels=[57,-52],R=14.6,light='slim',back='double',rear=.30),
 coupe=dict(H=55,W=75,n=6,top=[[95,29],[92.5,33.5],[86,36],[60,39],[32,41.5],[0,42.5],[-60,43.5],[-86,43],[-93,41],[-95,36]],cabin=[34,7,-34,-66],nose=.84,tail=.88,start=62,flare=1.7,wheels=[58,-50],R=14.6,light='square',back='round',rear=.34),
 supercar=dict(H=46,W=82,n=4.4,top=[[95,14],[88,22],[75,31],[58,35.5],[40,37],[0,39.5],[-40,41.5],[-76,42],[-92,40],[-95,35]],cabin=[56,16,-10,-66],nose=.62,tail=.84,start=50,flare=3,wheels=[59,-53],R=14.6,light='slim',back='bar',rear=.2,mid=True),
 muscle=dict(H=53,W=77,n=6.4,top=[[95,30],[92,34.5],[84,36.5],[50,39],[24,40.5],[-20,41.5],[-60,43],[-86,42.5],[-93,40],[-95,34]],cabin=[24,-3,-34,-72],nose=.86,tail=.86,start=66,flare=1.8,wheels=[60,-50],R=15,light='round',back='bar',rear=.32),
 classic=dict(H=55,W=70,n=3,top=[[95,22],[90,28],[80,33.5],[60,38],[36,40],[0,41],[-40,42],[-70,39],[-88,32],[-95,24]],cabin=[36,10,-18,-72],nose=.52,tail=.56,start=34,flare=3,wheels=[56,-50],R=14.2,light='round',back='round',rear=.3),
 sedan=dict(H=60,W=75,n=5,top=[[95,28],[92,33],[84,37],[60,41],[38,43.5],[0,45],[-50,46],[-84,46],[-93,43],[-95,36]],cabin=[40,14,-34,-66],nose=.72,tail=.8,start=58,flare=1.4,wheels=[58,-52],R=14.4,light='slim',back='square',rear=.24,doors=4),
 hatch=dict(L=172,H=63,W=75,n=4.8,top=[[95,28],[91,34],[80,39.5],[60,43.5],[44,46],[0,47],[-60,48.5],[-88,48],[-94,45],[-95,38]],cabin=[46,18,-66,-93],nose=.70,tail=.86,start=56,flare=1.8,wheels=[60,-58],R=14.6,light='slim',back='square',rear=.16,doors=4),
 wagon=dict(H=61,W=75,n=5.2,top=[[95,28],[92,33],[84,37],[60,41],[38,43.5],[0,45],[-50,46],[-88,46.5],[-94,44],[-95,36]],cabin=[40,14,-74,-94],nose=.72,tail=.86,start=58,flare=1.4,wheels=[58,-54],R=14.4,light='slim',back='square',rear=.12,doors=4),
 suv=dict(L=186,H=73,W=80,n=6,sill=14,top=[[95,37],[92,43],[84,47],[60,50],[44,52],[0,53],[-60,54],[-90,54],[-94,51],[-95,42]],cabin=[46,24,-78,-94],nose=.80,tail=.88,start=62,flare=2.6,wheels=[58,-57],R=17,light='square',back='square',rear=.12,doors=4),
 pickup=dict(L=212,H=72,W=80,n=6.4,sill=14,top=[[95,38],[92,44],[84,48],[60,50],[44,52],[0,52.5],[-60,52.5],[-92,52.5],[-94,51],[-95,42]],cabin=[46,25,-14,-22],nose=.82,tail=.94,start=66,flare=2.4,wheels=[60,-60],R=17,light='square',back='square',rear=.14,doors=4,bed=True))

def _car(o):
    T = dict(dict(sill=8,doors=2,mid=False,bed=False,L=190),**CARS.get(o.get('style'),CARS['sports']))
    def num(key,d):
        try:
            v = float(o.get(key,d))
            return v if math.isfinite(v) else d
        except (TypeError,ValueError):
            return d
    L,W,H = max(40,num('length',T['L'])),max(16,num('width',T['W'])),max(16,num('height',T['H']))
    kx,ky = L/190,H/T['H']
    return T,num,L,W,H,kx,ky,num('ride',1.5),num('wheel',T['R']*min(kx,1.15))

def car_colors(o):
    c = o.get('color','#d7261e')
    return dict(paint=('paint',c),roof=('paint',o.get('roof') or c),glass=('glass',o.get('windows','#0c1118')),black=('plastic','#121418'),chrome=('metal','#cfd6de'),lamp=('glow','#f4f8ff'),red=('glow','#e0121f'),
        amber=('glow','#ff9a1f'),smoke=('glass','#1b222b'),plate=('plastic','#f4f6f8'),stripe=('paint',o.get('stripes') or '#ffffff'))

def car_wheels(o):
    T,num,L,W,H,kx,ky,ride,R = _car(o)
    return R,W*(.18 if T['H']>70 else .165),[(-s*(W/2-W*.075),-x*kx,R) for x in T['wheels'] for s in (1,-1)]

def car_parts(o):
    """[(name, (points, faces), color)]. Worked out with x forward, y up and z to the side, and turned to the axes of Blender at the end."""
    T,num,L,W,H,kx,ky,ride,R = _car(o)
    out = []
    def add(name,shape,m):
        out.append((name,outward([(-z,-x,y) for x,y,z in shape[0]],shape[1]),m))
    hw,XE,cr = W/2,95*kx,3.2*kx
    sill0,wx,RA = T['sill']*ky+ride-1.5,[x*kx for x in T['wheels']],R*1.11
    soft,fl,start = max(2.,num('round',T['n'])),num('flare',T['flare'])*W/77,T['start']*kx
    line = smooth([(x*kx,y*ky+ride-1.5) for x,y in T['top']])
    memo = {}
    def at(x):
        """(sill, middle, top, half width) of the body at one place along the car"""
        k = round(x,5)
        if k not in memo:
            e = abs(x)-(XE-cr)
            i = 0 if e<=0 else cr*(1-math.sqrt(max(0,1-(e/cr)**2)))
            t = line(x)-i
            s = sill0+i+max(0,(abs(x)-78*kx)/(17*kx))**2*3*ky
            e = max(0,(abs(x)-start)/(XE-start))
            memo[k] = s,s+(t-s)*.44,t,hw*(1-(1-T['nose' if x>0 else 'tail'])*e**2.5)-i
        return memo[k]
    top = lambda x:at(x)[2]
    half = lambda x:at(x)[3]
    def side(x,y):
        s,a,t,w = at(x)
        for c in wx:
            d = math.hypot(x-c,y-R)
            if d<RA+30*kx:
                w += fl*math.exp(-((d-RA)/(3 if d<RA else 8.5*kx))**2)
        if y<=a:
            return w*(1-.075*min(1,(a-y)/max(.1,a-s))**2)
        return w*max(0,1-min(1,(y-a)/max(.1,t-a))**soft)**(1/soft)
    def inside(x,y,z):
        if abs(x)>=XE:
            return False
        s,_,t,_w = at(x)
        return s<y<t and abs(z)<side(x,y)
    def arched(x):
        return max([at(x)[0]]+[R+math.sqrt(RA*RA-(x-c)**2) for c in wx if abs(x-c)<RA])
    # The body
    xs = {-XE+cr+(XE-cr)*2*i/84 for i in range(85)}|{s*(XE-cr+cr*math.sin(i/8*math.pi/2)*.9995) for i in range(9) for s in (-1,1)}|{c-RA*math.cos(i/40*math.pi)*.99999 for c in wx for i in range(41)}
    line_x = []
    for x in sorted(xs):
        if not line_x or x-line_x[-1]>.02:
            line_x.append(x)
    rows = []
    for x in line_x:
        s,m,t,w = at(x)
        y0 = min(arched(x),t-1.2)
        a = max(m,y0)
        r = [(y0,0.),(y0,side(x,y0)*.55)]+[(y0+(a-y0)*i/7,side(x,y0+(a-y0)*i/7)) for i in range(7)]
        f0 = math.asin(min(1,max(0,(a-m)/(t-m)))**(soft/2))
        for i in range(20):
            y = m+(t-m)*math.sin(f0+(math.pi/2-f0)*i/20)**(2/soft)
            r.append((y,side(x,min(y,t-1e-4))))
        r.append((t+.012*w,0.))
        rows.append([(x,y,z) for y,z in r]+[(x,y,-z) for y,z in reversed(r[1:-1])])
    add('Body',rings(rows),'paint')
    def slab(w,d,h,p,m,name,e=.18):
        """A box with rounded edges: w along the car, d to the side, h high."""
        r = min(w,d,h)*e
        rows = []
        for q in (-1,1):
            for k,inw in ((0,r),(r*.3,r*.3),(r,0)) if q<0 else ((r,0),(r*.3,r*.3),(0,r)):
                rows.append([(p[0]+x,p[1]+y,p[2]+q*(d/2-k)) for x,y in rounded_outline(w-2*inw,h-2*inw,max(.02,r*1.4-inw),4)])
        add(name,rings(rows),m)
    slab(L*.88,W*.62,8*ky,(0,sill0+4.5*ky,0),'black','Underbody')
    # The cabin: dark glass, with roof and pillars as thin skins over it
    c0,c1,c2,c3 = (x*kx for x in T['cabin'])
    RH,yb = H+ride-1.5,lambda x:top(x)-2.2*ky
    b0,b3 = yb(c0),yb(c3)
    crown = smooth([(c0,b0+2),(c0+(c1-c0)*.5,b0+(RH-b0)*.56),(c1,RH-1.1*ky),((c1+c2)/2,RH),(c2,RH-1.6*ky),(c2+(c3-c2)*.5,RH-(RH-b3)*(.42 if T['mid'] else .38)),(c3,b3+1.8)])
    mid0 = yb(0)
    def cab(u,s):
        x = c0+(c3-c0)*u
        b = yb(x)
        t,v = max(b+.4,crown(x)),abs(s)
        m,q = b+(t-b)*.5,5.5
        if v>.6:
            y,k = b+(m-b)*(1-v)/.4,1
        else:
            f = (1-v/.6)*math.pi/2
            y,k = m+(t-m)*math.sin(f)**(2/q),max(0,math.cos(f))**(2/q)
        e = (y-b)/(RH-mid0)
        z = half(x)*(.905+(.715-.905)*min(1.05,max(0,e)))*(0 if v<1e-6 else k)*(1 if s>=0 else -1)
        w = z/hw
        front,back = max(0,1-u*(c3-c0)/(c1-c0)/1.25),max(0,1-(1-u)*(c3-c0)/(c3-c2)/1.25)
        return x-9*kx*w*w*front+7*kx*w*w*back,y+(1-w*w)*.7,z
    add('Windows',rings([[cab(i/56,k/26-1) for k in range(53)] for i in range(57)]),'glass')
    def skin(surface,way,na,nb,lift,m,name):
        """A thin plate that follows a surface. way(a,b): the place on it for a and b from 0 to 1."""
        e,ups,downs = .004,[],[]
        for i in range(na+1):
            r,q = [],[]
            for k in range(nb+1):
                a,b = i/na,k/nb
                p = surface(*way(a,b))
                A,B = surface(*way(a-e if a>.5 else a+e,b)),surface(*way(a,b-e if b>.5 else b+e))
                sa,sb = -1 if a>.5 else 1,-1 if b>.5 else 1
                n = unit(cross([(A[j]-p[j])*sa for j in range(3)],[(B[j]-p[j])*sb for j in range(3)]))
                if n[1]*1.2+n[2]*(-1 if p[2]<0 else 1)<0:
                    n = tuple(-v for v in n)
                r.append(tuple(p[j]+n[j]*lift for j in range(3)))
                q.append(tuple(p[j]-n[j]*.8 for j in range(3)))
            ups.append(r)
            downs.append(q)
        add(name,rings([r+q[::-1] for r,q in zip(ups,downs)]),m)
    U = lambda x:(x-c0)/(c3-c0)
    u1,u2,mix = U(c1),U(c2),lambda a,b,t:a+(b-a)*t
    skin(cab,lambda a,b:(mix(u1,u2,a),mix(-.34,.34,b)),20,30,.55,'roof','Roof')
    for s in (1,-1):
        skin(cab,lambda a,b:(mix(.004,u1+.02,a),s*mix(.235,.345,b)),16,5,.6,'paint','Windscreen pillar')
        skin(cab,lambda a,b:(mix(u1,u2+.02,a),s*mix(.25,.40,b)),16,6,.6,'roof','Roof rail')
        w,k0 = T['rear'],u2+(0 if T['doors']==4 or T['mid'] else .02)
        skin(cab,lambda a,b:(min(.997,mix(k0-(b-.3)*.02,.997,a)+(1-a)*(b*w*.55)),s*mix(.235,.985,b)),18,16,.6,'paint','Rear pillar')
        m0 = mix(u1,u2,.52 if T['doors']==4 else .86)
        skin(cab,lambda a,b:(m0+(a-.5)*.028-(b-.4)*.03,s*mix(.33,.985,b)),3,12,.35,'black','Door pillar')
        skin(cab,lambda a,b:(mix(u1*.55,min(.97,u2+.05),a),s*mix(.93,.995,b)),20,2,.7,'chrome' if o.get('chrome') else 'black','Window line')
    if T['mid']:
        for i in range(5):
            skin(cab,lambda a,b:(u2+(1-u2)*(.14+i*.15+a*.075),mix(-.2,.2,b)),2,14,.9,'black','Louver')
    # Things that lie on the body: a flat drawing is laid on it from the front, the back or above
    def hit(p,d,far):
        a,b = 0.,-1.
        for i in range(1,71):
            t = far*i/70
            if inside(p[0]+d[0]*t,p[1]+d[1]*t,p[2]):
                b = t
                break
            a = t
        if b<0:
            return None
        for _ in range(13):
            m = (a+b)/2
            if inside(p[0]+d[0]*m,p[1]+d[1]*m,p[2]):
                b = m
            else:
                a = m
        return p[0]+d[0]*b,p[1]+d[1]*b,p[2]
    FACE = dict(front=(lambda a,b:(XE+2,b,a),(-1,0)),back=(lambda a,b:(-XE-2,b,a),(1,0)),top=(lambda a,b:(a,H+9,b),(0,-1)))
    def lay(face,a,b,w,h,m,name,n=4.,lift=.5,slant=0.,taper=0.):
        begin,d = FACE[face]
        middle = hit(begin(a,b),d,L*.6)
        if not middle:
            return
        g = 1 if a>=0 else -1
        def ring(k):
            r = []
            for i in range(32):
                t = i/32*math.tau
                c,s,f,p = math.cos(t),math.sin(t),k,None
                while f>.02 and not p:
                    da = math.copysign(abs(c)**(2/n),c)*w/2*f
                    p = hit(begin(a+da,b+math.copysign(abs(s)**(2/n),s)*h/2*f*(1+taper*g*da/w)+slant*da*g),d,L*.6)
                    f *= .86
                r.append(p or middle)
            return r
        off = lambda r,q:[(p[0]-d[0]*q,p[1]-d[1]*q,p[2]) for p in r]
        full,most,half_,small = ring(1),ring(.92),ring(.5),ring(.02)
        add(name,rings([off(small,lift),off(half_,lift),off(most,lift),full,off(full,-1.6),off(small,-1.6)]),m)
    def seam(pts,s,r=.24,m='black'):
        add('Line',tube([(p[0]*kx,p[1],s*(side(p[0]*kx,p[1])+.04)) for p in through([(x,y,0) for x,y in pts],14)],[r],6),m)
    light,nose = o.get('lights',T['light']),T['top'][0][1]*ky
    low = T['mid']
    ly = 24*ky if low else min(line(88*kx)-3.2*ky,nose+4*ky)+ride*.2
    lz = hw*T['nose']*.70
    def lens(z,y,r):
        lay('front',z,y,r*2.3,r*2.3,'chrome','Lamp ring',2,.7)
        lay('front',z,y,r*1.95,r*1.95,'smoke','Lamp',2,.9)
        lay('front',z,y,r*1.05,r*1.05,'lamp','Light',2,1.3)
    for s in (1,-1):
        if light=='round':
            lens(s*lz*1.02,ly-ky,4.5*ky)
        elif light=='double':
            lens(s*lz*1.18,ly-.5*ky,4*ky)
            lens(s*lz*.78,ly-.5*ky,3.6*ky)
        elif light=='square':
            lay('front',s*lz*.98,ly-1.4*ky,W*.245,6.6*ky,'smoke','Lamp',9,.6)
            for e in (-.055,.05):
                lay('front',s*(lz*.98+W*e),ly-1.4*ky,W*.085,5*ky,'lamp','Light',7,1)
        elif light=='popup':
            lay('top',84*kx,s*lz*.95,13*kx,W*.2,'black','Lamp gap',7,.12)
            lay('top',84*kx,s*lz*.95,12.2*kx,W*.19,'paint','Lamp cover',7,.45)
        else:
            lay('front',s*lz,ly,W*.27,6.4*ky,'smoke','Lamp',3,.55,.10,.5)
            for e,r in ((-.078,1.9),(-.01,2.1),(.058,2.2)):
                lay('front',s*(lz+W*e),ly+e*W*.10,r*2*ky,r*2*ky,'lamp','Light',2,1.05)
        lay('front',s*hw*T['nose']*.82,(sill0+nose)/2-ky,W*.10,2.2*ky,'amber','Indicator',5,.45)
        if o.get('intakes') is not False:
            lay('front',s*hw*T['nose']*.70,sill0+4.6*ky,W*.15,5*ky,'black','Air intake',5,.35,.12)
    grille = o.get('grille',('none' if T['mid'] else 'small'))
    if grille!='none':
        gw,gh = W*dict(wide=.40,tall=.24).get(grille,.30),dict(wide=5.4,tall=10).get(grille,3.4)*ky
        y,n = (nose-4*ky if o.get('style','sports')=='sports' else ly-1.6*ky)-(2.5*ky if grille=='tall' else 0),5 if grille=='tall' else 3
        lay('front',0,y,gw,gh,'chrome' if o.get('chrome') else 'black','Grille',6,.4)
        lay('front',0,y,gw*.95,gh*.78,'black','Grille',6,.6)
        for i in range(n):
            lay('front',0,y+(i/(n-1)-.5)*gh*.5,gw*.92,.5*ky,'chrome','Grille bar',8,.8)
    lay('front',0,sill0+4.8*ky,W*.36,5.4*ky,'black','Lower grille',6,.4)
    for e in (-1,0,1):
        lay('front',0,sill0+4.8*ky+e*1.5*ky,W*.34,.36*ky,'chrome','Grille bar',8,.55)
    last = T['top'][-1][1]*ky
    if o.get('plates') is not False:
        lay('front',0,sill0+8.8*ky,W*.2,3.6*ky,'plate','Number plate',9,1)
        lay('back',0,(last+sill0)/2-ky,W*.24,5*ky,'plate','Number plate',9,.8)
    tail,ty,tz = o.get('tail',T['back']),last-3.6*ky,hw*T['tail']
    if tail=='bar':
        lay('back',0,ty,W*.76,5*ky,'smoke','Tail lamp',8,.4)
        lay('back',0,ty,W*.72,2.4*ky,'red','Tail light',8,.9)
    for s in (1,-1):
        if tail in ('round','double'):
            lay('back',s*tz*.66,ty,W*.27,8.2*ky,'smoke','Tail lamp',5,.35)
            n,r = (3,2.35*ky) if tail=='double' else (2,3.3*ky)
            for i in range(n):
                z = s*(tz*.66+(i-(n-1)/2)*r*2.25)
                lay('back',z,ty,r*2,r*2,'chrome','Lamp ring',2,.7)
                lay('back',z,ty,r*1.75,r*1.75,'amber' if i==0 and n==3 else 'red','Tail light',2,1.2)
        elif tail!='bar':
            lay('back',s*tz*.70,ty,W*.24,7*ky,'smoke','Tail lamp',7,.4)
            lay('back',s*tz*.70,ty+1.2*ky,W*.22,3*ky,'red','Tail light',7,.95)
            lay('back',s*tz*.70,ty-2*ky,W*.21,1.6*ky,'amber','Indicator',7,.8)
    lay('back',0,sill0+4*ky,W*.62,5.6*ky,'black','Diffuser',7,.5)
    for i in range(-2,3):
        slab(7*kx,.8,4.6*ky,(-XE+1.5*kx,sill0+2.2*ky,i*W*.085),'black','Diffuser fin')
    ex = int(max(0,min(4,round(num('exhausts',2)))))
    for i in range(ex):
        z = W*.22 if ex==1 else (1 if i else -1)*W*.25 if ex==2 else (-1 if i<2 else 1)*(W*.22+(i%2)*W*.075)
        ring = lambda x,r:[(x,sill0+3.4*ky+r*math.sin(t),z+r*math.cos(t)) for t in (k/28*math.tau for k in range(28))]
        x0 = -XE-3*kx
        add('Exhaust',rings([ring(x0+5*kx,1.75*ky),ring(x0+.4,1.75*ky),ring(x0,2.1*ky),ring(x0+.4,2.5*ky),ring(x0+9*kx,2.5*ky)]),'chrome')
    # A floor that shows as splitter, sills and diffuser
    plan = []
    for i in range(31):
        x = XE*(1-2*i/30)
        plan.append((x*1.002,(half(math.copysign(min(abs(x),XE-cr),x))-.4)*(1 if abs(x)<48*kx or abs(abs(x)-55*kx)>19*kx else .72)))
    flat = plan+[(x,-z) for x,z in reversed(plan)]
    add('Floor',outward([(x,sill0-.2+q*.85*ky,z) for q in (-1,1) for x,z in flat],[tuple(range(62)),tuple(range(123,61,-1))]+[(k+62,(k+1)%62+62,(k+1)%62,k) for k in range(62)]),'black')
    # Lines, mirrors, handles
    CA,WH = T['cabin'],T['wheels']
    dF,y1,y0 = CA[1]+(CA[0]-CA[1])*(.55 if T['mid'] else .62),lambda x:top(x*kx)-3*ky,sill0+2.6*ky
    end = WH[1]+RA/kx+3
    cuts = [dF-2,(dF-2+end)/2+3,end] if T['doors']==4 else [min(dF,WH[0]-RA/kx-1),max(CA[2]+4,WH[1]+20)]
    mx = (CA[0]+(CA[1]-CA[0])*.36)*kx
    my,mz = top(mx)+2.6*ky,half(mx)*.93
    for s in (1,-1):
        for i,x in enumerate(cuts):
            b = 3 if i==len(cuts)-1 and T['doors']!=4 else 0 if i else -1
            seam([(x,y1(x)),(x+b*.2,mix(y1(x),y0,.5)),(x+b,y0)],s)
        seam([(cuts[0]-1,y0),((cuts[0]+cuts[-1])/2,y0-.4),(cuts[-1]+3,y0)],s)
        seam([(72,min(top(72*kx)-6*ky,33*ky)),(30,top(30*kx)-8.5*ky),(-30,top(-30*kx)-9*ky),(-74,top(-74*kx)-8*ky)],s,.34,'paint')
        for c in cuts[1:]:
            x = (c+8)*kx
            y = top(x)-7*ky
            slab(9*kx,1.3,1.7*ky,(x,y,s*(side(x,y)+.5)),'chrome' if o.get('chrome') else 'paint','Handle')
        add('Mirror arm',tube([(mx,my-2.4*ky,s*(mz-2)),(mx-1,my,s*(mz+3.6))],[1.1,.9]),'black')
        v,f = egg(2.7*kx,2.7*ky,4.2,24,14)
        add('Mirror',([(mx-.4+a,my+.9*ky+b,s*(mz+5.3)+c) for a,b,c in v],f),'paint')
        slab(.6,6.2,3.8*ky,(mx-2.9*kx,my+.9*ky,s*(mz+5.3)),'chrome','Mirror glass')
        slab((WH[0]-WH[1])*kx-RA*2-4,3,4.4*ky,((wx[0]+wx[1])/2,sill0+1.9*ky,s*hw*.955),'paint','Sill')
    def over(pts,r,m,name):
        way = []
        for x,_,z in through([(x,0,z) for x,z in pts],16):
            p = hit((x*kx,H+9,z),(0,-1),H)
            way.append((x*kx,(p[1] if p else top(x*kx))+.04,z))
        add(name,tube(way,[r],8),m)
    cf,bf = CA[0]+3,70 if T['mid'] else 80
    for s in (1,-1):
        over([(bf,s*W*.27),((bf+cf)/2,s*W*.335),(cf,s*W*.35)],.22,'black','Bonnet line')
        if not T['mid']:
            over([(bf-3,s*W*.12),((bf+cf)/2,s*W*.17),(cf+3,s*W*.2)],.55,'paint','Bonnet fold')
    over([(bf,-W*.27),(bf+1.4,0),(bf,W*.27)],.22,'black','Bonnet line')
    for z in (-.02,.26):
        skin(cab,lambda a,b:(.035+a*.016+b*.05,mix(-z,-z+.19,b)),2,10,.9,'black','Wiper')
    if o.get('scoop'):
        v,f = egg(11*kx,3.4*ky,W*.12)
        add('Scoop',([((cf+16)*kx+a,top((cf+16)*kx)+.4+b,c) for a,b,c in v],f),'paint')
        slab(2,W*.16,2*ky,((cf+24.6)*kx,top((cf+25)*kx)+1.2*ky,0),'black','Scoop opening')
    if o.get('stripes'):
        deck = lambda x,z:(x,top(x)+.012*half(x)*(1-abs(z)/half(x)),z)
        for s in (1,-1):
            for a0,a1 in (((T['top'][2][0]-2)*kx,(CA[0]+2)*kx),((CA[3]-2)*kx,(T['top'][-3][0]-1)*kx)):
                if a0-a1>4:
                    skin(deck,lambda a,b:(mix(a0,a1,a),s*W*mix(.03,.115,b)),24,4,.18,'stripe','Stripe')
            skin(cab,lambda a,b:(mix(u1+.012,u2-.004,a),s*mix(.012,.045,b)),16,3,.75,'stripe','Stripe')
    # Wing
    wing,x0 = o.get('wing','none'),-86*kx
    deck_y,tw = top(x0),hw*T['tail']
    if wing=='lip':
        add('Lip',tube([(-88*kx,top(-88*kx)+.6,-tw*.86),(-91*kx,top(-90*kx)+2.2*ky,0),(-88*kx,top(-88*kx)+.6,tw*.86)],[1.4,2,1.4],20),'paint')
    elif wing in ('low','high'):
        tall = wing=='high'
        y,ww = deck_y+(15 if tall else 7)*ky,tw*(.93 if tall else .9)
        shape = [(x0-kx+a*kx,y+b*ky) for a,b in spline_outline([[7,0],[5,1.5],[0,2],[-6,1],[-8,1.6],[-7,.2],[-2,-.3],[4,-.6]],4)]
        add('Wing',rings([[(a,b,q*ww) for a,b in shape] for q in (-1,1)]),'paint')
        for s in (1,-1):
            if tall:
                add('Wing foot',tube([(x0+2*kx,deck_y-1.5,s*ww*.93),(x0-.5*kx,deck_y+7*ky,s*ww*.985),(x0-2*kx,y+.4,s*ww*.93)],[2.5,2,1.7],20),'paint')
            else:
                slab(7*kx,2.2,8*ky,(x0,deck_y+3*ky,s*ww*.62),'paint','Wing foot')
    if T['bed']:
        a,b = (CA[3]-3)*kx,-91*kx
        m = (a+b)/2
        slab(a-b,W*.80,2.4,(m,top(m)+.1,0),'black','Bed')
        for i in range(-4,5):
            slab(a-b-6,1.4,1.2,(m,top(m)+1.6,i*W*.085),'black','Bed rib')
        for s in (1,-1):
            slab(a-b+3,3,3.4*ky,(m,top(m)+1.5*ky,s*W*.435),'paint','Bed side')
        slab(3,W*.88,3.4*ky,(b-1.2*kx,top(b)+1.5*ky,0),'paint','Tailgate')
    if o.get('rack',T['H']>70):
        for s in (1,-1):
            z = s*hw*.715
            add('Roof bar',tube([(c1-2,RH+.2,z*.80),(c1-7*kx,RH+3,z*.82),(c2+7*kx,RH+3,z*.82),(c2+1,RH+.1,z*.80)],[1,1.1,1.1,1]),'black')
    for x in wx:
        for s in (1,-1):
            slab(RA*1.6,W*.1,RA*1.6,(x,R,s*(hw-W*.265)),'black','Wheel well',.3)
    return out

# ---- the toolbox, on top of bpy ----

def shader(tree,kind,make,end,end_make):
    """The main node of a material or world. Not every version of Blender puts it there by itself."""
    node = next((n for n in tree.nodes if n.type==kind),None)
    if node is None:
        node = tree.nodes.new(make)
        out = next((n for n in tree.nodes if n.type==end),None) or tree.nodes.new(end_make)
        tree.links.new(node.outputs[0],out.inputs[0])
    return node

LARGE = 2.                            # units: how large a downloaded model stands in the window
PAINT = re.compile(r'(?i)paint|carros|kaross|lacquer|livery|body(?!.?(?:kit|glass|black|trim))|exterior|coachwork')
OUTLINE = re.compile(r'(?i)out ?line|contour|inverted ?hull')
NOT_MAIN = re.compile(r'(?i)glass|window|windshield|tire|tyre|rubber|wheel|rim|light|lamp|interior|seat|leather|chrome|plate|disc|brake|black|grill|engine|under|eye|logo|badge|screen|display|mirror|ground|floor|shadow')

def backdrop(q,all_of_them):
    """A floor or a sky that came along with a downloaded model."""
    rest = [p for p in all_of_them if p is not q]
    if not rest or sum(p['count'] for p in rest)<.3*sum(p['count'] for p in all_of_them):
        return False
    (a,b),(low,high) = q['box'],around([p['box'] for p in rest])
    size,other = [b[j]-a[j] for j in range(3)],[max(1e-9,high[j]-low[j]) for j in range(3)]
    floor = size[2]<.02*max(size[:2]) and b[2]<low[2]+.06*other[2] and size[0]*size[1]>1.2*other[0]*other[1]
    sky = all(size[j]>1.8*other[j] for j in range(3)) and all(a[j]<=low[j] and b[j]>=high[j] for j in range(3))
    return floor or sky

def toolbox(bpy,assets=''):
    """jk: what the program of the model builds with. assets: the folder with downloaded models."""
    import bmesh
    jk = types.SimpleNamespace()
    made = {}
    def linear(c):
        if isinstance(c,str):
            c = c.lstrip('#')
            c = ''.join(q*2 for q in c) if len(c)==3 else c.ljust(6,'0')
            c = [int(c[i:i+2],16)/255 for i in (0,2,4)]
            return tuple(q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4 for q in c)+(1.,)
        return (*map(float,c[:3]),1.)
    def mat(color='#c0c4cc',metallic=0.,roughness=.45,coat=0.,glow=0.,glass=0.,name=''):
        color = color if glow else natural(color)
        key = (str(color),metallic,roughness,coat,glow,glass)
        if key in made:
            return made[key]
        m = bpy.data.materials.new(name or 'Material '+str(color))
        m.use_nodes = True
        node = shader(m.node_tree,'BSDF_PRINCIPLED','ShaderNodeBsdfPrincipled','OUTPUT_MATERIAL','ShaderNodeOutputMaterial')
        c = linear(color)
        m.diffuse_color = c
        if node:
            # The names of these inputs changed in Blender 4.0
            def put(value,*names):
                for n in names:
                    if n in node.inputs:
                        node.inputs[n].default_value = value
                        return
            put(c,'Base Color')
            put(float(metallic),'Metallic')
            put(float(roughness),'Roughness')
            put(float(coat),'Coat Weight','Clearcoat')
            put(float(glass),'Transmission Weight','Transmission')
            if glow:
                put(c,'Emission Color','Emission')
                put(float(glow),'Emission Strength')
        made[key] = m
        return m
    jk.mat = mat
    jk.paint = lambda c='#2563eb':mat(c,.25,.32,1.)
    jk.metal = lambda c='#c0c4cc':mat(c,1.,.25)
    jk.plastic = lambda c='#374151':mat(c,0.,.45,.1)
    jk.rubber = lambda c='#15181d':mat(c,0.,.9)
    jk.glass = lambda c='#0c1118':mat(c,.1,.05,1.)
    jk.skin = lambda c='#e8b08d':mat(c,0.,.55)
    jk.cloth = lambda c='#475569':mat(c,0.,.85)
    jk.wood = lambda c='#8a5a34':mat(c,0.,.6,.15)
    jk.stone = lambda c='#8d9199':mat(c,0.,.9)
    jk.glow = lambda c='#93c5fd':mat(c,0.,.3,0.,2.)
    def material(m):
        return m if m is None or not isinstance(m,str) else jk.plastic(m)
    def solid(shape,name='Part',mat=None,at=(0,0,0),turn=(0,0,0),soft=True):
        verts,faces = shape
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float,v)) for v in verts],[],[tuple(f) for f in faces])
        me.validate()
        me.update()
        o = bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(o)
        o.location = tuple(map(float,at))
        o.rotation_euler = tuple(math.radians(q) for q in turn)
        if mat is not None:
            me.materials.append(material(mat))
        if soft:
            shade(o)
        return o
    def shade(o,angle=40):
        """Smooth, but corners stay corners. The way to do this changed in 4.1, so the sharp edges are marked by hand."""
        me = o.data
        for p in me.polygons:
            p.use_smooth = True
        bm = bmesh.new()
        bm.from_mesh(me)
        limit = math.radians(angle)
        for e in bm.edges:
            e.smooth = len(e.link_faces)!=2 or e.calc_face_angle(0)<limit
        bm.to_mesh(me)
        bm.free()
        if hasattr(me,'use_auto_smooth'):
            me.use_auto_smooth = True
            me.auto_smooth_angle = math.pi
        return o
    jk.shade,jk.solid = shade,solid
    def bevel(o,width=1,segments=4):
        m = o.modifiers.new('Bevel','BEVEL')
        m.width,m.segments,m.limit_method = max(.001,float(width)),int(max(1,min(8,segments))),'ANGLE'
        m.angle_limit = math.radians(35)
        if hasattr(m,'harden_normals'):
            m.harden_normals = False
        return o
    def subsurf(o,levels=2):
        m = o.modifiers.new('Subdivision','SUBSURF')
        m.levels = m.render_levels = int(max(0,min(3,levels)))
        return o
    def mirror(o,axis='X'):
        """The other half, over the middle of the scene."""
        if 'middle' not in made:
            made['middle'] = bpy.data.objects.new('Middle',None)
            bpy.context.collection.objects.link(made['middle'])
        middle = made['middle']
        m = o.modifiers.new('Mirror','MIRROR')
        m.use_axis = tuple(a in str(axis).upper() for a in 'XYZ')
        m.mirror_object = middle
        m.use_clip = False
        return o
    def array(o,count,step):
        m = o.modifiers.new('Array','ARRAY')
        m.count,m.use_relative_offset,m.use_constant_offset = int(max(1,min(200,count))),False,True
        m.constant_offset_displace = tuple(map(float,step))
        return o
    def solidify(o,thickness=1):
        m = o.modifiers.new('Solidify','SOLIDIFY')
        m.thickness = float(thickness)
        return o
    jk.bevel,jk.subsurf,jk.mirror,jk.array,jk.solidify = bevel,subsurf,mirror,array,solidify
    def box(w,d,h,at=(0,0,0),mat=None,round=None,turn=(0,0,0),name='Box'):
        o = solid(block(w,d,h),name,mat,at,turn,False)
        r = min(w,d,h)*.12 if round is None else min(float(round),min(w,d,h)*.49)
        return shade(bevel(o,r)) if r>0 else o
    def ball(rx,ry=None,rz=None,at=(0,0,0),mat=None,turn=(0,0,0),name='Ball'):
        return solid(egg(rx,rx if ry is None else ry,rx if rz is None else rz),name,mat,at,turn)
    def lathe(profile,at=(0,0,0),mat=None,turn=(0,0,0),name='Turned'):
        return solid(turned(profile),name,mat,at,turn)
    def cylinder(r,h,at=(0,0,0),mat=None,round=None,turn=(0,0,0),name='Cylinder'):
        b = min(r,h)*.12 if round is None else min(float(round),r*.9,h*.49)
        arc = [(r-b+b*math.sin(t),h/2-b+b*math.cos(t)) for t in (k/5*math.pi/2 for k in range(6))]
        return lathe([(0,h/2)]+arc+[(a,-z) for a,z in reversed(arc)]+[(0,-h/2)],at,mat,turn,name)
    def torus(r,thick,at=(0,0,0),mat=None,turn=(0,0,0),name='Ring'):
        rows = [[((r+thick*math.cos(b))*math.cos(a),(r+thick*math.cos(b))*math.sin(a),thick*math.sin(b)) for b in (k/20*math.tau for k in range(20))] for a in (i/64*math.tau for i in range(64))]
        n = 20
        verts = [p for q in rows for p in q]
        return solid(outward(verts,[(i*n+k,i*n+(k+1)%n,(i+1)%64*n+(k+1)%n,(i+1)%64*n+k) for i in range(64) for k in range(n)]),name,mat,at,turn)
    def prism(outline,depth,at=(0,0,0),mat=None,round=.8,turn=(0,0,0),curved=False,name='Plate'):
        o = solid(prism_shape(spline_outline(outline) if curved else [tuple(p[:2]) for p in outline],depth),name,mat,at,turn,False)
        return shade(bevel(o,min(round,depth*.45),3)) if round>0 else shade(o)
    jk.box,jk.ball,jk.lathe,jk.cylinder,jk.torus,jk.prism = box,ball,lathe,cylinder,torus,prism
    jk.outline = rounded_outline
    def curve(points,radii=1,mat=None,at=(0,0,0),closed=False,name='Curve'):
        """A real Blender curve with bevel depth. radii: one number, or one for each point."""
        c = bpy.data.curves.new(name,'CURVE')
        c.dimensions,c.resolution_u,c.bevel_resolution = '3D',10,5
        radii = list(radii) if isinstance(radii,(list,tuple)) else [radii]
        n = len(points)
        size = [radii[min(len(radii)-1,round(i*(len(radii)-1)/max(1,n-1)))] for i in range(n)]
        c.bevel_depth = max(.01,float(max(size)))
        if hasattr(c,'use_fill_caps'):
            c.use_fill_caps = True
        s = c.splines.new('BEZIER')
        s.bezier_points.add(n-1)
        for b,p,r in zip(s.bezier_points,points,size):
            b.co = tuple(map(float,p))
            b.handle_left_type = b.handle_right_type = 'AUTO'
            b.radius = max(.02,float(r))/c.bevel_depth
        s.use_cyclic_u = bool(closed)
        o = bpy.data.objects.new(name,c)
        bpy.context.collection.objects.link(o)
        o.location = tuple(map(float,at))
        if mat is not None:
            c.materials.append(material(mat))
        return o
    def limb(points,radii,mat=None,at=(0,0,0),name='Limb'):
        return solid(tube(points,radii,24),name,mat,at)
    def blob(balls,mat=None,soft=4,detail=1.,at=(0,0,0),name='Body'):
        """Balls [x,y,z,rx,ry,rz] that become one skin, like clay: Remesh, then Smooth."""
        verts,faces = [],[]
        for q in balls:
            x,y,z,rx = q[:4]
            v,f = egg(rx,q[4] if len(q)>4 else rx,q[5] if len(q)>5 else rx,28,14)
            faces += [tuple(i+len(verts) for i in g) for g in f]
            verts += [(a+x,b+y,c+z) for a,b,c in v]
        o = solid((verts,faces),name,mat,at)
        big = max(max(v[j] for v in verts)-min(v[j] for v in verts) for j in range(3))
        m = o.modifiers.new('Remesh','REMESH')
        m.mode,m.voxel_size,m.use_smooth_shade = 'VOXEL',max(big/110,min(big/45,big/70/max(.3,float(detail)))),True
        s = o.modifiers.new('Smooth','SMOOTH')
        s.factor,s.iterations = .5,int(max(0,min(60,soft*4)))
        return o
    jk.curve,jk.pipe,jk.limb,jk.blob = curve,curve,limb,blob
    def frozen(o):
        """The object with its modifiers worked in, as a plain mesh."""
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        if o.type!='MESH':
            n = bpy.data.objects.new(o.name,me)
            bpy.context.collection.objects.link(n)
            n.matrix_world = o.matrix_world.copy()
            bpy.data.objects.remove(o,do_unlink=True)
            return n
        o.modifiers.clear()
        o.data = me
        return o
    def cut(target,tool):
        """Takes tool out of target (Boolean). tool disappears."""
        m = target.modifiers.new('Cut','BOOLEAN')
        m.operation,m.object = 'DIFFERENCE',tool
        if hasattr(m,'solver'):
            m.solver = 'EXACT'
        target = frozen(target)
        bpy.data.objects.remove(tool,do_unlink=True)
        return target
    def move(o,at=None,turn=None,scale=None):
        if at is not None:
            o.location = tuple(map(float,at))
        if turn is not None:
            o.rotation_euler = tuple(math.radians(q) for q in turn)
        if scale is not None:
            o.scale = (scale,)*3 if isinstance(scale,(int,float)) else tuple(map(float,scale))
        return o
    def group(name,parts,at=(0,0,0),turn=(0,0,0)):
        """Parts that move together: an empty as their parent."""
        e = bpy.data.objects.new(name,None)
        bpy.context.collection.objects.link(e)
        for p in parts:
            if p is not None:
                p.parent = e
        return move(e,at,turn)
    jk.freeze,jk.cut,jk.move,jk.group = frozen,cut,move,group
    def find(name=''):
        """The parts of the model whose name has this word in it, also the parts inside a group with that name."""
        word,out = str(name).lower().rstrip('s'),[]
        def inside(o):
            while o is not None:
                if word in o.name.lower():
                    return True
                o = o.parent
            return False
        for o in bpy.context.scene.objects:
            if o.get('jarvis') and not o.get('jarvis_stage') and not o.get('jarvis_root') and inside(o):
                out.append(o)
        return out
    def which(what):
        return find(what) if isinstance(what,str) else list(what) if isinstance(what,(list,tuple,set)) else [what]
    def discard(what):
        """Takes parts away, only parts that Jarvis made."""
        for o in which(what):
            if o.get('jarvis') and not o.get('jarvis_stage'):
                bpy.data.objects.remove(o,do_unlink=True)
    def recolor(what=None,color='#c1121f',metallic=None,roughness=None):
        """Another color. what: a name, parts, or None for the main color of the whole model."""
        if what is None:
            names = set(str(bpy.context.scene.get('jarvis_main') or '').split('\n'))
        else:
            names = {t.material.name for o in which(what) if hasattr(o,'material_slots') for t in o.material_slots if t.material}
        done = 0
        for m in [m for m in bpy.data.materials if m.name in names]:
            m.diffuse_color = linear(color)
            for n in list(m.node_tree.nodes) if m.node_tree else ():
                if n.type=='BSDF_PRINCIPLED':
                    dye(m,n,linear(color))
                    done += 1
                    for key,value in (('Metallic',metallic),('Roughness',roughness)):
                        if value is not None:
                            loosen(m,n.inputs[key])
                            n.inputs[key].default_value = float(value)
        if not done:
            raise ValueError('Nothing here has a color that can be changed')
    def loosen(m,socket):
        for l in list(socket.links) if getattr(socket,'is_linked',False) else ():
            m.node_tree.links.remove(l)
    def dye(m,node,c):
        """The new color. A picture on the model keeps its light and dark, so eyes, seams and shadows stay. Car paint becomes plain."""
        socket,tree = node.inputs['Base Color'],m.node_tree
        if not getattr(socket,'is_linked',False) or PAINT.search(m.name):
            loosen(m,socket)
            socket.default_value = c
            return
        pick = lambda many,key:next(s for s in many if s.identifier==key)
        have = {n.label:n for n in tree.nodes if n.type=='MIX'}
        value = max(c[:3])
        for label,kind,b in (('Jarvis color','COLOR',c),('Jarvis depth','MULTIPLY',(value,value,value,1.))):
            mix = have.get(label)
            if not mix:
                mix = tree.nodes.new('ShaderNodeMix')
                mix.label,mix.data_type,mix.blend_type = label,'RGBA',kind
                pick(mix.inputs,'Factor_Float').default_value = 1.
                before = socket.links[0].from_socket
                tree.links.new(before,pick(mix.inputs,'A_Color'))
                tree.links.new(pick(mix.outputs,'Result_Color'),socket)
            pick(mix.inputs,'B_Color').default_value = b
    def stretch(what,x=1,y=1,z=1):
        """Wider, longer or higher, each part around its own middle. Of a group only the group itself."""
        parts = which(what)
        for o in parts:
            if o.parent not in parts:
                o.scale = (o.scale[0]*x,o.scale[1]*y,o.scale[2]*z)
    jk.find,jk.discard,jk.recolor,jk.stretch = find,discard,recolor,stretch
    def eye(r,at=(0,0,0),color='#2563eb',tall=1.,turn=(0,0,0),name='Eye'):
        """Looks to -Y."""
        shiny = lambda c:mat(c,0.,.1,1.) if isinstance(c,(str,tuple,list)) else c
        t = tall
        return group(name,[ball(r,r*.55,r*t,(0,0,0),shiny('#ffffff')),ball(r*.66,r*.3,r*.66*t,(0,-r*.36,-r*.04),shiny(color)),ball(r*.38,r*.2,r*.38*t,(0,-r*.54,-r*.04),shiny('#0b0d12')),
            ball(r*.17,r*.1,r*.17,(-r*.2,-r*.66,r*.27*t),jk.glow('#ffffff'))],at,turn)
    def wheel(r,w,at=(0,0,0),rim='#cbd5e1',spokes=5,name='Wheel'):
        """Stands, with its axle along X."""
        steel,tire = jk.metal(rim) if isinstance(rim,(str,tuple,list)) else rim,jk.rubber('#16181d')
        q = (0,90,0)
        prof = [(r*.68,-w*.46),(r*.9,-w*.5),(r*.98,-w*.4),(r,-w*.25),(r,w*.25),(r*.98,w*.4),(r*.9,w*.5),(r*.68,w*.46),(r*.66,0),(r*.68,-w*.46)]
        n = 64
        rows = [[(a*math.cos(t),a*math.sin(t),z) for a,z in prof[:-1]] for t in (i/n*math.tau for i in range(n))]
        k = len(prof)-1
        tread = solid(outward([p for s in rows for p in s],[(i*k+j,i*k+(j+1)%k,(i+1)%n*k+(j+1)%k,(i+1)%n*k+j) for i in range(n) for j in range(k)]),'Tire',tire,turn=q)
        parts = [tread,cylinder(r*.67,w*.5,(0,0,0),jk.metal('#3b424c'),r*.03,q),torus(r*.655,r*.035,(w*.42,0,0),steel,q),torus(r*.655,r*.035,(-w*.42,0,0),steel,q),cylinder(r*.16,w*.98,(0,0,0),steel,r*.03,q)]
        spokes = int(max(3,min(16,spokes)))
        for i in range(spokes):
            a = i/spokes*math.tau
            parts.append(box(w*.9,r*.13,r*.54,(0,-math.sin(a)*r*.38,math.cos(a)*r*.38),steel,r*.03,(math.degrees(a),0,0),'Spoke'))
        return group(name,parts,at)
    jk.eye,jk.wheel = eye,wheel
    def car(**o):
        """A whole car, 1:24. The same options as the car of the 3D studio."""
        look = {k:jk.__dict__[kind](c) for k,(kind,c) in car_colors(o).items()}
        parts = [solid(shape,name,look[m]) for name,shape,m in car_parts(o)]
        r,w,places = car_wheels(o)
        parts += [wheel(r,w,p,o.get('rims','#cfd6de'),o.get('spokes',5)) for p in places]
        for p in parts:
            for q in (p,*(p.children if p.type=='EMPTY' and hasattr(p,'children') else ())):
                q['jarvis_ready'] = 1
        return group('Car',parts)
    jk.car = car
    def creature(**o):
        """A whole animal or small monster out of the words of TRAITS. Its parts have names, so they can be changed one by one."""
        forms_of,_,k = anatomy(**o)
        look = dict(body='#6f8f5a',belly='#e8dcb8',accent='#4a3b2c')
        look.update({q:o[q] for q in look if o.get(q)})
        paint = {q:jk.skin(c) for q,c in look.items()}
        paint.update(dark=mat('#17120f',0.,.35),wing=jk.skin(o.get('wing') or look['accent']))
        big = lambda v:tuple(q*k for q in v)
        parts = []
        for kind,d,color,name in forms_of:
            if kind=='blob':
                o_ = [blob([[q*k for q in b] for b in d[0]],paint[color],d[1],1.5,name=name)]
            elif kind=='ball':
                o_ = [ball(d[0]*k,d[1]*k,d[2]*k,big(d[3]),paint[color],name=name)]
            elif kind=='limb':
                points = through([tuple(q) for q in d[0]],6*(len(d[0])-1)) if len(d[0])>2 else d[0]
                radii = [d[1][min(len(d[1])-1,int(t))]*(1-t%1)+d[1][min(len(d[1])-1,int(t)+1)]*(t%1) for t in (i/(len(points)-1)*(len(d[1])-1) for i in range(len(points)))]
                o_ = [limb([big(q) for q in points],[max(.02,r*k) for r in radii],paint[color],name=name)]
            elif kind=='cone':
                r,h,at,top = d
                o_ = [lathe([[q*k,z*k] for q,z in ((0,-h/2),(r*.9,-h/2),(r,-h*.42),(r*top,h/2),(0,h/2))],big(at),paint[color],name=name)]
            elif kind=='flat':
                shape,deep,at,turn,r = d
                o_ = [prism([(a*r*k,b*r*k) for a,b in shape],deep*k,big(at),paint[color],deep*k*.4,turn,True,name)]
            elif kind=='eye':
                r,at,high,turn = d
                o_ = [eye(r*k,big(at),o.get('eyes') or '#c98a1b',high,(0,0,turn),name)]
            elif kind=='spade':
                r,at = d
                o_ = [prism([(-r*.35*k,-r*k),(r*.35*k,-r*k),(r*.9*k,-r*.1*k),(0,r*1.3*k),(-r*.9*k,-r*.1*k)],r*.34*k,big((at[0],at[1],at[2]+r*.7)),paint[color],r*.12*k,name=name)]
            elif kind=='bat':
                s,size,at = d
                q = size*k
                bone,skin = paint['body'],paint['wing']
                rim = [(0,0),(12,20),(30,31),(48,24),(45,10),(38,4),(33,9),(27,-3),(21,-6),(16,1),(8,-7)]
                web = prism([(s*a*q,b*q) for a,b in (rim if s>0 else rim[::-1])],1.1*q,(0,0,0),skin,.3*q,name='Wing skin')
                rib = lambda *way:limb([(s*a*q,-.3*q,b*q) for a,b in way],[r*q for r in (2.3,1.7,1.2,.5)][-len(way):],bone,name='Wing bone')
                o_ = [group(name,[web,rib((0,0),(12,20),(30,31),(48,24)),rib((12,20),(33,20),(45,10)),rib((12,20),(24,10),(27,-3)),rib((12,20),(12,6),(8,-7))],big(at),(0,0,s*28))]
            else:
                s,size,at = d
                q = size*k
                feathers = [ball(5.4*q,1.7*q,(19-i*1.7)*q,(s*(5+i*3.4)*q,i*.9*q,-(11-i*1.2)*q),paint['wing'] if i%2 else paint['body'],(0,s*-(16+i*11),0),'Feather') for i in range(5)]
                o_ = [group(name,feathers+[ball(8*q,3.4*q,9*q,(s*4*q,-.6*q,-3*q),paint['body'],(0,-s*25,0),'Shoulder')],big(at),(0,0,s*14))]
            parts += o_
        for part_ in parts:
            for q in (part_,*(part_.children if part_.type=='EMPTY' else ())):
                q['jarvis_ready'] = 1
        return group('Creature',parts)
    jk.creature = creature
    def part(shape,size,at=(0,0,0),mat=None,name='Part',corner=None):
        """One part of a plan that fills its box exactly: 'box', 'slab', 'cylinder', 'ball', 'cone', 'ring', 'soft', or open at the top: 'tray' and 'cup'. size: along X, Y and Z. at: its middle."""
        w,d,h = size = [max(.05,float(q)) for q in size]
        kind = str(shape).lower()
        if kind in ('tray','cup'):
            wall = min(max(1.2,min(w,d)*.035),5.,min(w,d)*.2,h*.4)
            if kind=='cup':
                r = w/2
                o = lathe([[0,-h/2],[r-wall*.3,-h/2],[r,-h/2+wall*.3],[r,h/2-wall*.3],[r-wall*.3,h/2],[r-wall*.7,h/2],[r-wall,h/2-wall*.3],[r-wall,-h/2+wall*1.3],[r-wall*1.4,-h/2+wall],[0,-h/2+wall]],at,mat,name=name)
                o.scale = (1,d/w,1)
                return o
            r = min(min(w,d)*.1 if corner is None else float(corner),min(w,d)*.45)
            rings = [[(x,y,z) for x,y in rounded_outline(a,b,q)] for a,b,q,z in ((w,d,r,-h/2),(w,d,r,h/2),(w-2*wall,d-2*wall,max(r-wall,.3),h/2),(w-2*wall,d-2*wall,max(r-wall,.3),-h/2+wall))]
            n = len(rings[0])
            faces = [tuple(range(n-1,-1,-1)),tuple(range(3*n,4*n))]+[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(3) for i in range(n)]
            return shade(bevel(solid(([v for ring in rings for v in ring],faces),name,mat,at,(0,0,0),False),wall*.3,2))
        thin = size.index(min(size))
        turn = ((0,0,90),(0,0,0),(90,0,0))[thin]                    # for a flat drawing: which way it is thick
        flat = [(d,h),(w,h),(w,d)][thin]
        if 'slab' in kind or 'plate' in kind:
            r = min(flat)*.12 if corner is None else float(corner)
            return prism(rounded_outline(*flat,r),size[thin],at,mat,min(.8,size[thin]*.3),turn,name=name)
        if 'cylinder' in kind or 'ring' in kind or 'torus' in kind or 'disc' in kind:
            m = re.search(r'along ([xyz])',kind)
            # Without a word about it, it stands along the side that differs from the other two
            along = 'xyz'.index(m[1]) if m else thin if 'ring' in kind or 'torus' in kind else max(range(3),key=lambda k:-abs(size[k-1]-size[k-2])/max(size[k-1],size[k-2])+(.001 if k==2 else 0))
            a,b = [(h,d),(w,h),(w,d)][along]
            turn = ((0,90,0),(90,0,0),(0,0,0))[along]
            if 'ring' in kind or 'torus' in kind:
                thick = min(size[along],a*.45)/2
                o = torus(a/2-thick,thick,at,mat,turn,name)
            else:
                o = cylinder(a/2,size[along],at,mat,corner,turn,name)
            o.scale = (1,b/a,1)
            return o
        if 'ball' in kind or 'egg' in kind or 'sphere' in kind:
            return ball(w/2,d/2,h/2,at,mat,name=name)
        if 'cone' in kind:
            o = lathe([[0,-h/2],[w/2*.94,-h/2],[w/2,-h/2+min(h,w)*.04],[w*.09,h/2-w*.03],[w*.05,h/2],[0,h/2]],at,mat,name=name)
            o.scale = (1,d/w,1)
            return o
        return box(w,d,h,at,mat,min(size)*.34 if 'soft' in kind else corner,name=name)
    jk.part = part
    def asset(name,color=None,metallic=None,roughness=None):
        """A model from the internet, out of the folder with downloaded models. LARGE units large, in the middle, on the floor."""
        import mathutils
        import numpy as np
        if not re.fullmatch(r'[a-z0-9_]{1,60}\.(?:glb|gltf|obj|stl)',str(name)):
            raise ValueError('That is not the name of a downloaded model')
        path = os.path.join(assets,name)
        if not assets or not os.path.isfile(path):
            raise ValueError('That model is not in the folder with downloaded models')
        scene,end = bpy.context.scene,name.rsplit('.',1)[1]
        before = {o.name for o in bpy.data.objects}
        if end in ('glb','gltf'):
            exporter(bpy.ops.import_scene.gltf,filepath=path,merge_vertices=True,disable_bone_shape=True)
        elif end=='obj':
            exporter(bpy.ops.wm.obj_import,filepath=path)
        elif bpy.app.version>=(4,1):
            exporter(bpy.ops.wm.stl_import,filepath=path)
        else:
            bpy.ops.import_mesh.stl(filepath=path)
        bpy.context.view_layer.update()
        new = [o for o in bpy.data.objects if o.name not in before]
        dg = bpy.context.evaluated_depsgraph_get()
        found = []
        for o in new:
            if o.type!='MESH' or any(c.name.startswith('glTF_not_exported') for c in o.users_collection) or not o.visible_get():
                continue
            # The pose of a figure and every parent are worked into the mesh, so each part stands on its own
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
            drawn = {i for i,m in enumerate(me.materials) if m and (OUTLINE.search(m.name) or len(me.polygons)<=12 and re.match(r'(?i)(?:floor|ground|shadow|backdrop|background)',m.name))}
            if drawn:
                # A black skin around the model that draws its outline in games. Here it would cover the model
                bm = bmesh.new()
                bm.from_mesh(me)
                bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index in drawn],context='FACES')
                bm.to_mesh(me)
                bm.free()
            if not len(me.polygons):
                continue
            w = o.evaluated_get(dg).matrix_world.copy()
            me.transform(w)
            if w.determinant()<0:
                me.flip_normals()
            pts = np.empty(len(me.vertices)*3,np.float32)
            me.vertices.foreach_get('co',pts)
            pts = pts.reshape(-1,3)
            if not np.isfinite(pts).all():
                continue
            found.append(dict(name=known_as(o),mesh=me,box=(pts.min(0).tolist(),pts.max(0).tolist()),count=len(pts)))
        for o in new:
            bpy.data.objects.remove(o,do_unlink=True)
        for q in [q for q in found if backdrop(q,found)]:
            found.remove(q)
        if not found:
            raise ValueError('There is no shape in this file')
        low,high = around([q['box'] for q in found])
        largest = max(high[j]-low[j] for j in range(3))
        if largest<=0:
            raise ValueError('There is no shape in this file')
        k = LARGE/largest
        middle = mathutils.Vector(((low[0]+high[0])/2,(low[1]+high[1])/2,low[2]))
        parts = []
        for q in found:
            me = q['mesh']
            own = mathutils.Vector([(q['box'][0][j]+q['box'][1][j])/2 for j in range(3)])
            me.transform(mathutils.Matrix.Scale(k,4)@mathutils.Matrix.Translation(-own))
            o = bpy.data.objects.new(q['name'],me)
            bpy.context.collection.objects.link(o)
            o.location = (own-middle)*k
            o['jarvis_ready'] = 1
            parts.append(o)
            if not getattr(me,'has_custom_normals',False):
                if len(me.polygons)<200_000:
                    shade(o)
                else:
                    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
            if not me.materials:
                me.materials.append(mat('#b9bec7',.1,.42,.3))
        used = {m.name:m for o in parts for m in o.data.materials if m}
        for m in used.values():
            lit(m)
        if len(used)==1 and len(parts)>3 and not any(n.type=='TEX_IMAGE' for n in next(iter(used.values())).node_tree.nodes):
            # Everything in one plain color: at least the wheels, lights and glass get their own
            for word,look in ((r'(?i)glass|window|windshield',jk.glass()),(r'(?i)tire|tyre|wheel|rubber|pedal|saddle|seat',jk.rubber('#1b1d21')),(r'(?i)chain|axle|disc|brake|rim|spoke|gear|crank',jk.metal('#8d949e'))):
                for o in parts:
                    if re.search(word,o.name) and o.data.materials[0].name in used:
                        o.data.materials[0] = look
        root = group(re.sub('_',' ',name.rsplit('.',1)[0]).capitalize(),parts)
        scene['jarvis_asset'] = 1
        scene['jarvis_main'] = '\n'.join(main_materials(parts,used))
        if color:
            try:
                recolor(None,color,metallic,roughness)
                scene['jarvis_colored'] = 1
            except ValueError:
                scene['jarvis_colored'] = 0
        return root
    def lit(m):
        """Some models carry their light in their colors. They become a normal material, so lamps and new colors work on them."""
        tree = m.node_tree
        if not tree or any(n.type=='BSDF_PRINCIPLED' for n in tree.nodes):
            return
        glow = next((n for n in tree.nodes if n.type=='EMISSION'),None)
        out = next((n for n in tree.nodes if n.type=='OUTPUT_MATERIAL'),None)
        if not glow or not out:
            return
        node = tree.nodes.new('ShaderNodeBsdfPrincipled')
        node.inputs['Roughness'].default_value = .6
        color = glow.inputs['Color']
        node.inputs['Base Color'].default_value = tuple(color.default_value)
        picture = next((n for n in tree.nodes if n.type=='TEX_IMAGE'),None)
        if color.is_linked:
            tree.links.new(color.links[0].from_socket,node.inputs['Base Color'])
            for n in tree.nodes:
                if n.type=='MIX' and n.label=='Color Factor' and picture:
                    for q in n.inputs:           # a picture times black is black: that only works in the program it came from
                        if q.identifier=='B_Color' and not q.is_linked and max(q.default_value[:3])<.02:
                            q.default_value = (1.,1.,1.,1.)
        if picture and any(l.from_node==picture and l.from_socket.name=='Alpha' for l in tree.links):
            tree.links.new(picture.outputs['Alpha'],node.inputs['Alpha'])
        for l in list(out.inputs['Surface'].links):
            tree.links.remove(l)
        tree.links.new(node.outputs[0],out.inputs['Surface'])
    def known_as(o):
        """Its name, or that of what it belongs to when it is only called Object_12."""
        while o is not None:
            name = re.sub(r'[._]\d+$','',o.name)
            if not re.fullmatch(r'(?i)(?:object|mesh|node|defaultmaterial|default|polymsh|polysurface|cube|sphere|cylinder|plane|root ?node|root|sketchfab[ _.]model|gltf[ _]scenerootnode|scene|material|group|geometry|[0-9a-f]{16,}.*)?[\W_\d]*(?:mesh)?',name):
                return name[:50]
            o = o.parent
        return 'Part'
    def main_materials(parts,used):
        """The names of the materials that make the color of the whole: the largest surface that is not glass, tire or light."""
        import numpy as np
        area = {}
        for o in parts:
            me = o.data
            n = len(me.polygons)
            size,which_ = np.empty(n,np.float32),np.empty(n,np.int32)
            me.polygons.foreach_get('area',size)
            me.polygons.foreach_get('material_index',which_)
            for i,m in enumerate(me.materials):
                if m and m.name in used:
                    area[m.name] = area.get(m.name,0.)+float(size[which_==i].sum())
        if not area:
            return []
        weigh = lambda n:area[n]*(6 if PAINT.search(n) else 1)*(.04 if NOT_MAIN.search(n) else 1)
        first = max(area,key=weigh)
        # A scan is cut in pieces: material0000, material0001
        stem = lambda n:re.sub(r'[\W\d_]+$','',n)
        return [first]+[n for n in area if n!=first and not NOT_MAIN.search(n) and (PAINT.search(first) and PAINT.search(n) or re.search(r'\d{3,}$',n) and stem(n)==stem(first))]
    jk.asset = asset
    return jk

# ---- running a program ----

def safe_builtins():
    import builtins
    names = [n for n in dir(builtins) if not n.startswith('_') and n not in BLOCKED]
    out = {n:getattr(builtins,n) for n in names}
    def importing(name,globals=None,locals=None,fromlist=(),level=0):
        if level or name.split('.')[0] not in MAY_IMPORT:
            raise ImportError('import '+name+' is not allowed')
        return __import__(name,globals,locals,fromlist,level)
    out['__import__'] = importing
    out['__build_class__'] = builtins.__build_class__
    return out

def workspace(bpy,assets=''):
    """What a program can reach."""
    import bmesh
    import mathutils
    return dict(__builtins__=safe_builtins(),__name__='__main__',bpy=bpy,bmesh=bmesh,mathutils=mathutils,math=math,random=random,jk=toolbox(bpy,assets))

def execute(bpy,code,space=None,assets=''):
    wrong = check(code,space is not None)
    if wrong:
        raise PermissionError(wrong)
    space = workspace(bpy,assets) if space is None else space
    exec(compile(code,'model.py','exec'),space)
    return space

def by_statement(bpy,code,assets,errors):
    """The program of a model that has a plan. A statement that fails is left out, because the plan can put its part there. More than a few: the whole program is wrong."""
    wrong = check(code)
    if wrong:
        raise PermissionError(wrong)
    space,rows = workspace(bpy,assets),ast.parse(code).body
    for n in rows:
        before = set(bpy.data.objects)
        try:
            exec(compile(ast.Module([n],[]),'model.py','exec'),space)
        except Exception as exc:
            errors.append(mistake(exc))
            if len(errors)>max(1,len(rows)//6):
                raise
            for o in set(bpy.data.objects)-before:             # half a part
                bpy.data.objects.remove(o,do_unlink=True)
    return space

def mistake(exc):
    """One line for the model: what went wrong, and in which line of its own program."""
    at = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename=='model.py']
    return f'{type(exc).__name__}: {str(exc)[:400]}'+(f' (line {at[-1]})' if at else '')

SHAPES = ('MESH','CURVE','SURFACE','META','FONT')
def triangles(bpy,objects):
    """All visible triangles, as they look with every modifier, in world coordinates."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objects:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        if me is None:
            continue
        me.calc_loop_triangles()
        w = e.matrix_world
        flip = w.determinant()<0
        pts = [tuple(w@v.co) for v in me.vertices]
        for t in me.loop_triangles:
            a,b,c = t.vertices
            out.append((pts[a],pts[c],pts[b]) if flip else (pts[a],pts[b],pts[c]))
        e.to_mesh_clear()
    return out

# ---- looking at what was built ----

def refine(jk,objects):
    """Every part with hard edges gets a Bevel and smooth shading, also when the program forgot it."""
    done = 0
    for o in objects:
        if o.type!='MESH' or o.get('jarvis_ready') or not 0<len(o.data.polygons)<4000 or any(m.type in ('BEVEL','SUBSURF','REMESH') for m in o.modifiers):
            continue
        thin = min([q for q in o.dimensions if q>.01] or [1])
        jk.bevel(o,min(2.,max(.05,thin*.05)),3)
        jk.shade(o)
        done += 1
    return done

def forms(bpy,objects):
    """[(object, box, tree)] as it looks with every modifier. The tree finds the nearest place on its skin."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    dg,out = bpy.context.evaluated_depsgraph_get(),[]
    for o in objects:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        if me is None or not len(me.vertices):
            continue
        w = np.array(e.matrix_world)
        pts = np.empty(len(me.vertices)*3,np.float32)
        me.vertices.foreach_get('co',pts)
        pts = pts.reshape(-1,3)@w[:3,:3].T+w[:3,3]
        me.calc_loop_triangles()
        tris = np.empty(len(me.loop_triangles)*3,np.int32)
        me.loop_triangles.foreach_get('vertices',tris)
        out.append((o,(pts.min(0).tolist(),pts.max(0).tolist()),BVHTree.FromPolygons(pts.tolist(),tris.reshape(-1,3).tolist()),pts[::max(1,len(pts)//160)].tolist()))
        e.to_mesh_clear()
    return out

def family(o):
    """The names of an object and of the groups it is in."""
    out = []
    while o is not None and not o.get('jarvis_root'):
        out.append(plain(o.name))
        o = o.parent
    return out

def compare(bpy,objects,plan):
    """(planned parts that are missing or not where they belong, objects to take away). The plan is the measure, not the program."""
    parts,size = plan.get('parts') or [],plan.get('size')
    if not parts or not size:
        return [],[]
    seen = forms(bpy,[o for o in objects if o.type in SHAPES and o.visible_get()])
    slack = .04*max(size)
    whole = [-size[0]/2,-size[1]/2,0.],[size[0]/2,size[1]/2,size[2]]
    again,away,known,loosely = [],[],set(),[]
    for p in parts:
        mine = [(o,b) for o,b,_,_ in seen if plain(p['name']) in family(o)]
        known |= {o.name for o,_ in mine}
        if not mine:
            if not any(matches(p['name'],n) for o,_,_,_ in seen for n in family(o)):
                again.append(p['name'])
            loosely.append(p['name'])
            continue
        if any(o.get('jarvis_ready') for o,_ in mine):
            continue
        low,high = around([b for _,b in mine])
        off = [max(abs(low[j]-(p['at'][j]-p['size'][j]/2)),abs(high[j]-(p['at'][j]+p['size'][j]/2))) for j in range(3)]
        if any(off[j]>max(min(slack,2*p['size'][j]),.3*p['size'][j]) for j in range(3)):
            again.append(p['name'])
            away += [o for o,_ in mine]
    for o,(low,high),_,_ in seen:
        if o.name in known or o.get('jarvis_ready') or any(matches(p,n) for p in loosely for n in family(o)):
            continue                                 # "Screen trim" is only the screen when there is no "Screen"
        # Not in the plan: a detail is welcome, something that sticks out or covers the model is not
        out = any(low[j]<whole[0][j]-slack*.35 or high[j]>whole[1][j]+slack*.35 for j in range(3))
        if out or sorted((high[j]-low[j])/size[j] for j in range(3))[1]>.5:
            away.append(o)
    return again,away

def mend(bpy,space,mine,plan):
    """Everything that is done to a finished build. mine(): its objects now. Parts that the program forgot or put in a wrong place come straight out of the plan."""
    plan,redone,dropped = plan or {},[],[]
    lines = plan.get('lines') or {}
    turned = False
    refine(space['jk'],mine())
    bpy.context.view_layer.update()
    turned = stand(bpy,mine(),plan)
    for _ in range(2):
        again,away = compare(bpy,mine(),plan)
        again = [n for n in again if n in lines]
        dropped += [plain(o.name) for o in away]
        for o in away:
            bpy.data.objects.remove(o,do_unlink=True)
        if again:
            before = {o.name for o in bpy.data.objects}
            execute(bpy,'\n'.join(lines[n] for n in again),space)
            for o in bpy.data.objects:
                if o.name not in before:
                    o['jarvis'] = 1
        redone += again
        bpy.context.view_layer.update()
        if not again and not away:
            break
    report = inspect(bpy,mine(),plan)
    names = sorted(set(redone))
    return dict(report,turned=turned,redone=names,dropped=sorted(set(dropped)-{plain(n) for n in names}))

def stand(bpy,objects,plan):
    """Turns a model that stands on its head. The heights in the plan say what belongs at the top."""
    import mathutils
    pairs = []
    seen = forms(bpy,[o for o in objects if o.type in SHAPES and o.visible_get()])
    for p in plan.get('parts') or []:
        hits = [b for o,b,_,_ in seen if plain(p['name']) in family(o)]
        if hits:
            low,high = around(hits)
            pairs.append((p['at'][2],(low[2]+high[2])/2))
    if not upside_down(pairs):
        return False
    low,high = around([b for _,b,_,_ in seen])
    over = mathutils.Matrix.Translation((0,0,low[2]+high[2]))@mathutils.Matrix.Rotation(math.pi,4,'X')
    for o in [o for o in objects if o.parent is None]:
        o.matrix_world = over@o.matrix_world
    bpy.context.view_layer.update()
    return True

def inspect(bpy,objects,plan=None):
    """Puts loose parts against the rest. Says what it did."""
    import mathutils
    plan = plan or {}
    parts = [p for p in plan.get('parts') or [] if isinstance(p,dict)]
    report = dict(moved=[],loose=[])
    look = lambda:forms(bpy,[o for o in objects if o.type in SHAPES and o.visible_get()])
    def shift(some,by):
        """Moves objects in the world. What hangs under another one of them comes along by itself."""
        names = {o.name for o in some}
        def above(o):
            while o.parent is not None:
                o = o.parent
                if o.name in names:
                    return True
            return False
        for o in [o for o in some if not above(o)]:
            o.matrix_world = by@o.matrix_world
        bpy.context.view_layer.update()
    seen = look()
    if not seen:
        return report
    alone = {plain(p['name']) for p in parts if p.get('separate')}
    for turn in range(4):
        low,high = around([b for _,b,_,_ in seen])
        largest = max(high[j]-low[j] for j in range(3))
        room = max(largest*.006,1e-6)
        def nearest(i,j):
            """(distance, from, to) between two parts."""
            best = None
            for a,b,back in ((i,j,False),(j,i,True)):
                for v in seen[a][3]:
                    hit = seen[b][2].find_nearest(v)
                    if hit[0] is not None and (best is None or hit[3]<best[0]):
                        best = (hit[3],hit[0],mathutils.Vector(v)) if back else (hit[3],mathutils.Vector(v),hit[0])
            return best
        def touch(i,j):
            if seen[i][0].get('jarvis_ready') and seen[j][0].get('jarvis_ready'):
                return True
            a,b = seen[i][1],seen[j][1]
            if not near(a,b,room):
                return False
            if seen[i][2].overlap(seen[j][2]) or any(all(p[0][k]>=q[0][k] and p[1][k]<=q[1][k] for k in range(3)) for p,q in ((a,b),(b,a))):
                return True
            d = nearest(i,j)
            return bool(d) and d[0]<=room
        groups = islands(len(seen),touch)
        weight = lambda g:sum(bulk(seen[i][1]) for i in g)
        body = max(groups,key=weight)
        def stands(g):
            """Something of its own on the floor, such as a chair next to a table."""
            floor = min(seen[i][1][0][2] for i in g)-low[2]<=room*2
            return floor and (len(g)>2 or weight(g)>.15*weight(body)) or all(plain(seen[i][0].name) in alone for i in g)
        loose = [g for g in groups if g is not body and not stands(g)]
        report['loose'] = sorted({plain(seen[i][0].name) for g in loose for i in g})
        if not loose or turn==3:
            break
        for g in loose:
            ways = [d for i in g for j in sorted(body,key=lambda j:sum(q*q for q in gap(seen[i][1],seen[j][1])))[:6] for d in [nearest(i,j)] if d]
            if ways:
                d,a,b = min(ways,key=lambda w:w[0])
                shift([seen[i][0] for i in g],mathutils.Matrix.Translation((b-a)*(1+room*.6/max(d,1e-9))))
                report['moved'] += [plain(seen[i][0].name) for i in g]
        seen = look()
    report['moved'] = sorted(set(report['moved']))
    return report

def stl(path,tris):
    with open(path,'wb') as f:
        f.write(b'Made by Jarvis with Blender'.ljust(80,b' ')+struct.pack('<I',len(tris)))
        for a,b,c in tris:
            n = unit(cross([b[i]-a[i] for i in range(3)],[c[i]-a[i] for i in range(3)]))
            f.write(struct.pack('<12fH',*n,*a,*b,*c,0))

def ground(bpy,objects,name='Model'):
    """Everything under one parent, in the middle, with its lowest point at Z=0."""
    root = bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(root)
    for o in objects:
        if o.parent is None and o is not root:
            o.parent = root
    bpy.context.view_layer.update()
    pts = [p for t in triangles(bpy,[o for o in objects if o.type in SHAPES and o.visible_get()]) for p in t]
    if not pts:
        raise ValueError('The program made no visible object')
    low,high = [min(p[j] for p in pts) for j in range(3)],[max(p[j] for p in pts) for j in range(3)]
    if not all(math.isfinite(q) for q in low+high):
        raise ValueError('The model has points that are not numbers')
    root.location = (-(low[0]+high[0])/2,-(low[1]+high[1])/2,-low[2])
    bpy.context.view_layer.update()
    return root,[high[j]-low[j] for j in range(3)]

def exporter(op,**wanted):
    """Only the settings that this version of Blender knows."""
    known = {p.identifier for p in op.get_rna_type().properties}
    return op(**{k:v for k,v in wanted.items() if k in known})

PRINT = 50.                           # a downloaded model is 2 units large in the window, and 100 millimeters in the files
def enlarged(tris,k):
    return tris if k==1 else [tuple(tuple(q*k for q in p) for p in t) for t in tris]

def headless(job):
    """One job: an empty scene, the program, then .blend, .stl and .glb."""
    import bpy
    out = dict(ok=False,blender='.'.join(map(str,bpy.app.version)))
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o,do_unlink=True)
    for kind in (bpy.data.meshes,bpy.data.materials,bpy.data.cameras,bpy.data.lights):
        for d in list(kind):
            kind.remove(d)
    units = bpy.context.scene.unit_settings
    units.system,units.scale_length,units.length_unit = 'METRIC',.001,'MILLIMETERS'
    try:
        errors = []
        planned = bool((job.get('plan') or {}).get('lines'))
        space = by_statement(bpy,job['code'],job.get('assets',''),errors) if planned else execute(bpy,job['code'],assets=job.get('assets',''))
        out['skipped'] = errors[:9]
        objects = list(bpy.context.scene.objects)
        ready = bool(bpy.context.scene.get('jarvis_asset'))
        if ready:
            units.scale_length,units.length_unit = 1.,'METERS'
        else:
            out['checked'] = mend(bpy,space,lambda:list(bpy.context.scene.objects),job.get('plan'))
            objects = list(bpy.context.scene.objects)
        for o in objects:
            for m in o.modifiers if o.type=='MESH' else ():
                if m.type=='SUBSURF':
                    m.levels = min(m.levels,3)
        root,size = ground(bpy,objects,job['title'])
    except BaseException as exc:                    # also SystemExit: the reason has to reach Jarvis
        out['error'] = mistake(exc)
        return out
    shapes = [o for o in objects if o.type in SHAPES and o.visible_get()]
    tris = triangles(bpy,shapes)
    if len(tris)>900_000:
        # Too heavy for the viewer: less fine
        for o in shapes:
            for m in o.modifiers:
                if m.type=='SUBSURF':
                    m.levels = min(m.levels,1)
                elif m.type=='REMESH':
                    m.voxel_size *= 2
        bpy.context.view_layer.update()
        tris = triangles(bpy,shapes)
    k = PRINT if ready else 1
    stl(job['out']+'.stl',enlarged(tris,k))
    bpy.context.preferences.filepaths.save_version = 0
    with_pack = getattr(bpy.ops.file,'pack_all',None)
    if with_pack:
        try:
            with_pack()
        except RuntimeError:
            pass
    bpy.ops.wm.save_as_mainfile(filepath=job['out']+'.blend',check_existing=False)
    # A .glb is in meters, so the parent makes it 1000 times smaller for this one file
    root.scale = (.001*k,)*3
    root.location = tuple(q*.001*k for q in root.location)
    bpy.context.view_layer.update()
    exporter(bpy.ops.export_scene.gltf,filepath=job['out']+'.glb',export_format='GLB',export_apply=True,export_yup=True,use_visible=True,export_cameras=False,export_lights=False,export_animations=False,check_existing=False)
    if not os.path.isfile(job['out']+'.glb'):
        out['error'] = 'Blender did not write the .glb file'
        return out
    out.update(ok=True,asset=ready,colored=bpy.context.scene.get('jarvis_colored'),size=[round(q*k,1) for q in size],triangles=len(tris),objects=len(shapes),materials=len({s.material.name for o in shapes for s in o.material_slots if s.material}))
    return out

def pieces(code):
    """The statements of a program one by one, so each of them can be seen."""
    try:
        return [t for t in (ast.get_source_segment(code,n) for n in ast.parse(code).body) if t]
    except SyntaxError:
        return [code]

STAGE = re.compile(r'^#+[ \t]*(?:step|stage)\b[ \t]*\d*[ \t]*[:.)-]*[ \t]*(.*)$',re.I|re.M)
def stages(code,ready=False):
    """[(name, code)] at the lines "# Step 2: wheels". ready: the program is still being written, so the last part is left out."""
    # A line inside a loop is no border: then the code after it is indented. As long as that code is not written yet, nobody knows
    marks = []
    for m in STAGE.finditer(code):
        after = next((l for l in code[m.end():].split('\n')[1:] if l.strip() and not l.lstrip().startswith('#')),None)
        if after is None and ready:
            break
        if after is None or not after[0].isspace():
            marks.append(m)
    if not marks:
        return [] if ready else [('Model',code)]
    out,begin = [],0
    names = [m[1].strip() or 'Model' for m in marks]
    ends = [m.start() for m in marks[1:]]+([] if ready else [len(code)])
    name = names[0]
    for n,end in enumerate(ends):
        text = code[begin:end]
        try:
            ast.parse(text)
        except SyntaxError:
            # The line stood inside a loop: this part goes on
            if n<len(ends)-1 or ready:
                continue
        out.append((name[:60],text))
        begin,name = end,names[n+1] if n+1<len(names) else 'Model'
    return out

class Live:
    """Building in the window that is open. Each job is a generator that yields how long to wait, so the window goes on between two steps.

    Every new model gets a scene of its own in the file: what the user has made stays where it is, and nothing is wiped.
    """
    def __init__(self,bpy,exports):
        self.bpy,self.exports = bpy,exports          # exports: the only folder where files are written
        self.assets = os.path.join(exports,'cache')  # downloaded models
        self.space = None
        self.framed = False
        self.view = None                             # how the viewport was left, to see if the user has turned it
        self.answer = None

    # ---- the window ----
    def place(self):
        """(window, area, region) of the largest 3D Viewport"""
        best = None
        for w in self.bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type=='VIEW_3D':
                    r = next((r for r in a.regions if r.type=='WINDOW'),None)
                    if r and (not best or a.width*a.height>best[1].width*best[1].height):
                        best = w,a,r
        return best

    def inside(self):
        """Timers have no window of their own, so it is given to them."""
        w,a,r = self.place()
        return self.bpy.context.temp_override(window=w,area=a,region=r)

    def scene(self):
        spot = self.place()
        return spot and spot[0].scene

    def tell(self,text=None):
        for w in self.bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type=='VIEW_3D':
                    a.header_text_set(text)
                    a.tag_redraw()

    def tell_again(self):
        """Draws the window again."""
        for w in self.bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type=='VIEW_3D':
                    a.tag_redraw()

    def shading(self,kind):
        for w in self.bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type=='VIEW_3D':
                    a.spaces.active.shading.type = kind
                    a.tag_redraw()

    def bounds(self):
        import mathutils
        pts = [o.matrix_world@mathutils.Vector(c) for o in self.mine() if o.type in SHAPES for c in o.bound_box]
        if not pts:
            return None
        low,high = [min(p[j] for p in pts) for j in range(3)],[max(p[j] for p in pts) for j in range(3)]
        return [(low[j]+high[j])/2 for j in range(3)],max(1.,math.dist(low,high)/2)

    def look(self):
        """Keeps the model in the picture, until the user turns or zooms by himself."""
        import mathutils
        spot,box = self.place(),self.bounds()
        if not spot or not box:
            return
        eye,first = spot[1].spaces.active,not self.framed
        self.framed = True
        r = eye.region_3d
        if not first and self.view and (abs(r.view_distance-self.view[0])>self.view[0]*.01 or max(abs(r.view_location[j]-self.view[1][j]) for j in range(3))>self.view[0]*.01):
            self.view = None
        if first:
            r.view_perspective = 'PERSP'
            r.view_rotation = mathutils.Vector((.8,-1.35,.62)).to_track_quat('Z','Y')
        elif not self.view:
            return
        middle,radius = box
        r.view_location = middle
        r.view_distance = radius*3.1
        eye.clip_start,eye.clip_end = max(.01,radius/200),max(eye.clip_end,radius*60)
        self.view = radius*3.1,tuple(middle)

    # ---- the objects ----
    def mine(self):
        """What Jarvis built in this scene, without his lights and camera."""
        return [o for o in self.scene().objects if o.get('jarvis') and not o.get('jarvis_stage')]

    def studio(self):
        """Three soft lights and a camera, as large as the model needs."""
        import mathutils
        bpy,scene = self.bpy,self.scene()
        middle,radius = self.bounds() or ([0,0,60],100)
        have = {o.get('jarvis_stage'):o for o in scene.objects if o.get('jarvis_stage')}
        home = mathutils.Vector(middle)
        for name,way,power,size,color in (('Key light',(.9,-1.2,1.3),9,1.6,(1,.95,.88)),('Fill light',(-1.5,-.8,.5),3,2.2,(.82,.90,1)),('Rim light',(-.4,1.5,1.2),8,1.2,(1,1,1))):
            o = have.get(name)
            if not o:
                light = bpy.data.lights.new(name,'AREA')
                light.color = color
                o = bpy.data.objects.new(name,light)
                o['jarvis_stage'] = name
                scene.collection.objects.link(o)
            v = mathutils.Vector(way).normalized()
            far = radius*3.2
            o.location = home+v*far
            o.rotation_mode = 'QUATERNION'
            o.rotation_quaternion = v.to_track_quat('Z','Y')
            o.data.size,o.data.energy = radius*size,power*far*far
        o = have.get('Camera')
        if not o:
            o = bpy.data.objects.new('Jarvis camera',bpy.data.cameras.new('Jarvis camera'))
            o['jarvis_stage'] = 'Camera'
            scene.collection.objects.link(o)
        v = mathutils.Vector((.8,-1.35,.5)).normalized()
        o.data.lens = 60
        o.data.clip_start,o.data.clip_end = max(.01,radius/200),radius*60
        o.location = home+v*radius*4.1
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = v.to_track_quat('Z','Y')
        scene.camera = o

    def settle(self):
        """All parts under one parent, in the middle, on the floor. Returns the size."""
        bpy,scene = self.bpy,self.scene()
        root = next((o for o in scene.objects if o.get('jarvis_root')),None)
        if not root:
            root = bpy.data.objects.new(scene.get('jarvis_title','Model'),None)
            root['jarvis'] = root['jarvis_root'] = 1
            scene.collection.objects.link(root)
        for o in self.mine():
            if o.parent is None and o is not root:
                o.parent = root
        bpy.context.view_layer.update()
        shown = [o for o in self.mine() if o.type in SHAPES and o.visible_get()]
        if scene.get('jarvis_asset'):
            # Heavy, and nothing on it is turned, so the corners of the boxes say the same
            import mathutils
            pts = [tuple(o.matrix_world@mathutils.Vector(c)) for o in shown for c in o.bound_box]
        else:
            pts = [p for t in triangles(bpy,shown) for p in t]
        if not pts:
            return None
        low,high = [min(p[j] for p in pts) for j in range(3)],[max(p[j] for p in pts) for j in range(3)]
        at = root.location
        root.location = (at[0]-(low[0]+high[0])/2,at[1]-(low[1]+high[1])/2,at[2]-low[2])
        bpy.context.view_layer.update()
        # The color of the largest part is the main color
        area = {}
        for o in self.mine():
            if o.type in SHAPES:
                a,b,c = o.dimensions
                for t in o.material_slots:
                    if t.material:
                        area[t.material.name] = area.get(t.material.name,0)+a*b+b*c+a*c
        if area and not scene.get('jarvis_asset'):
            scene['jarvis_main'] = max(area,key=area.get)
        return [round(high[j]-low[j],3 if scene.get('jarvis_asset') else 1) for j in range(3)]

    # ---- the jobs ----
    def job(self,ask):
        """A generator for one request. The answer is in self.answer when it is done."""
        self.answer = dict(ok=False,error='unknown action')
        name = str(ask.get('action',''))
        if name not in ('ping','stage','exec_steps','check','finish','describe','view','clear','undo','export','render'):
            return
        if name!='ping' and not self.place():
            self.answer = dict(ok=False,say='There is no 3D Viewport open in Blender. Open the Layout tab at the top, then ask me again.')
            return
        if name in ('stage','exec_steps','check','clear','undo') and self.bpy.context.mode!='OBJECT':
            self.answer = dict(ok=False,say='Leave Edit Mode in Blender first (press Tab), then ask me again.')
            return
        if name in ('exec_steps','check','finish','clear','undo','export','render') and not (self.scene().get('jarvis_title') and True):
            self.answer = dict(ok=False,say='The scene that is open in Blender is not one of mine. Choose my scene at the top right of Blender, or let me build something first.')
            return
        try:
            yield from getattr(self,'do_'+name)(ask)
        except Exception as exc:
            self.answer = dict(ok=False,error=mistake(exc))
        finally:
            if name in ('exec_steps','check','finish','render','export'):
                self.tell(None)

    def do_ping(self,ask):
        scene = self.scene()
        self.answer = dict(ok=True,assets=True,blender='.'.join(map(str,self.bpy.app.version)),title=str(scene.get('jarvis_title') or '') if scene else '')
        yield 0

    def do_stage(self,ask):
        """A scene of its own, with light and camera, and the viewport in Material Preview."""
        bpy = self.bpy
        title = str(ask.get('title') or 'Model')[:48]
        scene = bpy.data.scenes.new('Jarvis '+title)
        scene['jarvis_title'] = title
        units = scene.unit_settings
        # A downloaded model is LARGE units large. What Jarvis builds himself is in millimeters
        ready = ask.get('kind')=='asset'
        units.system,units.scale_length,units.length_unit = ('METRIC',1.,'METERS') if ready else ('METRIC',.001,'MILLIMETERS')
        if ready:
            scene['jarvis_asset'] = 1
        world = bpy.data.worlds.new('Jarvis studio')
        world.use_nodes = True
        n = shader(world.node_tree,'BACKGROUND','ShaderNodeBackground','OUTPUT_WORLD','ShaderNodeOutputWorld')
        n.inputs['Color'].default_value,n.inputs['Strength'].default_value = (.045,.05,.06,1),1
        scene.world = world
        self.place()[0].scene = scene
        yield .1
        with self.inside():
            self.space = workspace(bpy,self.assets)
            self.studio()
        self.shading('MATERIAL')
        self.view,self.framed = None,False
        self.tell('Jarvis: '+title)
        self.answer = dict(ok=True)
        yield .05

    def do_exec_steps(self,ask):
        """Runs the steps one after the other. A statement that fails is taken back and reported, and the rest goes on."""
        bpy = self.bpy
        pause = min(2.,max(.02,float(ask.get('pause',.15))))
        failed,done,made = [],0,0
        if self.space is None:
            with self.inside():
                self.space = workspace(bpy,self.assets)
        for step in list(ask.get('steps') or [])[:60]:
            name = STAGE.search(str(step))
            if name and name[1].strip():
                self.tell('Jarvis: '+name[1].strip()[:60])
            for code in pieces(str(step)):
                before = {o.name for o in bpy.data.objects}
                try:
                    with self.inside():
                        execute(bpy,code,self.space)
                    done += 1
                except BaseException as exc:             # also SystemExit: Blender stays open
                    failed.append(dict(code=code[:3000],error=mistake(exc)))
                    for o in [o for o in bpy.data.objects if o.name not in before]:
                        bpy.data.objects.remove(o,do_unlink=True)
                    continue
                new = [o for o in bpy.data.objects if o.name not in before]
                for o in new:
                    o['jarvis'] = 1
                shapes = [o for o in new if o.type in SHAPES]
                made += len(shapes)
                # Parts that were made at once, such as a whole car, are shown one after the other
                with self.inside():
                    bpy.context.view_layer.update()
                    self.look()
                    for o in shapes if len(shapes)>1 else ():
                        o.hide_set(True)
                if len(shapes)>1:
                    many = max(1,len(shapes)//70)
                    for i in range(0,len(shapes),many):
                        with self.inside():
                            for o in shapes[i:i+many]:
                                o.hide_set(False)
                        yield min(pause,.06)
                if shapes:
                    self.tell_again()
                    yield pause
        self.answer = dict(ok=not failed,done=done,made=made,failed=failed[:8])

    def picture(self):
        """A quick OpenGL picture of the viewport, without the grid. Returns (its place, whether the model is in it)."""
        import numpy as np
        bpy,scene,space = self.bpy,self.scene(),self.place()[1].spaces.active
        r = scene.render
        was = r.filepath,r.resolution_x,r.resolution_y,r.resolution_percentage,r.image_settings.file_format,space.overlay.show_overlays
        path = os.path.join(tempfile.gettempdir(),'jarvis_blender_check.png')
        if os.path.isfile(path):
            os.remove(path)
        try:
            r.filepath,r.resolution_x,r.resolution_y,r.resolution_percentage,r.image_settings.file_format,space.overlay.show_overlays = path,960,640,100,'PNG',False
            bpy.ops.render.opengl(write_still=True)
        finally:
            r.filepath,r.resolution_x,r.resolution_y,r.resolution_percentage,r.image_settings.file_format,space.overlay.show_overlays = was
        if not os.path.isfile(path):
            return '',False
        image = bpy.data.images.load(path)
        try:
            pixels = np.empty(len(image.pixels),np.float32)
            image.pixels.foreach_get(pixels)
            pixels = pixels.reshape(image.size[1],image.size[0],-1)[:,:,:3]
        finally:
            bpy.data.images.remove(image)
        h,w = pixels.shape[:2]
        return path,bool(np.abs(pixels[h//4:3*h//4,w//4:3*w//4]-pixels[h//2,2]).max()>.04)

    def do_check(self,ask):
        """Looks at what was built: hard edges, a model on its head, loose parts, and a picture."""
        self.tell('Jarvis: checking')
        yield .02
        report = {}
        with self.inside():
            if ask.get('turn'):
                # Its back was in front. All of it turns around the middle of the scene
                import mathutils
                for o in [o for o in self.mine() if o.parent is None]:
                    o.matrix_world = mathutils.Matrix.Rotation(math.radians(float(ask['turn'])),4,'Z')@o.matrix_world
                self.bpy.context.view_layer.update()
            elif not self.scene().get('jarvis_asset'):
                report = mend(self.bpy,self.space,self.mine,ask.get('plan'))
            self.framed = False
            self.look()
        path,seen = '',False
        for _ in range(2):
            yield .15
            with self.inside():
                try:
                    path,seen = self.picture()
                except RuntimeError as exc:             # no graphics for it: the model itself is fine
                    report['no_picture'] = str(exc)[:200]
                if not seen:
                    self.framed = False
                    self.look()
            if seen:
                break
        self.answer = dict(ok=True,picture=path,seen=seen,**report)

    def do_finish(self,ask):
        """On the floor, lights and camera around it, and one step for Ctrl+Z."""
        self.tell('Jarvis: light and camera')
        with self.inside():
            size = self.settle()
            if not size:
                self.answer = dict(ok=False,error='There is nothing to see')
                return
            if ask.get('new'):
                self.studio()
        yield .1
        with self.inside():
            self.look()
            self.bpy.ops.ed.undo_push(message='Jarvis')
        self.answer = dict(ok=True,size=size,colored=self.scene().get('jarvis_colored'),objects=len([o for o in self.mine() if o.type in SHAPES]))

    def do_describe(self,ask):
        """What is in the scene, for a model that writes a change."""
        scene,seen = self.scene(),{}
        for o in scene.objects:
            if not o.get('jarvis') and not o.get('jarvis_stage') or o.get('jarvis_root'):
                continue
            name = re.sub(r'\.\d+$','',o.name)[:40]
            e = seen.setdefault((name,o.parent.name if o.parent and not o.parent.get('jarvis_root') else ''),dict(name=name,count=0,type=o.type,size=[round(q,1) for q in o.dimensions],at=[round(q,1) for q in o.matrix_world.translation],
                materials=[t.material.name[:40] for t in o.material_slots if t.material] if hasattr(o,'material_slots') else [],inside=o.parent.name[:40] if o.parent and not o.parent.get('jarvis_root') else ''))
            e['count'] += 1
        self.answer = dict(ok=True,title=scene.get('jarvis_title',''),main=scene.get('jarvis_main',''),asset=bool(scene.get('jarvis_asset')),parts=list(seen.values())[:90])
        yield 0

    def do_view(self,ask):
        self.shading('RENDERED' if ask.get('kind')=='rendered' else 'MATERIAL')
        self.answer = dict(ok=True)
        yield 0

    def do_clear(self,ask):
        """Only what Jarvis built, and only in his own scene."""
        with self.inside():
            for o in self.mine():
                self.bpy.data.objects.remove(o,do_unlink=True)
            self.bpy.ops.ed.undo_push(message='Jarvis cleared')
        self.space = None
        self.answer = dict(ok=True)
        yield 0

    def do_undo(self,ask):
        with self.inside():
            self.bpy.ops.ed.undo()
        self.space = None                            # what it points at is gone
        self.answer = dict(ok=True)
        yield 0

    def file(self,ask,end):
        name = str(ask.get('name',''))
        if not re.fullmatch(r'[a-z0-9_]{1,60}',name):
            raise ValueError('That is not a file name')
        os.makedirs(self.exports,exist_ok=True)
        return os.path.join(self.exports,name+end)

    def do_export(self,ask):
        """The .glb, .stl and .blend. Always in Exports_3D: the other side gives a name, never a place."""
        bpy = self.bpy
        self.tell('Jarvis: saving')
        yield .05
        with self.inside():
            size = self.settle()
            if not size:
                raise ValueError('There is nothing to export')
            shapes = [o for o in self.mine() if o.type in SHAPES and o.visible_get()]
            tris = triangles(bpy,shapes)
            k = PRINT if self.scene().get('jarvis_asset') else 1
            stl(self.file(ask,'.stl'),enlarged(tris,k))
            root = next(o for o in self.scene().objects if o.get('jarvis_root'))
            was = tuple(root.location),tuple(root.scale)
            try:
                # Meters for the .glb
                root.scale,root.location = tuple(q*.001*k for q in was[1]),tuple(q*.001*k for q in was[0])
                bpy.context.view_layer.update()
                exporter(bpy.ops.export_scene.gltf,filepath=self.file(ask,'.glb'),export_format='GLB',export_apply=True,export_yup=True,use_visible=True,use_active_scene=True,export_cameras=False,export_lights=False,export_animations=False,check_existing=False)
            finally:
                root.location,root.scale = was
                bpy.context.view_layer.update()
            bpy.ops.wm.save_as_mainfile(filepath=self.file(ask,'.blend'),copy=True,check_existing=False)
        if not os.path.isfile(self.file(ask,'.glb')):
            raise ValueError('Blender did not write the .glb file')
        self.answer = dict(ok=True,size=[round(q*k,1) for q in size],triangles=len(tris))

    def graphics_card(self):
        """Switches Cycles to the graphics card. Returns its name, or '' when Blender sees none."""
        addon = self.bpy.context.preferences.addons.get('cycles')
        if not addon:
            return ''
        prefs = addon.preferences
        for kind in ('OPTIX','CUDA','HIP','ONEAPI','METAL'):
            try:
                prefs.compute_device_type = kind
            except TypeError:                        # not in this Blender
                continue
            getattr(prefs,'refresh_devices',prefs.get_devices)()
            cards = [d for d in prefs.devices if d.type==kind]
            if cards:
                for d in prefs.devices:
                    d.use = d.type==kind
                return cards[0].name
        prefs.compute_device_type = 'NONE'
        return ''

    def do_render(self,ask):
        """A picture with Cycles, in the usual render window, so he sees it grow."""
        bpy,scene = self.bpy,self.scene()
        with self.inside():
            self.studio()
        card = self.graphics_card()
        r = scene.render
        r.engine = 'CYCLES'
        scene.cycles.device = 'GPU' if card else 'CPU'
        scene.cycles.samples,scene.cycles.use_denoising = 160,True
        r.resolution_x,r.resolution_y,r.resolution_percentage = 1920,1080,100
        r.image_settings.file_format = 'PNG'
        r.filepath = self.file(ask,'.png')
        state = dict(end='')
        ready,gone = lambda *a:state.update(end='ready'),lambda *a:state.update(end='stopped')
        bpy.app.handlers.render_complete.append(ready)
        bpy.app.handlers.render_cancel.append(gone)
        begun = time.monotonic()
        try:
            with self.inside():
                bpy.ops.render.render('INVOKE_DEFAULT',write_still=True)
            while not state['end'] and time.monotonic()-begun<1700:
                yield .3
        finally:
            for l,f in ((bpy.app.handlers.render_complete,ready),(bpy.app.handlers.render_cancel,gone)):
                if f in l:
                    l.remove(f)
        self.answer = dict(ok=True,card=card,seconds=round(time.monotonic()-begun)) if state['end']=='ready' else dict(ok=False,say='The render was stopped.')

if __name__=='__main__' and '--' in sys.argv:
    where = sys.argv[sys.argv.index('--')+1]
    with open(where,encoding='utf-8') as f:
        job = json.load(f)
    try:
        result = headless(job)
    except BaseException as exc:
        result = dict(ok=False,error='',inside=mistake(exc)+' / '+traceback.format_exc()[-1500:])
    with open(job['result'],'w',encoding='utf-8') as f:
        json.dump(result,f)
