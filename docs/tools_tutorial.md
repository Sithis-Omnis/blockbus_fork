# Tools tutorial (BlockBus)

This tutorial is for contributors who want to add **tools** (host functions) and expose them to circuits.

## Mental model

- **BlockBus does not own your tools.** Your app owns them.
- A circuit node `tools.call` is just a **bridge**: it calls a named function from a registry.
- Tools are best for “existing scripts” or “thin wrappers”: filesystem, HTTP, DB calls, sensors, shell, SMS, etc.

If you want a reusable primitive with spec'd I/O and documentation (and possibly validation),
prefer an **operator plugin** (`@op`) instead.

---

## 1) Define a tool function

A tool is a normal Python callable.

```python
def sms_send(to: str, text: str) -> dict:
    # ...call your provider...
    return {"ok": True}
```

---

## 2) Register it on your Project

```python
from blockbus import Project
p = Project.init("./myproj", provider="none")
p.tools.register("sms.send", sms_send)
```

Now `tools.call` can invoke it.

---

## 3) Call a tool from a circuit (YAML)

```yaml
steps:
  - tools.call:
      name: "sms.send"
      in:
        args:
          to: "+33..."
          text: "Hello"
      out:
        result: "vars.sms_result"
```

---

## 4) Call a tool from code (Regime 2)

```python
from blockbus import Project, Builder, run_graph

p = Project.init("./myproj", provider="none")
p.tools.register("sms.send", sms_send)

B = Builder()
send = B.op("tools.call", name="sms.send", args={"to": "+33...", "text": "Hello"}, out={"result":"vars.sms"})
G = B.build()

env = run_graph(p, G, input_text="ignored")
print(env["vars"]["sms"])
```
