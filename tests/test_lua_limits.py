import pytest
from lupa import LuaError

from shoutrrr_web.router.lua import LuaTransformer
from shoutrrr_web.router.scripts import ScriptRepository


def test_transform_stops_infinite_lua_loop(tmp_path):
    scripts = ScriptRepository(tmp_path)
    scripts.write('loop', 'function transform(event, ctx) while true do end end')
    with pytest.raises(LuaError, match='time limit exceeded'):
        LuaTransformer(scripts).transform('loop', {}, 'loop')
