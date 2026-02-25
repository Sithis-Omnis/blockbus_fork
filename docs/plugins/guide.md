# Guide plugins BlockBus (ops, tools, schemas, UI)

Ce document s'adresse à quelqu'un qui **ne connaît pas BlockBus** et veut ajouter des blocs / tools / schémas de façon propre.

BlockBus est volontairement découpé en couches :
- **runtime / kernel / IR** : exécution (doit rester stable)
- **plugins** : extensions installables (facultatives)
- **UI metadata** : décorations pour une interface graphique (facultatives, ne doivent jamais casser le runtime)

L'idée : *n'importe quel module Python peut devenir un block*, et *n'importe quel catalogue de tools externes peut être branché*.

---

## Vue d’ensemble : 4 types d’extensions

### 1) Ops (blocks)
Un **op** est un block exécutable dans un circuit (YAML) ou un graph JSON.

- Entry point : `blockbus.ops`
- Contrat : une fonction Python qui reçoit `(params, state, ctx)` et renvoie un dict (ou un `Message`).

### 2) Schemas (structured payloads)
Un **schema pack** fournit des payloads `structured` validables via Pydantic.

- Entry point : `blockbus.schemas`
- Contrat : enregistrer une ou plusieurs classes `StructuredBase`.

### 3) Tools providers
Un **tool provider** expose des tools (style “tool registry”) : list + call.

- Entry point : `blockbus.tools`
- Contrat : un objet provider avec :
  - `list_tools() -> Iterable[str]`
  - `call_tool(tool_name: str, args: dict) -> Any`

> Important : un tool provider n’est pas un op.
> Il est appelé via l’op built-in `tools.call`.

### 4) UI metadata
La UI metadata sert uniquement à rendre la palette de blocks plus agréable.

- Entry point : `blockbus.ui`
- Contrat : enregistrer des `BlockUIMeta(op=..., label=..., category=..., icon=...)`

**Invariant** : si un plugin UI est cassé → on l’ignore, l’exécution continue.

---

## Démarrer : générer un pack plugin (scaffold)

Commande recommandée :

```bash
blockbus craft plugin my_pack --op web.crawl --op osint.lookup
```

Ça génère un package pip installable (layout `src/`) avec entrypoints pour :
- ops
- schemas
- tools
- ui

Installation (mode editable) :

```bash
cd my_pack
pip install -e .
```

Vérification :

```bash
blockbus ops list --path <ton-projet>
blockbus ui list --path <ton-projet>
```

---

## Implémenter un op (block)

Dans `my_pack/ops.py` :

```python
from blockbus.ops import op

@op("web.crawl")
def crawl(params, state, ctx):
    url = params.get("url")
    # ... crawler ...
    html = "<html>...</html>"
    return {"html": html}
```

### Op “message-first” (recommandé)
Tu peux retourner un `Message` (wire envelope + trace + gates) :

```python
from blockbus.message import Message

@op("web.crawl")
def crawl(params, state, ctx):
    url = params["url"]
    html = "..."
    return Message.structured("web.page/v1", {"url": url, "html": html})
```

Pourquoi c’est bien :
- le message est typé (`schema`)
- les gates peuvent valider / réparer
- l’UI peut afficher proprement

---

## Ajouter un schéma (structured payload)

Dans `my_pack/schemas.py` :

```python
from pydantic import Field
from blockbus.schemas.core import StructuredBase

class WebPageV1(StructuredBase):
    schema_uri: str = Field("web.page/v1", alias="schema")
    url: str
    html: str

def register(registry):
    registry.register(WebPageV1)
```

À partir de là :
- `Message.from_wire(..., schemas=project.schemas)` peut upgrader un `StructuredUnknown` en `WebPageV1`.
- le Repair Engine peut réparer vers `web.page/v1` et revalider.

---

## Ajouter un tool provider (externe)

Dans `my_pack/tools.py` :

```python
class Provider:
    name = "my_pack"

    def list_tools(self):
        return ["osint.lookup"]

    def call_tool(self, tool_name, args):
        if tool_name == "osint.lookup":
            return {"ok": True, "args": args}
        raise KeyError(tool_name)


def provider():
    return Provider()
```

Appel depuis un workflow :
- via op built-in `tools.call`.

---

## Lier aux graphiques (UI)

L’UI ne lit pas le code des ops.
Elle lit :
- **graph.json** : le workflow no-code
- **ui.json** (optionnel) : décoration palette
- **events.ndjson** : timeline d’exécution
- **state.json** : état final + trace

Pour exporter :

```bash
blockbus graph run --graph graphs/foo.json --export --include-ui
```

Le contrat “no-code UI” est dans : `docs/ui/no_code_contract_v1.md`.

---

## Sécurité (important)

- Les payloads texte peuvent contenir de l’injection. Les réparations LLM doivent traiter l’input comme **donnée non fiable**.
- Les tools externes peuvent exécuter des actions réseau / système : documenter ce qu’ils font.
- Les plugins doivent être testables. Minimum : un `pytest` simple pour un op.

