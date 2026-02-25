import json
import threading
import time
import urllib.request
from pathlib import Path
from blockbus.ui.dev_api import serve_dev_api
from blockbus.project import Project

def get_json(url):
    with urllib.request.urlopen(url) as response:
        return json.loads(response.read().decode("utf-8"))

def test_hub_api(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    Project.init(root)

    port = 8782
    t = threading.Thread(target=serve_dev_api, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "require_header": False
    }, daemon=True)
    t.start()
    time.sleep(1)

    url = f"http://127.0.0.1:{port}/api/dev/hub"
    data = get_json(url)
    assert data["ok"]
    assert isinstance(data["packs"], list)

def test_hub_api_content(tmp_path):
    root = tmp_path / "proj2"
    root.mkdir()
    Project.init(root)
    port = 8783
    t = threading.Thread(target=serve_dev_api, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "require_header": False
    }, daemon=True)
    t.start()
    time.sleep(1)
    url = f"http://127.0.0.1:{port}/api/dev/hub"
    data = get_json(url)
    # Check that at least common packs (if any are hardcoded in identity.py) are there
    # or just that it's a valid list.
    assert "packs" in data
