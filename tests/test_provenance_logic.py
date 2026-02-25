from blockbus.packs.provenance import build_provenance_index, OriginRef
from unittest.mock import MagicMock

def test_build_provenance_index():
    proj = MagicMock()
    # Mock ops
    op_meta = MagicMock()
    op_meta.name = "my.op"
    op_meta.origin_dist = "my-pack"
    op_meta.origin_group = "blockbus.ops"
    op_meta.origin_ep_name = "myop"
    proj.ops.list.return_value = {"my.op": op_meta}

    # Mock tools
    proj.tools.list.return_value = {"my.tool": {}}
    proj.tools.origin_for.return_value = OriginRef(dist="my-pack", group="blockbus.tools", ep_name="mytool")

    # Mock schemas
    proj.schemas.list_uris.return_value = ["my.schema"]
    proj.schemas.origin_for.return_value = OriginRef(dist="my-pack", group="blockbus.schemas", ep_name="myschema")

    idx = build_provenance_index(proj)

    # "my-pack" should be in the index
    assert "my-pack" in idx
    entry = idx["my-pack"]
    assert entry["ops"][0]["name"] == "my.op"
    assert entry["tools"][0]["name"] == "my.tool"
    assert entry["schemas"][0]["uri"] == "my.schema"
