"""A test file must pass whether it runs alone or after any other, so each one
that loads the widget takes the suite's own settings first. One that did not
was measured in whatever theme the developer had saved, or in the theme of
whichever test file happened to load the widget before it."""
import ast
from pathlib import Path
import unittest

TESTS = Path(__file__).parent


def isolates(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [alias.name for alias in node.names]
        return "test_core" in names
    return "SMITH_AGENTS_CONFIG_DIR" in ast.unparse(node)


def loads_widget(node):
    if isinstance(node, ast.ImportFrom):
        return (node.module or "").split(".")[0] == "smith_agents"
    return isinstance(node, ast.Import) and any(alias.name.split(".")[0] == "smith_agents" for alias in node.names)


class IsolationTests(unittest.TestCase):
    def test_every_file_takes_the_suites_settings_before_loading_the_widget(self):
        exposed = []
        for path in sorted(TESTS.glob("test_*.py")):
            isolated = False
            for statement in ast.parse(path.read_text(encoding="utf-8")).body:
                isolated = isolated or isolates(statement)
                if not isolated and any(loads_widget(node) for node in ast.walk(statement)):
                    exposed.append(path.name)
                    break
        self.assertEqual(exposed, [])


if __name__ == "__main__":
    unittest.main()
