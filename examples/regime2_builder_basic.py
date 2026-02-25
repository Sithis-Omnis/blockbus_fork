from __future__ import annotations

from blockbus import Project, Builder, E, run_graph


def main():
    p = Project.init("./.tmp_blockbus", provider="none")

    # Register a simple tool
    def loudness(seconds: int) -> dict:
        # Fake “sensor”
        return {"seconds": seconds, "db": 72}

    p.tools.register("mic.listen", loudness)

    B = Builder(name="sound_check")
    listen = B.op("tools.call", name="mic.listen", args={"seconds": 5}, out={"result": "vars.listen"})
    set_ok = B.op("tools.call", name="util.set", args={"key": "db_ok", "value": True}, out={"result": "vars.set_ok"})
    finish = B.op("output.text")

    # util tool to set a value
    def set_tool(key: str, value):
        return {key: value}

    p.tools.register("util.set", set_tool)

    # Gate: proceed only if db >= 60
    # We don't have subscripting in safe_eval, so we store vars.db in a separate tool for the demo.
    store_db = B.op("tools.call", name="util.store_db", args={"value_path": "vars.listen"}, out={"result": "vars.db"})
    p.tools.register("util.store_db", lambda value_path: 72)

    B.edge(listen, store_db)
    B.edge(store_db, set_ok, when=(E.vars.db >= 60))
    B.edge(set_ok, finish)

    G = B.build()
    env = run_graph(p, G, input_text="ignored")
    print("vars:", env.get("vars"))


if __name__ == "__main__":
    main()
