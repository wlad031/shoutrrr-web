import tempfile
import unittest
from pathlib import Path

from shoutrrr_web.router.lua import LuaTransformer
from shoutrrr_web.router.scripts import ScriptRepository


class LuaTransformerTest(unittest.TestCase):
    def setUp(self):
        self.temporary_dir = tempfile.TemporaryDirectory()
        self.scripts = ScriptRepository(Path(self.temporary_dir.name))
        self.transformer = LuaTransformer(self.scripts)

    def tearDown(self):
        self.temporary_dir.cleanup()

    def test_transform_converts_event_and_defaults_tags(self):
        self.scripts.write(
            "test",
            "function transform(event, ctx) "
            "return {message = event.title .. ':' .. ctx.route} end",
        )

        result = self.transformer.transform("test", {"title": "Alert"}, "test/team")

        self.assertEqual(result, {"message": "Alert:test/team", "tags": ["alerts"]})

    def test_invalid_script_name_is_rejected(self):
        with self.assertRaises(ValueError):
            self.scripts.path_for("../escape")
