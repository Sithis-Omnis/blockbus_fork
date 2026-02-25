# Régime 1 vs Régime 2 (mental model)

BlockBus sert deux usages qui doivent rester **compatibles**.

## Régime 1 — CLI + YAML
- Vous écrivez un circuit en YAML.
- BlockBus compile YAML → IR Graph.
- Un kernel exécute l’IR.

Cible :
- prototypage rapide
- partage de workflows
- futur proxy d’UI graphe

## Régime 2 — API Python (code-first)
- Vous construisez un `CognitiveGraph` (directement ou via `Builder`).
- Vous l’exécutez **sans runner obligatoire**.
- Vous pouvez aussi n’utiliser **que Message M** et/ou **que l’IR + gates**.

Cible :
- greffage progressif sur un code existant
- intégration propre dans d’autres frameworks
- orchestration d’agents/outils/humains sans imposer un “agent builder”

## Idée centrale : métalangage orienté LLM + workflows

BlockBus est un **métalangage pour LLM** (et composants adjacents) qui facilite :
- **boucles** (réflexion, itération, retry, critique)
- **multiplicité des rôles** (writer/reviewer/router/critic) comme *patterns de circuits*
- **prise en charge d’outils** (tool.call/tool.result) sans que le core ne possède les tools
- **workflows** généraux (pas seulement “agents”) : ETL, validation, pipelines hybrides, etc.

Le noyau reste petit :
- **Message M** (grammaire commune)
- **IR Graph** (projection graphe)
- **Gates** (contrats) + `when` (conditions)
- **Kernel** (référence d’exécution) — **en place mais non indispensable**
