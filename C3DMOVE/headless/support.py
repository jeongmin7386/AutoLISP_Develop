"""Execute the actual assembled L27 core, with no AutoCAD startup forms."""
from functools import lru_cache
import sys
from pathlib import Path

from lisp import Runtime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import CORE, render


@lru_cache(maxsize=1)
def core():
    return Runtime(render()[CORE])


@lru_cache(maxsize=1)
def orbit_core():
    from build_orbit import CORE, render_orbit
    return Runtime(render_orbit()[CORE])


@lru_cache(maxsize=1)
def push_core():
    from build_push import CORE, render_push
    return Runtime(render_push()[CORE])


@lru_cache(maxsize=1)
def chain_core():
    from build_chain import CORE, render_chain
    return Runtime(render_chain()[CORE])


@lru_cache(maxsize=1)
def wedge_core():
    from build_wedge import CORE, render_wedge
    return Runtime(render_wedge()[CORE])


@lru_cache(maxsize=1)
def relay_core():
    from build_relay import CORE, render_relay
    return Runtime(render_relay()[CORE])


@lru_cache(maxsize=1)
def branch_core():
    from build_branch import CORE, render_branch
    return Runtime(render_branch()[CORE])


@lru_cache(maxsize=1)
def merge_core():
    from build_merge import CORE, render_merge
    return Runtime(render_merge()[CORE])


@lru_cache(maxsize=1)
def rotary_core():
    from build_rotary import CORE, render_rotary
    return Runtime(render_rotary()[CORE])


@lru_cache(maxsize=1)
def mixed_core():
    from build_mixed import CORE, render_mixed
    return Runtime(render_mixed()[CORE])


@lru_cache(maxsize=1)
def lever_core():
    from build_lever import CORE, render_lever
    return Runtime(render_lever()[CORE])


@lru_cache(maxsize=1)
def cam_core():
    from build_cam import CORE, render_cam
    return Runtime(render_cam()[CORE])


@lru_cache(maxsize=1)
def spring_core():
    from build_spring import CORE, render_spring
    return Runtime(render_spring()[CORE])


@lru_cache(maxsize=1)
def profile_core():
    from build_profile import CORE, render_profile
    return Runtime(render_profile()[CORE])
