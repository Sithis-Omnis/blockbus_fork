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

def test_explain_artifact(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    Project.init(root)

    port = 8786
    t = threading.Thread(target=serve_dev_api, kwargs={
        "host": "127.0.0.1",
        "port": port,
        "project_path": root,
        "allow_run": True,
        "require_header": False
    }, daemon=True)
    t.start()
    time.sleep(1)

    url = f"http://127.0.0.1:{port}/api/dev/run"
    graph = {
        "version": 1,
        "entry": "n1",
        "nodes": [
            {"id": "n1", "op": "kernel.noop", "params": {"foo": "bar"}}
        ],
        "edges": []
    }

    data = post_json(url, {"graph": graph, "run_id": "r1", "export": True})
    assert data["ok"]

    explain_path = root / "runs" / "r1" / "explain_why.json"
    assert explain_path.exists()
    explain_json = json.loads(explain_path.read_text())
    assert explain_json["schema"] == "explain_why/v1"
    assert explain_json["data"]["n1"]["params"]["foo"] == "bar"

def test_explain_artifact_multiple_nodes(tmp_path):
    root = tmp_path / "proj2"
    root.mkdir()
    Project.init(root)
    port = 8787
    t = threading.Thread(target=serve_dev_api, kwargs={"host": "127.0.0.1", "port": port, "project_path": root, "allow_run": True, "require_header": False}, daemon=True)
    t.start()
    time.sleep(1)
    graph = {"version": 1, "entry": "n1", "nodes": [{"id": "n1", "op": "kernel.noop", "params": {"a": 1}}, {"id": "n2", "op": "kernel.noop", "params": {"b": 2}}], "edges": []}
    post_json(f"http://127.0.0.1:{port}/api/dev/run", {"graph": graph, "run_id": "r2", "export": True})
    explain_path = root / "runs" / "r2" / "explain_why.json"
    data = json.loads(explain_path.read_text())["data"]
    assert data["n1"]["params"]["a"] == 1
    assert data["n2"]["params"]["b"] == 2
