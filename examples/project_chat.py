"""Project-based example with durable SQLite memory.

This runs *without* the kernel (legacy Stack API), but uses a Project directory
so memory is persisted to the project's SQLite DB.

Try:
  cd demo_project
  python ../examples/project_chat.py

Requires (if you want real LLM output):
  - pip install blockbus[openai]
  - export OPENAI_API_KEY="..."
"""

from blockbus import Project, Stack
from blockbus.blocks import normalize_input, memory_search, llm_prompt, memory_add, output_text


def main():
    project = Project.load(".")

    stack = (
        Stack(llm=project.llm, memory=project.memory, tools=project.tools)
        .then(normalize_input())
        .then(memory_search(scope="private:chat", k=10))
        .then(llm_prompt("Mémoire:\n{{memory.context}}\n\nUtilisateur: {{input.text}}\nAssistant:"))
        .then(output_text())
        .then(memory_add(scope="private:chat", text_path="output.text"))
    )

    q = "Quelle est la différence entre Stack et Kernel dans BlockBus ?"

    # Store the user turn
    project.memory.add("private:chat", text=f"USER: {q}", data={"role": "user"})

    a = stack.run_text(q)
    print(a)


if __name__ == "__main__":
    main()
