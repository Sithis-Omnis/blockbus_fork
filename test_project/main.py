from blockbus import Project, load_circuit, run_circuit

p = Project.load(".")
# Default starter circuit depends on your provider (LLM-free if provider=none)
default_circuit = "circuits/echo.yaml" if p.llm_cfg.provider in ("none","disabled") else "circuits/chat.yaml"
spec = load_circuit(default_circuit)

print(run_circuit(p, spec, input_text="Bonjour !"))
