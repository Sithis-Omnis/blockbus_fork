from blockbus import Stack
from blockbus.adapters import OpenAIAdapter
from blockbus.blocks import normalize_input, memory_search, llm_prompt, output_text

s = (Stack(llm=OpenAIAdapter(model="gpt-4.1-mini"))
     .then(normalize_input())
     .then(memory_search(scope="private:chat", k=6))
     .then(llm_prompt("Mémoire:\n{{memory.context}}\n\nQ: {{input.text}}\nA:"))
     .then(output_text()))

print(s.run_text("Explique BlockBus en 2 phrases.", ctx=type("Ctx",(object,),{"llm":s.llm,"memory":None,"tools":None})()))
