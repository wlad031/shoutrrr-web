import time
from typing import Any

from common_python.lua import from_lua, to_lua
from lupa import LuaRuntime

from .scripts import ScriptRepository


class LuaTransformer:
    def __init__(self, scripts: ScriptRepository):
        self.scripts = scripts

    def transform(self, name: str, event: dict[str, Any], route: str) -> dict[str, Any]:
        # The hook remains outside the script environment, so scripts cannot remove it.
        # Bound both Lua allocations and CPU time for untrusted webhook inputs.
        lua = LuaRuntime(unpack_returned_tuples=True, max_memory=16 * 1024 * 1024)
        lua.eval("function(clock, seconds) local deadline = clock() + seconds; "
                 "debug.sethook(function() if clock() > deadline then "
                 "error('Lua execution time limit exceeded') end end, '', 10000) end")(time.thread_time, 2)
        safe_globals = lua.table_from(
            {
                "string": lua.globals().string,
                "math": lua.globals().math,
                "table": lua.globals().table,
                "utf8": lua.globals().utf8,
                "ipairs": lua.globals().ipairs,
                "pairs": lua.globals().pairs,
                "next": lua.globals().next,
                "tonumber": lua.globals().tonumber,
                "tostring": lua.globals().tostring,
                "type": lua.globals().type,
                "select": lua.globals().select,
            }
        )
        loader = lua.eval(
            "function(code, env) "
            "local chunk, err = load(code, 'script', 't', env); "
            "if not chunk then error(err) end; chunk(); return env.transform end"
        )
        transform = loader(self.scripts.read(name), safe_globals)
        if transform is None:
            raise ValueError("script must define transform(event, ctx)")
        result = from_lua(
            transform(
                to_lua(lua, event),
                to_lua(lua, {"script": name, "route": route}),
            )
        )
        return validate_result(result)


def validate_result(result: Any) -> dict[str, Any]:
    if not isinstance(result, dict):
        raise ValueError("transform must return a table/object")
    message = result.get("message")
    if not isinstance(message, str) or not message.strip():
        raise ValueError("transform result must include non-empty message")
    tags = result.get("tags", ["alerts"])
    if isinstance(tags, str):
        tags = [tags]
    if not isinstance(tags, list) or not all(
        isinstance(tag, str) and tag for tag in tags
    ):
        raise ValueError("transform result tags must be a string array")
    payload = {"message": message, "tags": tags}
    if result.get("send") is False:
        payload["send"] = False
    return payload
