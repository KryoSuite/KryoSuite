# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""finish.py round MODEL.glb            flat patches on soft bodies become round again
   finish.py whole MODEL.glb [many]     what floats beside it goes (see whole.py)
   finish.py paint MODEL.glb PICTURE [metal]    the picture's real detail goes back on the paint, and fur is no longer half metal
   finish.py stand MODEL.glb [base] [cut=SHARE]    a model that falls over gets a slightly flatter underside, or the answer "needs_base" (see stand.py)
   finish.py front MODEL.glb TURNS [PRINT.stl]    the side the picture shows becomes the front (see front.py)
The file is only replaced when the step worked and the new file opens. Prints one JSON line. Processor only."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repaint as R
R.MIRROR_BEFORE = 45      # the far side gets its paint too, also on a busy PC


def main(what, glb, picture=None, *more):
    new = glb + ".new.glb"
    try:
        R.quiet()
        if what == "front":
            import front
            front.front(glb, more[0] if more else None, int(picture) % 4)
            return {"step": what, "done": True, "info": {"turns": int(picture) % 4}}
        if what == "round":
            import round_glb
            info = round_glb.round_glb(glb, new); good = bool(info.get("changed"))
        elif what == "whole":
            import whole
            info = whole.whole(glb, new, picture == "many"); good = bool(info.get("changed"))
            if good:
                import stand
                if len(stand.load(new)[4]) + info["gone"] != len(stand.load(glb)[4]):
                    raise RuntimeError("the new file doesn't add up")
                os.replace(new, glb)
            return {"step": what, "done": good, "info": info}
        elif what == "stand":
            import stand
            words = [w for w in (picture, *more) if w]
            info = stand.stand(glb, new, **stand.options(words)); good = bool(info.get("changed"))
        else:
            R.METAL = "metal" in more          # die-cast and other real metal: never take its shine away
            info = R.repaint(picture, glb, new) or {}; good = bool(info.get("changed"))
            info.update(yaw=(info.get("camera") or {}).get("yaw"), error=(info.get("match") or {}).get("error"))      # where the picture was taken from; known even when the paint stays as it is
        if good:
            if what == "stand":
                a, b = ({"v": x[3], "f": x[4]} for x in (stand.load(glb), stand.load(new)))
            else:
                a, b = R.glb_open(glb), R.glb_open(new)
            grown = bool(info.get("base_added"))
            if (len(a["f"]) != len(b["f"]) or len(a["v"]) != len(b["v"])) != grown or len(b["f"]) < len(a["f"]):
                raise RuntimeError("the new file lost parts of the model")
            os.replace(new, glb)
        return {"step": what, "done": good, "info": {k: v for k, v in info.items() if isinstance(v, (str, int, float, bool))}}
    except Exception as e:
        return {"step": what, "done": False, "why": "%s: %s" % (type(e).__name__, e)}
    finally:
        if os.path.exists(new):
            os.remove(new)


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:])))
