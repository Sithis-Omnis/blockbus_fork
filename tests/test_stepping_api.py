import json
import threading
import time
import urllib.request
from pathlib import Path
from blockbus.ui.dev_api import serve_dev_api
from blockbus.project import Project

def post_json(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode("utf-8"))

def test_stepping_api(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    Project.init(root)

    # Start server in thread
    port = 8780
    t = threading.Thread(target=serve_dev_api, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "allow_run": True,
        "require_header": False
    }, daemon=True)
    t.start()
    time.sleep(1) # wait for server

    url_base = f"http://127.0.0.1:{port}/api/dev"

    graph = {
        "version": 1,
        "entry": "n1",
        "nodes": [
            {"id": "n1", "op": "kernel.noop", "params": {}},
            {"id": "n2", "op": "kernel.noop", "params": {}}
        ],
        "edges": [
            {"src": "n1", "dst": "n2"}
        ]
    }

    # Start run
    data = post_json(f"{url_base}/run/start", {"graph": graph, "run_id": "test_run"})
    assert data["ok"]
    assert data["run_id"] == "test_run"
    assert data["frontier"] == ["n1"]

    # Step 1
    data = post_json(f"{url_base}/run/step", {"run_id": "test_run"})
    assert data["stepped"]
    assert data["current_node"] == "n1"
    assert data["frontier"] == ["n2"]
    assert not data["finished"]

    # Step 2
    data = post_json(f"{url_base}/run/step", {"run_id": "test_run"})
    assert data["stepped"]
    assert data["current_node"] == "n2"
    assert data["frontier"] == []
    assert data["finished"]

    # Stop
    data = post_json(f"{url_base}/run/stop", {"run_id": "test_run"})
    assert data["ok"]

def test_stepping_api_status(tmp_path):
    root = tmp_path / "proj2"
    root.mkdir()
    Project.init(root)
    port = 8781
    t = threading.Thread(target=serve_dev_api, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "allow_run": True,
        "require_header": False
    }, daemon=True)
    t.start()
    time.sleep(1)
    url_base = f"http://127.0.0.1:{port}/api/dev"
    graph = {"version": 1, "entry": "n1", "nodes": [{"id": "n1", "op": "kernel.noop", "params": {}}], "edges": []}
    post_json(f"{url_base}/run/start", {"graph": graph, "run_id": "r2"})
    data = post_json(f"{url_base}/run/status", {"run_id": "r2"})
    assert data["ok"]
    assert data["frontier"] == ["n1"]
