import json
import threading
import time
import urllib.request
from pathlib import Path
from blockbus.ui.serve import serve_ui
from blockbus.project import Project

def get_json(url):
    with urllib.request.urlopen(url) as response:
        return json.loads(response.read().decode("utf-8"))

def test_hot_reload(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    Project.init(root)
    if not (root / "circuits").exists():
        (root / "circuits").mkdir()
    c1 = root / "circuits" / "c1.yaml"
    c1.write_text("version: 1", encoding="utf-8")

    port = 8784
    t = threading.Thread(target=serve_ui, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "watch": True
    }, daemon=True)
    t.start()
    time.sleep(1)

    url = f"http://127.0.0.1:{port}/api/dev/ping"
    d1 = get_json(url)
    v1 = d1.get("version")
    assert v1 is not None

    # Change a file
    time.sleep(1.1)
    c1.write_text("version: 2", encoding="utf-8")

    # Wait for watcher
    time.sleep(2.5)

    d2 = get_json(url)
    v2 = d2.get("version")
    assert v2 > v1

def test_hot_reload_no_watch(tmp_path):
    root = tmp_path / "proj2"
    root.mkdir()
    Project.init(root)
    if not (root / "circuits").exists():
        (root / "circuits").mkdir()
    c1 = root / "circuits" / "c1.yaml"
    c1.write_text("v: 1")

    port = 8785
    t = threading.Thread(target=serve_ui, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "watch": False
    }, daemon=True)
    t.start()
    time.sleep(1)
    url = f"http://127.0.0.1:{port}/api/dev/ping"
    v1 = get_json(url).get("version")
    time.sleep(1.1)
    c1.write_text("v: 2")
    time.sleep(2)
    v2 = get_json(url).get("version")
    assert v1 == v2
