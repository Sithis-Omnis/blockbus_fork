# Schema Packs v1 (plugins)

But : permettre d’ajouter des schémas `payload.structured.schema` **sans modifier** le core BlockBus.

Le core fournit un `SchemaRegistry` (`Project.schemas`) qui :
- connaît les schémas core,
- peut charger des schémas additionnels via **entry points**,
- permet au Repair Engine (mode `pydantic`) de valider strictement.

---

## 1) Interface

Un schema pack est un paquet Python qui expose un entry point :

- groupe : `blockbus.schemas`

L’objet chargé peut être :

1) une **classe Pydantic** qui hérite de `StructuredBase` → enregistrée directement
2) une **fonction** callable qui :
   - soit prend `(registry)` et appelle `registry.register(Model)`
   - soit retourne une liste/itérable de modèles à enregistrer

Les erreurs sont ignorées (schema packs optionnels).

---

## 2) Exemple minimal

```python
from pydantic import Field
from blockbus.schemas.core import StructuredBase

class WebPageV1(StructuredBase):
    schema_uri: str = Field("web.page/v1", alias="schema")
    url: str
    html: str
```

Entry point (pyproject.toml du plugin) :

```toml
[project.entry-points."blockbus.schemas"]
web_page = "my_plugin.schemas:WebPageV1"
```

---

## 3) Pourquoi c’est utile

- L’UI no-code peut manipuler `schema` de façon stable.
- Les gates adaptatives peuvent utiliser `repair_mode: pydantic`.
- Le runtime reste greffable : schéma inconnu → `StructuredUnknown` (round-trip).
