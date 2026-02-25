from __future__ import annotations

from pathlib import Path

from pydantic import Field
from typing import Literal

from blockbus.project import Project
from blockbus.catalog_ui import build_ui_catalog
from blockbus.schemas.core import StructuredBase


def test_catalog_includes_origin_objects(tmp_path: Path):
    p = Project.init(tmp_path / "p", provider="none", model="none")
    proj = Project.load(tmp_path / "p")

    # Inject a lightweight custom op with explicit provenance.
    def dummy(params, state, ctx):
        return {"result": "ok"}

    proj.ops.register(
        "acme.dummy",
        dummy,
        origin_dist="acme-pack",
        origin_group="blockbus.ops",
        origin_ep_name="acme_ops",
    )

    # Inject a lightweight custom schema with explicit provenance.
    class AcmeSchemaV1(StructuredBase):
        schema_uri: Literal["acme.schema/v1"] = Field("acme.schema/v1", alias="schema")
        value: str = "x"

    proj.schemas.register(
        AcmeSchemaV1,
        origin_dist="acme-pack",
        origin_group="blockbus.schemas",
        origin_ep_name="acme_schemas",
    )

    cat = build_ui_catalog(proj, include_ui=False, include_schemas=True)

    op = next(o for o in cat["ops"] if o["name"] == "acme.dummy")
    assert op["origin"]["dist"] == "acme-pack"
    assert op["origin"]["group"] == "blockbus.ops"
    assert op["origin"]["ep_name"] == "acme_ops"
    assert op.get("origin_kind")

    # Builtin should have a stable dist provenance.
    builtin = next(o for o in cat["ops"] if o["name"] == "input.normalize")
    assert builtin["origin"]["dist"] == "blockbus"

    schemas = cat.get("schemas") or []
    acme = next(s for s in schemas if (s.get("uri") if isinstance(s, dict) else "") == "acme.schema/v1")
    assert acme["origin"]["dist"] == "acme-pack"
