"""Simple Stack example (no project directory needed).

This uses the legacy Stack API (no kernel). It composes a few Python blocks.

Requires:
  - pip install blockbus[openai]
  - export OPENAI_API_KEY="..."
"""

from blockbus import Stack
from blockbus.adapters import OpenAIAdapter
from blockbus.blocks import normalize_input, llm_prompt, output_text


def main():
    llm = OpenAIAdapter(model="gpt-4.1-mini")

    stack = (
        Stack(llm=llm)
        .then(normalize_input())
        .then(llm_prompt("Question: {{input.text}}\nRéponse concise:"))
        .then(output_text())
    )

    print(stack.run_text("Donne 2 idées d\'usage de BlockBus."))


if __name__ == "__main__":
    main()
