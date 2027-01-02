# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# exact_recipes.py - proven designs, each one measured by fit.py (see fit_test / recipes_test). The chat model gets the ones that match the request and adapts them.
# kind -> [(title, program)]. Drawn together; "FIT" lines are what is measured.
import json, math, re

RECIPES = {
"locked": [("two boards that slide together with a dovetail and lock", """# FIT: {"move": "tail_board", "into": "socket_board", "enters": [0, 1, 0], "travel": 62, "held": [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0]]}
# LAY: {"tail_board": [180, 0, 0]}
# Cross-section seen along Y. Socket board Z 0..18, the socket is cut from its top: narrow above, wide below, open at the front (-Y), closed at the back: there the tail stops, level with the board.
# Tail board sits on top (Z 18.25..32); its tail hangs down into the socket. It slides in along Y and can't be lifted out.
import sand3d as s3d

def dovetail(w=60, l=60, neck=18, foot=26, depth=10, c=0.25, stop=5):
    top = 18.0; foot = min(foot, w - 8); neck = min(neck, foot - 8)
    socket = s3d.extrude('socket_board', s3d.rect(w, l, r=3), h=top)
    s3d.chamfer(socket, 1, ['top', 'bottom'])
    # slot = tail grown by the clearance on every side, and past the top face
    slot = [(-foot/2 - c, top - depth - c), (foot/2 + c, top - depth - c), (neck/2 + c, top), (neck/2 + c, top + 1), (-neck/2 - c, top + 1), (-neck/2 - c, top)]
    socket = s3d.cut(socket, s3d.at(s3d.extrude('slot', s3d.poly(slot), h=l + 1 - stop), rx=90, y=l/2 - stop))
    tail = [(-foot/2, top - depth), (foot/2, top - depth), (neck/2, top), (neck/2, top + 2), (-neck/2, top + 2), (-neck/2, top)]
    board = s3d.extrude('tail_board', s3d.rect(w, l, r=3), h=14)
    s3d.chamfer(board, 1, ['top', 'bottom'])
    board = s3d.at(board, z=top + c)
    board = s3d.join(board, s3d.at(s3d.extrude('tail', s3d.poly(tail), h=l - stop - c), rx=90, y=l/2 - stop - c))
    s3d.material(socket, 'walnut')
    s3d.material(board, 'oak')
    return s3d.assembly('dovetail', socket, board)
"""), ("a runner that slides in a T-shaped rail", """# FIT: {"move": "runner", "into": "rail", "enters": [0, 1, 0], "travel": 82, "held": [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0]]}
# LAY: {"runner": [180, 0, 0]}
# Rail Z 0..16 with a slot that is narrow above and wide below, open at the front (-Y), closed at the back: the end stop. Runner plate Z 16.25..22 with a T-shaped key hanging into the slot.
import sand3d as s3d

def t_rail(w=40, l=80, neck=10, foot=20, c=0.25, stop=4):
    rail = s3d.extrude('rail', s3d.rect(w, l, r=3), h=16)
    s3d.chamfer(rail, 1, ['top', 'bottom'])
    slot = [(-foot/2 - c, 4), (foot/2 + c, 4), (foot/2 + c, 7.2), (neck/2 + c, 12.2), (neck/2 + c, 17), (-neck/2 - c, 17), (-neck/2 - c, 12.2), (-foot/2 - c, 7.2)]          # shoulders at 45 degrees: they print without supports
    rail = s3d.cut(rail, s3d.at(s3d.extrude('slot', s3d.poly(slot), h=l + 1 - stop), rx=90, y=l/2 - stop))
    key = [(-foot/2, 4.25), (foot/2, 4.25), (foot/2, 7), (neck/2, 12), (neck/2, 18), (-neck/2, 18), (-neck/2, 12), (-foot/2, 7)]
    plate = s3d.extrude('runner', s3d.rect(w, l, r=3), h=5.75)
    s3d.chamfer(plate, 1, ['top', 'bottom'])
    plate = s3d.at(plate, z=16.25)
    runner = s3d.join(plate, s3d.at(s3d.extrude('key', s3d.poly(key), h=l - stop - c), rx=90, y=l/2 - stop - c))
    s3d.material(rail, 'plastic', color='#4477aa')
    s3d.material(runner, 'plastic', color='#dd8833')
    return s3d.assembly('t_rail', rail, runner)
""")],
"drawer": [("a hollow drawer in a case that is open at the front", """# FIT: {"move": "drawer", "into": "case", "enters": [0, 1, 0], "travel": 95, "held": [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0]]}
# LAY: {"case": [-90, 0, 0]}
# NOTE: The drawer stops shortly before it is all the way out. To take it out, lift its front a little and pull; to put it back, just push it in.
# Case: a hollow box, closed at the back (+Y), open at the front (-Y). Drawer: an open tray, 60 wide, with a grip. The case walls hold it on all four sides.
# Stop: two small bumps on the case floor, just behind the front, run in two grooves under the drawer that end 8 mm before its back.
import sand3d as s3d

def drawer_in_case(w=60, l=90, h=30, wall=2.4, c=0.4):
    ow, oh, ol = w + 2*c + 2*wall, h + 2*c + 2*wall, l + wall + c
    case = s3d.extrude('case', s3d.rect(ow, oh, r=wall), h=ol)
    s3d.chamfer(case, min(0.8, wall/3), ['top', 'bottom'])
    case = s3d.at(case, rx=90, y=ol/2, z=oh/2)
    room = s3d.at(s3d.box('room', w + 2*c, l + c + 1, h + 2*c), y=-(wall + 1)/2, z=wall)      # open at -Y, sticks out 1 mm there
    case = s3d.cut(case, room)
    y0 = -wall/2 - c/2                                     # drawer front is level with the case front
    front = -ol/2; floor = wall + 1
    tray = s3d.extrude('drawer', s3d.rect(w, l, r=1.5), h=h)
    s3d.chamfer(tray, 0.6, ['top', 'bottom'])
    tray = s3d.at(tray, y=y0, z=wall + c)
    tray = s3d.cut(tray, s3d.at(s3d.extrude('hollow', s3d.rect(w - 2*wall, l - 2*wall, r=2), h=h), y=y0, z=wall + c + floor))       # open at the top
    bumps, tracks = [], []
    for i, x in enumerate((-w*0.3, w*0.3)):
        side = [(front + 4, wall - 0.5), (front + 5.6, wall + c + 0.35), (front + 5.8, wall + c + 0.35), (front + 5.8, wall - 0.5)]      # a slope in front, steep behind
        bumps.append(s3d.at(s3d.extrude('bump%d' % i, s3d.poly(side), h=3), rx=90, rz=90, x=x - 1.5))
        tracks.append(s3d.at(s3d.box('track%d' % i, 4.3, l - 11, 1.8), x=x, y=front + 3 + (l - 11)/2, z=wall + c - 1))
    case = s3d.join(case, *bumps)
    tray = s3d.cut(tray, *tracks)
    g = min(50, max(14, w*0.45))
    grip = s3d.extrude('grip', s3d.poly([(-g/2 + 3, 0), (-g/2, -10.5), (g/2, -10.5), (g/2 - 3, 0)], fillet=[0, 3, 3, 0]), h=max(8, h*0.6))      # it stands on the bed when it prints, wider in front for the fingers
    s3d.chamfer(grip, 1, ['top', 'bottom'])
    tray = s3d.join(tray, s3d.at(grip, y=y0 - l/2 + 1, z=wall + c))
    s3d.material(case, 'walnut')
    s3d.material(tray, 'oak')
    return s3d.assembly('drawer_in_case', case, tray)
""")],
"slidelid": [("a hollow box with a lid that slides in from one short end, along the longest side", """# FIT: {"move": "lid", "into": "box", "enters": [0, 1, 0], "travel": 125, "held": [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0]]}
# NOTE: The lid slides in from one short end and clicks over a small bump when it is shut.
# Box: hollow, inside 40 x 120 x 25. Above the room the two long walls have a groove with sloping sides, narrow above and wide below, open at the front end (-Y), closed at the back: the end stop.
# Lid: a plate with the same sloping sides, 0.3 mm smaller, with a dish and a low bar for the thumb. It travels along the longest side. Two tiny bumps on the front wall click into a groove under it.
import sand3d as s3d

def slide_box(iw=40, il=120, ih=25, wall=4, t=4, c=0.3):
    ow, ol, floor = iw + 2*wall, il + 2*wall, 2.4
    z0 = floor + ih                                        # the lid lies here
    box = s3d.extrude('box', s3d.rect(ow, ol, r=4), h=z0 + t)
    s3d.chamfer(box, 1, ['top', 'bottom'])
    box = s3d.cut(box, s3d.at(s3d.extrude('room', s3d.rect(iw, il, r=1.5), h=ih + 1), z=floor))
    lo, up = iw/2 + 1.6, iw/2 - 0.6                        # half width of the opening below and above
    L = ol - wall + 1                                      # from 1 mm in front of the box to the back wall
    slot = [(-lo, z0), (lo, z0), (up, z0 + t), (up, z0 + t + 1), (-up, z0 + t + 1), (-up, z0 + t)]
    box = s3d.cut(box, s3d.at(s3d.extrude('slot', s3d.poly(slot), h=L), rx=90, y=ol/2 - wall))
    lid_l = ol - wall - c
    plate = [(-lo + c, z0 + 0.1), (lo - c, z0 + 0.1), (up - c, z0 + t), (-up + c, z0 + t)]
    lid = s3d.at(s3d.extrude('lid', s3d.poly(plate), h=lid_l), rx=90, y=ol/2 - wall - c)
    yb = -ol/2 + wall/2                                    # middle of the front wall
    ridge = [(yb - 0.95, z0 - 0.5), (yb + 0.95, z0 - 0.5), (yb, z0 + 0.45)]
    box = s3d.join(box, *[s3d.at(s3d.extrude('bump%d' % i, s3d.poly(ridge), h=6), rx=90, rz=90, x=x - 3) for i, x in enumerate((-iw/4, iw/4))])
    vee = [(yb - 1.3, z0 - 0.5), (yb + 1.3, z0 - 0.5), (yb + 1.3, z0 + 0.1), (yb, z0 + 1.0), (yb - 1.3, z0 + 0.1)]
    lid = s3d.cut(lid, s3d.at(s3d.extrude('click', s3d.poly(vee), h=iw/2 + 8), rx=90, rz=90, x=-iw/4 - 4))
    n = min(36, iw*0.6); f = -ol/2                          # thumb: a dish, and in front of it a low round bar to push against when it is opened
    dish = s3d.extrude('thumb', s3d.poly([(f + 10, z0 + t - 1.4), (f + 14, z0 + t - 1.4), (f + 26, z0 + t + 0.01), (f + 26, z0 + t + 3), (f + 10, z0 + t + 3)]), h=n - 5)
    dish = s3d.at(dish, rx=90, rz=90, x=-n/2 + 2.5)
    bar = s3d.extrude('bar', s3d.rect(n, 5, r=2.4), h=3)
    s3d.chamfer(bar, 0.8, ['top'])
    lid = s3d.join(lid, s3d.at(bar, y=f + 7.6, z=z0 + t - 1))
    lid = s3d.cut(lid, dish, s3d.at(s3d.box('edge', iw + 9, 2, 2), y=-ol/2, z=z0 + t - 0.7, rx=45))
    s3d.material(box, 'plastic', color='#4477aa')
    s3d.material(lid, 'plastic', color='#dd8833')
    return s3d.assembly('slide_box', box, lid)
""")],
"cylinder": [("an upright stand for a round tool or bottle", """# FIT: {"move": {"cylinder": [50, 200], "at": [0, 0, 6.2]}, "into": "stand", "enters": [0, 0, -1], "travel": 100, "held": [[0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]}
# One piece: a wide round foot, so it can't tip, and a cup that the 50 mm tool drops into from above. Floor of the cup at Z 6.
# Three windows save plastic and let you see and air the tool; a gap at the back is for a cord.
import sand3d as s3d

def stand(d=50, cup=85, wall=4, c=0.8, foot=130, floor=6):
    outer = d + 2*c + 2*wall; top = floor + cup; f = foot/2; o = outer/2; k = min(1.2, wall/4)
    skirt = max(o + 0.5, min(o + 12, f - 3))
    side = [(0, 0), (f - 1, 0), (f, 1), (f, floor - 2), (f - 2, floor), (skirt, floor), (o, floor + min(14, cup*0.9)), (o, top - k), (o - k, top), (0, top)]       # half of it, turned round its axis: every outer edge is broken
    all_ = s3d.revolve('stand', s3d.poly(side))
    cord = s3d.at(s3d.rect(outer, min(12, outer*0.25, d*0.6)), x=-outer/2)          # the gap for the cord, open to the back
    all_ = s3d.cut(all_, s3d.at(s3d.extrude('bore', s3d.circle(d + 2*c) + cord, h=cup + 20), z=floor))
    for i, a in enumerate((90, 210, 330)):
        win = s3d.extrude('window%d' % i, s3d.slot(min(40, cup*0.47), min(22, outer*0.34, d*0.6, cup*0.4)), h=outer)          # lies flat, the long side along X
        win = s3d.at(win, z=floor + cup*0.55, ry=90, rz=a)                     # stands up, looks outward
        all_ = s3d.cut(all_, win)
    s3d.material(all_, 'plastic', color='#30343a')
    return s3d.assembly('tool_stand', all_)
""")],
"box": [("a leaning stand for a phone or tablet with room for the cable", """# FIT: {"move": {"box": [78, 9, 160], "at": [0, -6.7, 10.2, -15, 0, 0]}, "into": "stand", "enters": [0, -0.2588, -0.9659], "travel": 120, "held": [[0, 0, -1], [0, 1, 0], [0, -1, 0]]}
# One piece, drawn as a side view (Y, Z) and run along X: foot, a back that leans 15 degrees, a tray and a front lip. The phone (78 x 9 x 160) leans on the back; its lower edge rests on the tray.
# A 16 mm gap with a round top in the middle of tray, lip and back lets the cable come up from below. All outer corners are rounded.
import math
import sand3d as s3d

def phone_stand(w=78, t=9, lean=15, foot=95, back=95):
    a = math.radians(lean); s, k = math.sin(a), math.cos(a)
    c = 0.8; W = max(w - 8, min(w, 32))
    y0 = max(-6.7, (t/2 + c + 5)*k - 21.8); z0 = max(10.2, 6.5 + (t/2 + c + 6)*s)       # thick or leaning far: a little further back and higher, so nothing gets thin
    p = lambda along, up: (y0 + along*k + up*s, z0 - along*s + up*k)       # a point in the phone's own directions: along = thickness, up = height
    side = [(-22, 0), (foot - 22, 0), (foot - 22, 6), p(t/2 + c + 6, 0.0), p(t/2 + c + 6, back), p(t/2 + c, back), p(t/2 + c, -0.4), p(-t/2 - c, -0.4), p(-t/2 - c, 12), p(-t/2 - c - 5, 12), p(-t/2 - c - 5, -0.4), (-22, 6)]
    st = s3d.extrude('stand', s3d.poly(side, fillet=[1, 1, 2.5, 6, 2, 2, 0, 0, 2, 2, 3, 2]), h=W)
    s3d.chamfer(st, 0.8, ['top', 'bottom'])
    st = s3d.at(st, rx=90, rz=90, x=-W/2)
    tall = p(0, back)[1] + 10; r = min(12, W/4)
    ends = s3d.at(s3d.extrude('outline', s3d.rect(W, tall + 40, r=r), h=foot + 200), rx=90, y=foot/2 + 100, z=p(t/2 + c + 6, back)[1] - tall/2 - 20)      # the upper corners of the back become round
    st = s3d.intersect(st, ends)
    gap = min(16, W*0.4); high = max(32, z0 + (t/2 + c + 5)*s + 12*k)
    cable = s3d.at(s3d.extrude('cable', s3d.slot(high + gap, gap), h=foot + 20), ry=90, rx=0, rz=90, x=0, y=-32, z=3 + (high + gap)/2)
    st = s3d.cut(st, s3d.at(s3d.extrude('cable', s3d.poly([(-gap/2, 3), (gap/2, 3), (gap/2, 3 + high - gap/2), s3d.arc((0, 3 + high - gap/2), gap/2, 0, 180), (-gap/2, 3 + high - gap/2)]), h=foot + 20), rx=90, y=foot - 12))          # from the front right through to the back edge
    s3d.material(st, 'plastic', color='#30343a')
    return s3d.assembly('phone_stand', st)
"""), ("a hook that hangs over a door", """# FIT: {"move": {"box": [200, 20, 300], "at": [0, 0, 0]}, "into": "hook", "enters": [0, 0, 1], "travel": 60, "held": [[0, 0, 1], [0, 1, 0], [0, -1, 0]]}
# LAY: {"hook": [0, 90, 0]}
# One piece, drawn as a side view (Y, Z) and run along X. The door (20 thick, its top at Z 300) goes up into the clip from below. Clip: back leg, a thin strap over the door, front leg.
# The front leg runs on into a round upward hook, one even curve without a corner, so nothing can crack there; a round bead at its tip keeps the coat on. It prints lying on its side: the layers run along the hook.
import sand3d as s3d

def door_hook(door=20, w=30, reach=27, t=6, c=0.5, thin=2.4):       # thin: over the door and behind it, or the door would not close any more
    i = door/2 + c; top = 300.3
    leg = 45
    side = [(i, top - leg), (i, top), (-i, top), (-i, top - 40), (-i - t, top - 40), (-i - t, top + thin), (i + thin, top + thin), (i + thin, top - leg)]
    clip = s3d.poly(side, fillet=[1.1, 0, 0, 0, 0, 4, 2.2, 1.1])
    r = (reach + t)/2; y1 = -i - t/2; zc = top - 58 - r/2          # the bend: a half circle with room for the coat in it
    bend = s3d.stroke([(y1, top - 30), (y1, zc), s3d.arc((y1 - r, zc), r, 0, -180), (y1 - 2*r - 2.5, zc + 12)], t)
    bead = s3d.at(s3d.circle(t + 2.5), x=y1 - 2*r - 2.5, y=zc + 12)
    h = s3d.extrude('hook', clip + bend + bead, h=w)
    s3d.chamfer(h, 0.7, ['top', 'bottom'])
    h = s3d.at(h, rx=90, rz=90, x=-w/2)
    s3d.material(h, 'plastic', color='#4477aa')
    return s3d.assembly('door_hook', h)
""")],
"lid": [("a box with a lid that fits over an inner rim", """# FIT: {"move": "lid", "into": "box", "enters": [0, 0, -1], "travel": 12, "held": [[0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]}
# LAY: {"lid": [180, 0, 0]}
# Box with walls 2.4 thick, inside 60 x 60 x 52. The lid is a plate that rests on the walls; a rim under it reaches 5 mm down into the box and keeps it from sliding off. A small tab in front is there to lift it.
import sand3d as s3d

def box_with_lid(iw=60, id_=60, ih=52, wall=2.4, c=0.3, rim=5):
    ow, od, oh = iw + 2*wall, id_ + 2*wall, ih + wall
    box = s3d.extrude('box', s3d.rect(ow, od, r=4), h=oh)
    s3d.chamfer(box, 0.8, ['bottom'])
    box = s3d.cut(box, s3d.at(s3d.extrude('room', s3d.rect(iw, id_, r=2), h=ih + 5), z=wall))
    tab = min(24, ow*0.4)
    lid = s3d.extrude('lid', s3d.rect(ow, od, r=4) + s3d.at(s3d.rect(tab, 12, r=4), y=-od/2 + 1.5), h=2.8)
    s3d.chamfer(lid, 0.8, ['top'])
    lid = s3d.at(lid, z=oh + 0.05)
    ring = s3d.at(s3d.extrude('ring', s3d.rect(iw - 2*c, id_ - 2*c, r=2), h=rim + 0.5), z=oh - rim)
    ring = s3d.cut(ring, s3d.at(s3d.extrude('ring_room', s3d.rect(iw - 2*c - 4.8, id_ - 2*c - 4.8, r=1), h=rim + 0.0), z=oh - rim - 0.5))
    lid = s3d.join(lid, ring)
    s3d.material(box, 'plastic', color='#4477aa')
    s3d.material(lid, 'plastic', color='#dd8833')
    return s3d.assembly('box_with_lid', box, lid)
""")],
"lying": [("a wall clip that snaps onto a pipe or rod", """# FIT: {"move": {"cylinder": [25, 200], "at": [-100, 17.8, 30, 0, 90, 0]}, "into": "clip", "enters": [0, -1, 0], "snap": true, "travel": 40, "held": [[0, 0, -1], [0, 0, 1], [0, 1, 0], [0, -1, 0]]}
# LAY: {"clip": [0, 90, 0]}
# One piece, drawn as a side view (Y, Z) and run along X. A flat back against the wall (Y 0..5) with a countersunk screw hole above the ring, so the screw can be reached with the pipe in place too.
# A springy ring goes about 240 degrees round the pipe. Its mouth looks away from the wall and is a little narrower than the pipe; the lips turn outward, so the pipe is pressed in and snaps. It prints lying on its side: the layers run round the ring.
import math
import sand3d as s3d

def pipe_clip(d=25, w=24, base=5, c=0.3, screws=2, t=0):
    t = t or 2.6 + max(0, d - 30)*0.025                      # the ring: thin enough to spring, thicker for a big pipe
    R = d/2 + c; Ro = R + t; Rm = R + t/2; cy, cz = base + R, 17.5 + d/2          # middle of the pipe
    grip = max(0.2, min(0.065*d, 0.0095*(1.7*Rm)**2/t))      # so much narrower is the mouth on each side: what the ring can give without breaking
    a = math.asin(min(0.98, (d/2 - grip + t/2)/Rm)); K = 2*Ro
    mouth = s3d.poly([(cy, cz), (cy + K*math.cos(a), cz + K*math.sin(a)), (cy + 2*K, cz + K*math.sin(a)), (cy + 2*K, cz - K*math.sin(a)), (cy + K*math.cos(a), cz - K*math.sin(a))])
    ring = s3d.at(s3d.circle(2*Ro), x=cy, y=cz) - mouth
    up, down = cz + Ro + 13, (cz - Ro - 13 if screws >= 2 else cz - Ro*0.82 - 4)
    ring = ring + s3d.poly([(0, down), (base, down), (base, up), (0, up)], fillet=[0, 1.8, 1.8, 0])
    q = Ro*0.82
    ring = ring + s3d.poly([(1, cz - q - 2), (base, cz - q - 2), (cy - Ro*0.86, cz - Ro*0.5), (cy - Ro*0.86, cz + Ro*0.5), (base, cz + q + 2), (1, cz + q + 2)])
    for s in (1, -1):                                         # the lips
        y, z = cy + Rm*math.cos(a), cz + s*Rm*math.sin(a); e = 1.5*t
        ring = ring + s3d.at(s3d.circle(t), x=y, y=z) + s3d.stroke([(y, z), (y + e*0.8, z + s*e*0.6)], t) + s3d.at(s3d.circle(t), x=y + e*0.8, y=z + s*e*0.6)
    ring = ring - s3d.at(s3d.circle(2*R), x=cy, y=cz)
    clip = s3d.extrude('clip', ring, h=w)
    s3d.chamfer(clip, 0.6, ['top', 'bottom'])
    clip = s3d.at(clip, rx=90, rz=90, x=-w/2)
    for i, z in enumerate((cz + Ro + 6.5, cz - Ro - 6.5)[:int(screws)]):
        clip = s3d.cut(clip, s3d.at(s3d.revolve('screw%d' % i, s3d.poly([(0, -1), (4.7, -1), (4.7, 0.2), (2.25, 2.65), (2.25, base + 1), (0, base + 1)])), rx=90, y=base, z=z))
    s3d.material(clip, 'plastic', color='#4477aa')
    return s3d.assembly('pipe_clip', clip)
""")],
"square": [("an upright cup with a wide foot for a flat or square thing", """# FIT: {"move": {"box": [60, 30, 150], "at": [0, 0, 6.2]}, "into": "stand", "enters": [0, 0, -1], "travel": 80, "held": [[0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]}
# One piece: a wide foot and a four-walled cup that the thing drops into from above. A gap with a round end in the front lets you see and grip it. A sloping skirt where the cup stands on the foot makes it strong.
import sand3d as s3d

def square_cup(w=60, d=30, cup=60, wall=3, c=0.6, floor=6, side=20):
    ow, od = w + 2*c + 2*wall, d + 2*c + 2*wall
    st = s3d.extrude('stand', s3d.rect(ow + 2*side, od + 2*side, r=min(14, side*0.7)), h=floor)
    s3d.chamfer(st, 1.5, ['top'])
    s3d.chamfer(st, 0.6, ['bottom'])
    k = min(5, side - 3, cup*0.4)
    skirt = s3d.extrude('skirt', s3d.rect(ow + 2*k, od + 2*k, r=min(3, wall) + k), h=k + 0.5)
    s3d.chamfer(skirt, k - 0.05, ['top'])
    walls = s3d.extrude('cup', s3d.rect(ow, od, r=min(3, wall)), h=cup + 0.5)
    s3d.chamfer(walls, min(0.8, wall/4), ['top'])
    st = s3d.join(st, s3d.at(skirt, z=floor - 0.5), s3d.at(walls, z=floor - 0.5))
    st = s3d.cut(st, s3d.at(s3d.box('room', w + 2*c, d + 2*c, cup + 5), z=floor))
    g = min(w*0.4, 60); low = floor + max(cup*0.35, k + 1); r = min(g/2, (floor + cup - low)*0.8)
    st = s3d.cut(st, s3d.at(s3d.extrude('gap', s3d.poly([(-g/2, low), (g/2, low), (g/2, floor + cup + 2), (-g/2, floor + cup + 2)], fillet=[r*0.98, r*0.98, 0, 0]), h=wall + 4), rx=90, y=-od/2 + wall/2 + (wall + 4)/2))
    s3d.material(st, 'plastic', color='#30343a')
    return s3d.assembly('square_cup', st)
""")],
"desk": [("a cup holder that is pushed onto the edge of a desk", """# FIT: {"move": {"cylinder": [80, 160], "at": [0, 47.8, 4.1]}, "into": "holder", "enters": [0, 0, -1], "travel": 90, "held": [[0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]}
# FIT: {"move": {"box": [160, 160, 30], "at": [0, -80.1, 32.7]}, "into": "holder", "enters": [0, 1, 0], "travel": 80, "held": [[0, 1, 0], [0, 0, 1], [0, 0, -1]]}
# NOTE: Push it onto the edge of the desk. If you want it to sit really tight, put an M6 nut into the six-sided hole in the lower arm and screw a short M6 thumb screw in from below.
# One piece: a round cup, and behind it a clamp like a C that is open to the back: two arms, the desk top slides in between them. The wall between them carries both; two ribs brace the lower arm.
# What makes it hold: grip ridges on the lower arm, and a boss with a nut pocket for a thumb screw.
import sand3d as s3d

def desk_holder(d=80, desk=30, cup=70, arm=60, t=7, wall=3.5, floor=4, c=0.8, g=0.3, ridge=0.8):
    H = max(cup, desk + 2*g + ridge + 2*t + 5)         # height of everything; the arm above the desk ends level with the top of the cup
    z1 = H - t; z0 = z1 - desk - 2*g - ridge           # the desk top lies between z0 + ridge and z1
    R = d/2 + c + wall; cy = t + R - wall              # middle of the cup; its wall runs into the clamp
    w = min(2*R, max(40, d*0.75)); k = min(1, wall/4)
    body = s3d.revolve('holder', s3d.poly([(0, 0), (R - 1.5, 0), (R, 1.5), (R, H - k), (R - k, H), (0, H)]))
    body = s3d.at(body, y=cy)
    deep = max(t + wall, cy - (R*R - w*w/4)**0.5) + 2       # the wall behind the cup, its corners sit in the cup's own wall
    back = s3d.extrude('back', s3d.poly([(-w/2, 0), (w/2, 0), (w/2, deep), (-w/2, deep)], fillet=[2, 2, 0, 0]), h=H - 0.3)
    s3d.chamfer(back, 0.8, ['top', 'bottom'])
    parts = [back]
    for n, z in (('arm_top', z1), ('arm_low', z0 - t)):
        q = min(10, arm/4); a = s3d.extrude(n, s3d.poly([(-w/2, -(arm + t)/2), (w/2, -(arm + t)/2), (w/2, (arm + t)/2), (-w/2, (arm + t)/2)], fillet=[q, q, 1.5, 1.5]), h=t)
        s3d.chamfer(a, 1.2, ['top', 'bottom'])
        parts.append(s3d.at(a, y=-arm/2 + t/2, z=z))
    low = z0 - t; b = min(arm*0.45, low - 1)               # the ribs under the lower arm
    if b > 4:
        for i, x in enumerate((-w/2 + 5, w/2 - 5)):
            rib = s3d.extrude('rib%d' % i, s3d.poly([(2, low + 2), (-b - 2, low + 2), (0, low - b), (2, low - b)]), h=5)
            parts.append(s3d.at(rib, rx=90, rz=90, x=x - 2.5))
    ys = -arm*0.62
    parts.append(s3d.at(s3d.cone('boss', 15, 5.5, 20), y=ys, z=low - 5))
    for i in range(4):                                 # ridges across the way in, 0.8 high, sloping on the side the desk comes from
        y = -arm*0.22 - i*4 if i < 2 else -arm + 11 - (i - 2)*4
        parts.append(s3d.at(s3d.extrude('ridge%d' % i, s3d.poly([(y - 1.6, z0 - 0.5), (y + 0.9, z0 - 0.5), (y + 0.4, z0 + ridge), (y - 0.2, z0 + ridge)]), h=w - 12), rx=90, rz=90, x=-w/2 + 6))
    body = s3d.join(body, *parts)
    body = s3d.cut(body, s3d.at(s3d.cylinder('room', d + 2*c, H + 5), y=cy, z=floor), s3d.at(s3d.cylinder('bolt', 6.6, t + 20), y=ys, z=low - 10), s3d.at(s3d.extrude('nut', s3d.polygon(6, 11.9), h=8), y=ys, z=z0 - 5.4))
    gw = d*0.22; gz = floor + H*0.3                    # room for the handle of a mug
    body = s3d.cut(body, s3d.at(s3d.extrude('gap', s3d.poly([(-gw/2, gz), (gw/2, gz), (gw/2, H + 2), (-gw/2, H + 2)], fillet=[gw*0.48, gw*0.48, 0, 0]), h=R), rx=90, y=cy + R + 5))
    s3d.material(body, 'plastic', color='#30343a')
    return s3d.assembly('desk_holder', body)
""")],
"several": [("a block that holds several equal round things upright (pens, bits, brushes)", """# FIT: {"move": {"cylinder": [10, 150], "at": [-28.5, 0, 5.1]}, "into": "block", "enters": [0, 0, -1], "travel": 50, "held": [[0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]}
# One solid block with a grid of round holes, open at the top, closed at the bottom. Each pen drops into its own hole; the holes open like a funnel, the edges of the block are broken.
import sand3d as s3d

def pen_block(d=10, across=4, deep=1, hole=40, wall=8, floor=5, c=0.5, foot=36):
    step = d + 2*c + wall
    block = s3d.extrude('block', s3d.rect(max(across*step + wall, foot), max(deep*step + wall, foot), r=8), h=floor + hole)
    s3d.chamfer(block, 2.5, ['top'])
    s3d.chamfer(block, 1, ['bottom'])
    holes = []; r = d/2 + c; k = 1.4
    for i in range(int(across)):
        for j in range(int(deep)):
            x, y = (i - (across - 1)/2)*step, (j - (deep - 1)/2)*step
            holes.append(s3d.at(s3d.revolve('hole_%d_%d' % (i, j), s3d.poly([(0, 0), (r, 0), (r, hole - k), (r + k + 0.5, hole + 0.5), (r + k + 0.5, hole + 2), (0, hole + 2)])), x=x, y=y, z=floor))
    block = s3d.cut(block, *holes)                          # all in one go: one by one takes minutes
    s3d.material(block, 'walnut')
    return s3d.assembly('pen_block', block)
""")],
"bookend": [("a bookend with a thin foot under the books and its braces outside", """# FIT: none, because the books only lean against it
# One piece. The books stand at +Y: on a thin foot (2.4) that is clear from edge to edge and thins out in front, so they don't tip; their own weight holds the bookend down.
# The upright is 4 thick with round corners. What braces it is all on the outside (-Y): a short outer foot and two curved ribs. It prints as it stands, without supports.
import sand3d as s3d

def bookend(w=100, h=150, foot=90, t=4, thin=2.4, outer=0):
    o = outer or max(24, h*0.24); r = min(18, w/4)
    base = s3d.extrude('bookend', s3d.at(s3d.rect(w, foot + o + t, r=min(12, w/5)), y=(foot - o - t)/2), h=thin)
    s3d.chamfer(base, 1.2, ['top'])
    up = s3d.extrude('upright', s3d.poly([(-w/2 + 0.7, 0.7), (w/2 - 0.7, 0.7), (w/2 - 0.7, h), (-w/2 + 0.7, h)], fillet=[0, 0, r, r]), h=t)
    s3d.chamfer(up, 0.9, ['top', 'bottom'])
    parts = [s3d.at(up, rx=90)]
    a, b = o - 3, h*0.8                                     # the ribs: a curve that starts steep and runs out flat
    curve = [(-t - a*(1 - i/12)**2.2, thin + b*(i/12)**1.6) for i in range(13)]
    for i, x in enumerate((-w*0.28, w*0.28)):
        rib = s3d.extrude('rib%d' % i, s3d.poly([(-t + 1, thin - 0.6), (-t - a, thin - 0.6)] + curve + [(-t + 1, thin + b)]), h=5)
        s3d.chamfer(rib, 0.8, ['top', 'bottom'])
        parts.append(s3d.at(rib, rx=90, rz=90, x=x - 2.5))
    base = s3d.join(base, *parts)
    s3d.material(base, 'plastic', color='#4477aa')
    return s3d.assembly('bookend', base)
""")],
"soap": [("a soap dish on feet with drain slots", """# FIT: none, because the soap just lies in it
# One piece: a tray with round corners; its floor stands 6 mm above the table on rows of small feet. Between the feet run small round arches in both directions: air and water get out on all four sides, and it prints without supports.
# Slots go right through the floor into the channels; the floor slopes into them, so the soap lies on narrow ridges and dries.
import sand3d as s3d

def soap_dish(w=100, d=70, depth=13, wall=3, c=0):
    ow, od = w + 2*wall, d + 2*wall
    air, floor = 6.4, 9.6                                   # height of the channels, top of the floor
    r = min(13, d/4)
    dish = s3d.extrude('dish', s3d.rect(ow, od, r=r), h=floor + depth)
    s3d.chamfer(dish, 1, ['top', 'bottom'])
    dish = s3d.cut(dish, s3d.at(s3d.extrude('room', s3d.rect(w, d, r=r - wall), h=depth + 5), z=floor))
    rows = lambda room, step: (max(2, round(room/step)), room/max(2, round(room/step)))
    n, pitch = rows(od - 20, 14.2); m, long = rows(ow - 20, 29)
    g = 9.0; z = air - g/2                                   # a round arch, small enough to print in the air
    bow = [(1, 0), (0.966, 0.259), (0.866, 0.5), (0.707, 0.707), (0.5, 0.866), (0.259, 0.966), (0, 1)]
    tent = s3d.poly([(-g/2, -1), (g/2, -1)] + [(g/2*a, z + g/2*b) for a, b in bow] + [(-g/2*a, z + g/2*b) for a, b in bow[-2::-1]])
    tools = []
    for i in range(n):
        y = (i - (n - 1)/2)*pitch
        tools.append(s3d.at(s3d.extrude('channel%d' % i, tent, h=ow + 4), rx=90, rz=90, x=-ow/2 - 2, y=y))
        cut = s3d.poly([(-2.1, air - 3), (2.1, air - 3), (2.1, floor - 1.8), (4.4, floor + 0.5), (-4.4, floor + 0.5), (-2.1, floor - 1.8)])
        long_ = w - 14 
        tools += [s3d.at(s3d.extrude('slot%d_%d' % (i, j), cut, h=long_/2 - 4), rx=90, rz=90, x=x, y=y) for j, x in enumerate((-long_/2, 4))]
    for i in range(m):
        tools.append(s3d.at(s3d.extrude('cross%d' % i, tent, h=od + 4), rx=90, x=(i - (m - 1)/2)*long, y=od/2 + 2))
    dish = s3d.cut(dish, *tools)
    s3d.material(dish, 'plastic', color='#4477aa')
    return s3d.assembly('soap_dish', dish)
""")],
}
NEED = {"bookend": ("bookend", 0), "soap": ("soap", 0), "dovetail": ("locked", 0), "rail": ("locked", 1), "tool": ("cylinder", 0), "phone": ("box", 0), "door": ("box", 1), "lid": ("lid", 0), "drawer": ("drawer", 0), "slidelid": ("slidelid", 0), "pipe": ("lying", 0), "pens": ("several", 0), "cup": ("square", 0), "deskcup": ("desk", 0)}
# designs that fit to nothing: chosen when the request itself names the thing
FREE = {"bookend": r"\bbook[ -]?(?:ends?|stops?)\b", "soap": r"\bsoap[ -]?(?:dish|tray|saver|holder|rest)\b"}
ALL4, DOWN = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]], [0, 0, -1]


def _lean(a):
    x = math.radians(a["lean"]); return [0, -round(math.sin(x), 4), -round(math.cos(x), 4)]


def _rest(a):
    x = math.radians(a["lean"]); s, k, h = math.sin(x), math.cos(x), a["t"] / 2 + 0.8
    return [round(max(-6.7, (h + 5) * k - 21.8), 3), round(max(10.2, 6.5 + (h + 6) * s), 3)]


def _desk(a, o):
    H = max(a["cup"], a["desk"] + 20.4)
    return [dict(move={"cylinder": [a["d"], o], "at": [0, round(7.8 + a["d"] / 2, 2), 4.1]}, into="holder", enters=DOWN, travel=round(H + 15), held=[DOWN] + ALL4),
            dict(move={"box": [a["dw"], a["dl"], a["desk"]], "at": [0, round(-a["dl"] / 2 - 0.1, 2), round(H - 7.3 - a["desk"], 2)]}, into="holder", enters=[0, 1, 0], travel=a["arm"] + 15, held=[[0, 1, 0], [0, 0, 1], DOWN])]


_joint = lambda a, b, length, stop=True: dict(move=a, into=b, enters=[0, 1, 0], travel=length, held=[[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0]] + [[0, 1, 0]] * stop)
# name -> what it is, its sizes {argument: (what it means, smallest, largest)}, which argument is the user's own thing, and the FIT line for these sizes (o = the thing's own length or height)
READY = {
 "dovetail": ("two boards joined by one sliding dovetail that locks", {"w": ("width of the boards", 30, 200), "l": ("length of the joint", 20, 200)}, None, lambda a, o: _joint("tail_board", "socket_board", a["l"] + 2)),
 "rail": ("a runner plate that slides in a rail with a T-slot", {"w": ("width", 36, 120), "l": ("length", 20, 200)}, None, lambda a, o: _joint("runner", "rail", a["l"] + 2)),
 "drawer": ("one hollow drawer with a knob, in its own open case", {"w": ("inner width of the drawer room", 25, 1000), "l": ("depth front to back", 25, 1000), "h": ("height of the drawer", 14, 500)}, None, lambda a, o: _joint("drawer", "case", a["l"] + 5)),
 "slidelid": ("a hollow box with a lid that slides in from one end and can't be lifted off", {"iw": ("the shorter size inside", 26, 1000), "il": ("the longest size inside, the lid slides along it", 40, 1000), "ih": ("height inside", 6, 500)}, None, lambda a, o: _joint("lid", "box", a["il"] + 5)),
 "lid": ("a hollow box with a lid that is put on top", {"iw": ("width inside", 20, 1000), "id_": ("depth inside", 20, 1000), "ih": ("height inside", 8, 500)}, None, lambda a, o: dict(move="lid", into="box", enters=DOWN, travel=12, held=[DOWN] + ALL4)),
 "tool": ("a stand with a wide foot: ONE round tool or bottle stands upright in its cup, with a gap for a cord", {"cup": ("height of the cup, about 40 percent of the thing's length", 30, 150)}, ("cylinder", {"d": 0}), lambda a, o: dict(move={"cylinder": [a["d"], o], "at": [0, 0, 6.2]}, into="stand", enters=DOWN, travel=a["cup"] + 15, held=[DOWN] + ALL4)),
 "pens": ("a block with a grid of round holes for several equal round things standing upright", {"across": ("how many side by side", 1, 12), "deep": ("how many rows", 1, 8), "hole": ("depth of the holes, about a third of the thing's length", 15, 90)}, ("cylinder", {"d": 0}),
          lambda a, o: dict(move={"cylinder": [a["d"], o], "at": [-(a["across"] - 1) / 2 * (a["d"] + 9), -(a["deep"] - 1) / 2 * (a["d"] + 9), 5.1]}, into="block", enters=DOWN, travel=a["hole"] + 10, held=[DOWN] + ALL4)),
 "pipe": ("a clip screwed to a wall that snaps round one pipe or rod and holds it", {"w": ("width of the clip along the pipe", 12, 80), "screws": ("how many screws", 1, 2)}, ("cylinder", {"d": 0}), lambda a, o: dict(move={"cylinder": [a["d"], o], "at": [-o / 2, 5 + a["d"] / 2 + 0.3, 17.5 + a["d"] / 2, 0, 90, 0]}, into="clip", enters=[0, -1, 0], snap=True, travel=a["d"] + 15, held=[DOWN, [0, 0, 1], [0, 1, 0], [0, -1, 0]])),
 "phone": ("a stand a phone or tablet leans on, with a gap for the cable", {"lean": ("degrees it leans back", 12, 25)}, ("box", {"w": 0, "t": 1}), lambda a, o: dict(move={"box": [a["w"], a["t"], o], "at": [0] + _rest(a) + [-a["lean"], 0, 0]}, into="stand", enters=_lean(a), travel=o * 0.75, held=[DOWN])),
 "cup": ("an upright cup with a wide foot: one flat or square thing (remote control, box, battery pack) stands in it, held on all four sides", {"cup": ("height of the walls, about 40 percent of the thing's height", 10, 150)}, ("box", {"w": 0, "d": 1}),
         lambda a, o: dict(move={"box": [a["w"], a["d"], o], "at": [0, 0, 6.2]}, into="stand", enters=DOWN, travel=a["cup"] + 15, held=[DOWN] + ALL4)),
 "deskcup": ("a holder for one round cup, mug, can or bottle that is pushed onto the edge of a desk or shelf, without screws", {"cup": ("height of the cup", 25, 150), "arm": ("how far it reaches over the desk", 30, 90)}, ("cylinder", {"d": 0}), lambda a, o: _desk(a, o)),
"door": ("a hook that hangs over the top of a door or board, without screws", {"w": ("width of the hook", 15, 80), "reach": ("room in the hook for clothes", 15, 60)}, ("box", {"door": 1}), lambda a, o: dict(move={"box": [200, a["door"], 300], "at": [0, 0, 0]}, into="hook", enters=[0, 0, 1], travel=60, held=[[0, 0, 1]])),
 "bookend": ("a bookend: an upright with a thin foot under the books and its braces on the outside", {"w": ("width", 50, 200), "h": ("height", 80, 250), "foot": ("length of the foot under the books", 50, 150)}, None, lambda a, o: None),
 "soap": ("a soap dish on feet, with slots the water drains through", {"w": ("length inside", 60, 200), "d": ("width inside", 45, 180), "depth": ("depth of the tray", 8, 40)}, None,
          lambda a, o: o and dict(move={"box": o, "at": [0, 0, 9.7]}, into="dish", enters=DOWN, travel=a["depth"] + 15, held=[DOWN] + ALL4)),
}
CHOOSE = """Someone asked for this part:
%s

These designs are ready and proven:
%s

Is one of them the SAME KIND of thing, so that only its sizes have to change? Answer with one line of JSON only:
{"design": "<name, or none>", "sizes": {"<argument>": <mm or number>, ...}, "more": "<empty, unless the request itself names an extra feature that this design does not have, like a name on the front or a second hook: then that, in a few words>"}
Say none when the thing is of another kind, even if a joint or cup in it is similar. Take sizes from the request; leave a size out when the request says nothing about it and a normal one will do."""


def ready(need, words, ask):
    """A proven design with the sizes of this request filled in. -> (program, what is still asked for on top) or None"""
    fits = (need or {}).get("fits") or []; obj = next((f["object"] for f in fits if f.get("object")), None)
    desk = need and need["pieces"] == 1 and len(fits) == 2 and [f["object"] for f in sorted(fits, key=lambda f: "box" in (f.get("object") or {})) if f.get("object")]
    if desk and len(desk) == 2 and "cylinder" in desk[0] and "box" in desk[1]:          # one round thing, and the board that the holder is pushed onto
        obj, fits, desk = desk[0], fits[:1], desk[1]["box"]
    else:
        desk = None
    full = need and need["pieces"] == 2 and len(fits) == 2 and not fits[0].get("object") and obj            # a box with a lid, and the room its contents need
    if full:
        obj, fits = None, fits[:1]
    kind = "cylinder" if obj and obj.get("cylinder") else "box" if obj else None
    can = {n: x for n, x in READY.items() if (x[2][0] if x[2] else None) == kind and (kind or len(fits) == 1 and need["pieces"] == 2)}
    if not kind and fits:          # a lid that is put on is measured differently from one that slides in
        can = {n: x for n, x in can.items() if (n == "lid") == (fits[0].get("kind") == "lid")}
    can = {n: x for n, x in can.items() if (n == "deskcup") == bool(desk)}
    free = [n for n, x in FREE.items() if need and need["pieces"] == 1 and re.search(x, words, re.I)]
    if free and not fits or free == ["soap"] and len(fits) == 1 and kind == "box":
        can = {n: READY[n] for n in free}
    else:
        can = {n: x for n, x in can.items() if n not in FREE}
    if not can or len(fits) > 1:
        return None
    m = re.search(r"\{.*\}", ask([{"role": "user", "content": CHOOSE % (words, "\n".join("%s: %s. Sizes: %s" % (n, x[0], "; ".join("%s = %s (%g to %g)" % ((k,) + v) for k, v in x[1].items())) for n, x in can.items()))}], False) or "", re.S)
    try:
        d = json.loads(m.group(0)); name = str(d["design"]); said = dict(d.get("sizes") or {})
    except (AttributeError, ValueError, KeyError, TypeError):
        return None
    if name not in can or full and name not in ("lid", "slidelid"):
        return None
    if name == "slidelid":
        said = longest(said)
    for k, (_, lo, hi) in READY[name][1].items():          # a size this design can't have: never hand over another one without a word
        try:
            if (not READY[name][2] or k in ("across", "deep")) and not lo * 0.98 <= float(said.get(k, lo)) <= hi * 1.02:
                return None
        except (TypeError, ValueError):
            pass
    if name == "door":          # only its thickness counts, so its real width and height are no reason to fail
        obj["box"] = [200, min(map(float, obj["box"])), 300]
    return fill(name, said, obj, desk or full and full["box"]), str(d.get("more") or "").strip()[:300]


def longest(a):
    """The lid of a box slides along the longest side, whatever order the sizes came in."""
    try:
        if float(a["iw"]) > float(a["il"]):
            return dict(a, iw=a["il"], il=a["iw"])
    except (KeyError, TypeError, ValueError):
        pass
    return a


def fill(name, said, obj=None, inside=None):
    """The program of a proven design with these sizes; its FIT line is worked out from the same numbers."""
    k, i = NEED[name]; text = RECIPES[k][i][1]; what, sizes, own, fit = READY[name]
    a = {n: float(v) for n, v in re.findall(r"(\w+)=(-?[\d.]+)", re.search(r"(?m)^def \w+\((.*)\):", text).group(1))}
    for n, (_, lo, hi) in sizes.items():
        try:
            a[n] = min(hi, max(lo, float(said[n])))
        except (KeyError, TypeError, ValueError):
            pass
    length = None
    if name == "slidelid":
        a, inside = longest(a), inside and sorted(map(float, inside[:2])) + [inside[2]]; said = longest(said)
    if name == "deskcup":
        a["desk"], a["dw"], a["dl"] = sorted(map(float, inside)); a["arm"] = min(a["arm"], max(map(float, inside)) * 0.8); a["cup"] = min(a["cup"] if "cup" in said else max(35, round(float(obj["cylinder"][1]) * 0.45)), float(obj["cylinder"][1]) * 0.9)
    elif inside:                  # big enough for what goes in, with a little air; the rim of the lid reaches 5 mm down
        x, y, z = inside
        a["iw"] = max(a["iw"] if "iw" in said else 0, x + 1.5); y_ = "il" if name == "slidelid" else "id_"
        a[y_] = max(a[y_] if y_ in said else 0, y + 1.5); a["ih"] = max(a["ih"] if "ih" in said else 0, z + (6 if name == "lid" else 1))
    if own:
        v = [float(x) for x in obj[own[0]]]
        if own[0] == "box" and name == "phone":
            t_, w_, h_ = sorted(v); v = [w_, t_, h_]
        if name == "door":
            v = [0, min(v), 0]
        for n, j in own[1].items():
            a[n] = v[j]
        length = v[-1]
    if name == "soap" and obj:          # the user's own piece of soap: room to pick it up, not to slide about
        z, y, x = sorted(map(float, obj["box"])); length = [x, y, z]
        a["w"], a["d"] = max(40, x + 7), max(36, y + 7)
    if name == "tool":
        a["cup"] = a["cup"] if "cup" in said else min(150, max(35, round(length * 0.42))); a["cup"] = min(a["cup"], length * 0.8); a["foot"] = round(max(min(218, max(a["d"] * 1.7 + 20, length * 0.55)), a["d"] + 17.6))
    if name == "cup":
        a["cup"] = min(a["cup"] if "cup" in said else min(150, max(12, round(length * 0.4))), length * 0.8); a["side"] = round(max(8, min(80, length * 0.12, (218 - max(a["w"], a["d"]) - 7.2) / 2)))
    if name == "pens":
        a["hole"] = min(a["hole"] if "hole" in said else min(90, max(15, round(length / 3))), length * 0.7); a["foot"] = round(min(120, max(36, length * 0.3))); a["across"], a["deep"] = int(a["across"]), int(a["deep"])
    if name == "phone":
        a["back"] = round(length * 0.6); a["foot"] = round(max(70, length * 0.6))
    new = lambda m: "%s=%s" % (m.group(1), "%g" % round(a[m.group(1)], 2))
    text = re.sub(r"(?m)^def \w+\(.*\):", lambda m: re.sub(r"(\w+)=(-?[\d.]+)", new, m.group(0)), text, count=1)
    lines = ([dict(move={"box": inside, "at": [0, 0, 2.5]}, into="box", enters=DOWN, travel=a["ih"] + 10, held=[DOWN])] if inside and name != "deskcup" else []) + (fit(a, length) if name == "deskcup" else [x for x in [fit(a, length)] if x])        # first the contents, then the lid
    text = re.sub(r"(?m)^(?:# FIT: .*\n)+", lambda m: "".join("# FIT: " + json.dumps(x) + "\n" for x in lines) or m.group(0), text, count=1)
    head, code = text.split("import ", 1)          # the comments speak about the old sizes
    lines = [x for x in head.splitlines() if x.startswith(("# FIT:", "# LAY:", "# NOTE:"))] + ["# %s, with the sizes of this request." % (what[:1].upper() + what[1:])]
    return "\n".join(lines) + "\nimport " + code


def pick(need, words=""):
    """The proven designs that come closest to what is asked for: at most two."""
    out = []
    for f in (need or {}).get("fits") or []:
        o, k, said = f.get("object") or {}, f.get("kind"), (words + " " + str(f.get("what"))).lower()
        g = "cylinder" if "cylinder" in o else "box" if "box" in o else k if k in RECIPES else None
        if g == "locked":
            g = "drawer" if "drawer" in said else "slidelid" if any(w in said for w in ("lid", "box", "case", "cover")) else g
        if g:
            x = RECIPES[g]
            out += x[::-1] if g == "box" and any(w in said for w in ("hook", "hang", "door")) else x
    out = [x for n, k in FREE.items() if re.search(k, words, re.I) for x in RECIPES[n]] + out
    seen = []
    [seen.append(x) for x in out if x not in seen]
    return seen[:2] or [RECIPES["locked"][1]]
