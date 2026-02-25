# UI no-code : base de départ (ReactFlow-friendly)

Objectif : permettre à quelqu’un de commencer une UI no-code sans connaître BlockBus.

BlockBus fournit déjà :
- un format **graph.json** (IR) que l’UI peut générer/éditer
- un runner CLI/API qui exécute ce graph
- des artifacts exportables (events NDJSON, state.json, ui.json optionnel)

L’UI est un client : elle ne doit jamais être une dépendance du runtime.

---

## 1) Le workflow minimal côté UI

1) L’UI édite un `graph.json`.
2) L’UI lance BlockBus :

```bash
blockbus graph run --graph ./graphs/workflow.json --export --include-ui
```

3) L’UI lit le dossier `runs/<run_id>/` :
- `graph.json` (echo)
- `events.ndjson`
- `state.json`
- `ui.json` (optionnel)

---

## 2) `graph.json` : structure

Un graph contient :
- `nodes`: { node_id: {op, params} }
- `edges`: [ {src, dst, when, gate, src_port, dst_port} ]
- `entry`: node_id

Le détail est dans : `docs/ui/no_code_contract_v1.md`.

---

## 3) Palette de blocks (ops)

L’UI peut construire sa palette :
- soit en lisant la config `blockbus.toml` + en listant les ops (CLI)
- soit en appelant une future API (non nécessaire pour MVP)

CLI utiles :

```bash
blockbus ops list --path <project>
blockbus ops schema --out ./ops_schema.json --path <project>
blockbus ui list --json --path <project>
```

- `ops_schema.json` sert à générer des formulaires de paramètres.
- `ui list` ajoute labels/icônes/catégories quand dispo.

---

## 4) Exécution / Observabilité

`events.ndjson` contient les événements kernel + `kernel.message`.
Ça permet :
- d’afficher la progression
- d’expliquer pourquoi une edge est bloquée
- d’afficher les messages (wire envelope)

`state.json` contient :
- `trace` (messages)
- `_bb.last_message`
- `output.text`

---

## 5) Guidelines UI

- L’UI doit être robuste : si `ui.json` absent → fallback (op name + params schema).
- Ne jamais exécuter du code contenu dans un message ou un paramètre.
- Les “gates adaptatives” peuvent modifier les messages : afficher les events `gate.repair.*`.


---

## 6) Prototype UI fourni dans le repo

Le repo contient un prototype ReactFlow minimal (client) dans `ui/`.

Démarrer :

```bash
cd ui
npm install
npm run dev
```

Générer un catalogue pour la palette (depuis un projet BlockBus) :

```bash
blockbus catalog export --project . --out ui_catalog.json
```

Puis charger `ui_catalog.json` dans l'UI.

Exporter `graph.json` depuis l'UI, puis exécuter :

```bash
blockbus graph run --graph graph.json --export
```

L'UI peut aussi exporter un workspace :
- `graph.json`
- `layout.json`
- `ui_prefs.json` (styles par catégorie + paramètres projet UI)

Note : l'UI n'appelle pas le CLI directement (sécurité/portabilité). Elle exporte les fichiers et une commande.
