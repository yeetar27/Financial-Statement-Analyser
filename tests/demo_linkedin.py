"""Screenshots demo: same app, sample data clearly labelled as demo."""
import os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "fixtures.py"), encoding="utf-8").read().replace("Apple Inc. (offline fixture)", "Sample Company (demo data)")
fixtures = types.ModuleType("fixtures"); fixtures.__file__ = os.path.join(HERE, "fixtures.py")
exec(compile(src, "fixtures.py", "exec"), fixtures.__dict__)
sys.modules["fixtures"] = fixtures
fixtures.install()
exec(compile(open(os.path.join(HERE, "..", "app.py"), encoding="utf-8").read(), "app.py", "exec"))
