"""AST import-layering DAG check enforcing downward dependencies across frc_design_kernel."""
import ast
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "frc_design_kernel"

# Lower layers may import only same-rank or lower-rank subpackages.
LAYER_RANKS = {
    "geometry": 0,
    "motion": 0,
    "kernel": 0,
    "source": 1,
    "builder": 2,
    "measure": 3,
    "trials": 4,
}


def upward_layer_imports(pkg_root: Path, ranks: dict[str, int] = LAYER_RANKS) -> list[str]:
    """Return every import inside pkg_root that points from a lower layer to a higher layer."""
    pkg_name = pkg_root.name
    violations: list[str] = []
    for path in sorted(pkg_root.rglob("*.py")):
        rel = path.relative_to(pkg_root)
        if not rel.parts or rel.parts[0] not in ranks:
            continue
        src_layer = rel.parts[0]
        src_rank = ranks[src_layer]
        pkg_parts = [pkg_name, *rel.parts[:-1]]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            targets: list[str] = []
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = pkg_parts[: len(pkg_parts) - node.level + 1] if node.level else []
                stem = ".".join([*base, *([node.module] if node.module else [])])
                targets = [stem] if node.module else [f"{stem}.{alias.name}" if stem else alias.name for alias in node.names]
            for target in targets:
                parts = target.split(".")
                if len(parts) >= 2 and parts[0] == pkg_name and parts[1] in ranks:
                    dst_layer = parts[1]
                    if ranks[dst_layer] > src_rank:
                        violations.append(f"{rel.as_posix()}:{node.lineno} {src_layer} -> {dst_layer} ({target})")
    return sorted(set(violations))


class LayerDagTests(unittest.TestCase):
    def test_no_upward_layer_imports(self):
        """Catches any upward dependency inversion across geometry/motion/kernel/source/builder/measure/trials."""
        self.assertEqual(upward_layer_imports(PACKAGE), [])

    def test_control_upward_import_is_caught(self):
        """Control: catches a DAG checker that fails to report source->trials or builder->measure imports."""
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "fake_pkg"
            for rel, code in (
                ("__init__.py", ""),
                ("source/__init__.py", ""),
                ("source/a.py", "from ..trials import b\n"),
                ("builder/__init__.py", ""),
                ("builder/c.py", "def f():\n    from ..measure import d\n"),
                ("measure/__init__.py", ""),
                ("measure/d.py", "x = 1\n"),
                ("trials/__init__.py", ""),
                ("trials/b.py", "x = 2\n"),
            ):
                p = pkg / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding="utf-8")
            found = upward_layer_imports(pkg)
            self.assertEqual(len(found), 2)
            self.assertTrue(any("source -> trials" in v for v in found))
            self.assertTrue(any("builder -> measure" in v for v in found))


if __name__ == "__main__":
    unittest.main()
