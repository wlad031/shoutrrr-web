import pytest
from lupa import LuaError

from shoutrrr_web.router.lua import LuaTransformer
from shoutrrr_web.router.scripts import ScriptRepository


def test_transform_stops_infinite_lua_loop(tmp_path):
    scripts = ScriptRepository(tmp_path)
    scripts.write('loop', 'function transform(event, ctx) while true do end end')
    with pytest.raises(LuaError, match='time limit exceeded'):
        LuaTransformer(scripts).transform('loop', {}, 'loop')


def test_transform_limits_lua_memory(tmp_path):
    from lupa import LuaMemoryError

    scripts = ScriptRepository(tmp_path)
    scripts.write('memory', 'function transform(event, ctx) return {message=string.rep("x", 100000000)} end')
    with pytest.raises(LuaMemoryError):
        LuaTransformer(scripts).transform('memory', {}, 'memory')
