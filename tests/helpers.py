"""Load addon modules by path (several addons share the name 'resources.lib')."""
import importlib.util
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADDONS = os.path.join(ROOT, "addons")


def load(addon_id, relative_path, name):
    path = os.path.join(ADDONS, addon_id, *relative_path.split("/"))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
