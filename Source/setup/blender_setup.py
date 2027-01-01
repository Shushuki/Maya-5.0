"""Blender-Setup.cmd: finds Blender, tests it with a small model, and installs the optional add-on for the open window.

    blender_setup.py find       prints the place of blender.exe, code 1 when there is none
    blender_setup.py test       builds a small model in Blender
    blender_setup.py addon      makes the key and installs the add-on
The part under "in Blender" runs inside Blender itself.
"""
import sys

if 'bpy' in sys.modules or '--' in sys.argv:
    # ---- in Blender ----
    import bpy
    source,folder = sys.argv[sys.argv.index('--')+1:][:2]
    if 'blender_addon' in bpy.context.preferences.addons:      # the one of Jarvis 12.0
        bpy.ops.preferences.addon_disable(module='blender_addon')
    bpy.ops.preferences.addon_install(filepath=source,overwrite=True)
    bpy.ops.preferences.addon_enable(module='jarvis_live_bridge')
    bpy.context.preferences.addons['jarvis_live_bridge'].preferences.folder = folder
    bpy.ops.wm.save_userpref()
    print('Maya ADDON READY')
else:
    import asyncio
    import subprocess
    from pathlib import Path
    BASE = Path(__file__).resolve().parent.parent
    sys.path.insert(0,str(BASE/'python'))
    import registry
    registry.discover()
    B = sys.modules['jarvis_plugin_blender_studio']
    what = sys.argv[1] if len(sys.argv)>1 else 'find'
    program = B.find()
    if not program:
        print(B.MISSING)
        sys.exit(1)
    if what=='find':
        print('Found:',program)
    elif what=='test':
        print('Blender builds a small car. This can take a minute.')
        r = asyncio.run(B.run("jk.car(style='sports',color='#d7261e',wing='high')\njk.blob([[60,0,12,10,10,12],[60,0,26,7,7,8]],jk.skin('#2fb89a'))\njk.curve([(-60,0,0),(-60,10,20),(-50,0,40)],3,jk.metal('#d2a24c'))",'test_car','Test car'))
        if not r.get('ok'):
            print('It did not work:',r.get('say') or r.get('error') or '',r.get('inside',''))
            sys.exit(1)
        print(f'It works. Blender {r["blender"]}, {r["triangles"]} triangles. The files test_car.glb, .stl and .blend are in',B.OUT)
    elif what=='addon':
        B.new_key()
        done = subprocess.run([str(program),'--background','--python-exit-code','7','--python',str(Path(__file__).resolve()),'--',str(BASE/'setup'/'jarvis_live_bridge.py'),str(BASE)],capture_output=True,text=True,encoding='utf-8',errors='replace',env=B.clean_env())
        if 'Maya ADDON READY' not in done.stdout:
            print('The add-on could not be installed:',(done.stdout+done.stderr)[-700:])
            sys.exit(1)
        print('The add-on is installed. In Blender: press N, open the Jarvis tab, press Start Jarvis Live Bridge.')
