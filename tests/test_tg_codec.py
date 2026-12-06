"""Unit tests for MENDELU .tg parser, serializer, and initial layout computation."""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.models import EdgeModel, NodeModel
from backend.tg_codec import parse_tg, serialize_tg

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"
ALL_SAMPLES = [f"{i:02d}.tg" for i in range(1, 21)] + [
    "strom_hvezdicky.tg",
    "multigraf_smycky.tg",
]


def test_samples_directory_contains_all_22_files() -> None:
    """All 22 MENDELU .tg sample files are present in samples/."""
    found = sorted(p.name for p in SAMPLES_DIR.glob("*.tg"))
    assert len(ALL_SAMPLES) == 22
    assert set(found) == set(ALL_SAMPLES)


@pytest.mark.parametrize("filename", ALL_SAMPLES)
def test_parse_all_22_mendelu_samples(filename: str) -> None:
    """All 22 MENDELU .tg sample files parse cleanly with valid layout."""
    sample_path = SAMPLES_DIR / filename
    assert sample_path.is_file(), f"Missing sample file: {sample_path}"

    raw_text = sample_path.read_text(encoding="utf-8")
    parsed = parse_tg(raw_text)

    assert len(parsed["nodes"]) > 0
    assert isinstance(parsed["edges"], list)
    assert isinstance(parsed["directed"], bool)
    assert isinstance(parsed["weighted"], bool)

    node_ids = {n.id for n in parsed["nodes"]}
    for node in parsed["nodes"]:
        assert 0.0 <= node.x <= 1000.0
        assert 0.0 <= node.y <= 600.0
    for edge in parsed["edges"]:
        assert edge.source in node_ids
        assert edge.target in node_ids


@pytest.mark.parametrize("filename", ALL_SAMPLES)
def test_roundtrip_serialize_then_parse_samples(filename: str) -> None:
    """Serializing a parsed sample to .tg and re-parsing preserves topology & weights."""
    raw_text = (SAMPLES_DIR / filename).read_text(encoding="utf-8")
    first = parse_tg(raw_text)

    serialized = serialize_tg(
        first["nodes"], first["edges"], first["directed"], first["weighted"]
    )
    second = parse_tg(serialized)

    assert second["directed"] == first["directed"]
    assert second["weighted"] == first["weighted"]
    assert [n.id for n in second["nodes"]] == [n.id for n in first["nodes"]]
    assert [n.weight for n in second["nodes"]] == [n.weight for n in first["nodes"]]
    assert len(second["edges"]) == len(first["edges"])

    first_sig = [(e.source, e.target, e.weight, e.label) for e in first["edges"]]
    second_sig = [(e.source, e.target, e.weight, e.label) for e in second["edges"]]
    assert second_sig == first_sig


def test_strom_hvezdicky_star_notation_binary_tree() -> None:
    """strom_hvezdicky.tg parses into a 9-node directed binary tree rooted at A with 8 edges."""
    raw_text = (SAMPLES_DIR / "strom_hvezdicky.tg").read_text(encoding="utf-8")
    parsed = parse_tg(raw_text)

    assert parsed["directed"] is True
    assert parsed["weighted"] is False
    assert [n.id for n in parsed["nodes"]] == ["A", "B", "C", "D", "E", "F", "G", "H", "I"]
    assert len(parsed["nodes"]) == 9
    assert len(parsed["edges"]) == 8

    in_deg = {n.id: 0 for n in parsed["nodes"]}
    out_deg = {n.id: 0 for n in parsed["nodes"]}
    edge_pairs = {(e.source, e.target) for e in parsed["edges"]}
    for u, v in edge_pairs:
        out_deg[u] += 1
        in_deg[v] += 1

    roots = [nid for nid, deg in in_deg.items() if deg == 0]
    assert roots == ["A"]
    assert all(in_deg[nid] == 1 for nid in in_deg if nid != "A")
    assert all(deg <= 2 for deg in out_deg.values())
    assert ("A", "B") in edge_pairs
    assert ("A", "C") in edge_pairs
    assert ("F", "I") in edge_pairs


def test_multigraf_smycky_preserves_loop_and_parallel_edges() -> None:
    """multigraf_smycky.tg preserves self-loop D->D and parallel edges A->B (2.5 & 3.0)."""
    raw_text = (SAMPLES_DIR / "multigraf_smycky.tg").read_text(encoding="utf-8")
    parsed = parse_tg(raw_text)

    assert parsed["directed"] is True
    assert parsed["weighted"] is True
    assert [n.id for n in parsed["nodes"]] == ["A", "B", "C", "D", "E"]
    assert len(parsed["edges"]) == 11

    loops = [e for e in parsed["edges"] if e.source == "D" and e.target == "D"]
    assert len(loops) == 1
    assert loops[0].weight == 1.0

    ab_edges = [e for e in parsed["edges"] if e.source == "A" and e.target == "B"]
    assert len(ab_edges) == 2
    assert sorted(e.weight for e in ab_edges if e.weight is not None) == [2.5, 3.0]
    assert len({e.id for e in parsed["edges"]}) == 11

    # Round-trip preserves both loop and parallel edges
    serialized = serialize_tg(parsed["nodes"], parsed["edges"], True, True)
    reparsed = parse_tg(serialized)
    assert len(reparsed["edges"]) == 11
    reparsed_ab = [e for e in reparsed["edges"] if e.source == "A" and e.target == "B"]
    assert sorted(e.weight for e in reparsed_ab if e.weight is not None) == [2.5, 3.0]


def test_node_weights_parse_and_serialize() -> None:
    """Node weights in `u A 10; u B 20; h A > B 5;` parse and round-trip cleanly."""
    tg = "u A 10;\nu B 20;\nh A > B 5;"
    parsed = parse_tg(tg)

    assert parsed["directed"] is True
    assert parsed["weighted"] is True
    assert [(n.id, n.weight) for n in parsed["nodes"]] == [("A", 10.0), ("B", 20.0)]
    assert len(parsed["edges"]) == 1
    assert parsed["edges"][0].source == "A"
    assert parsed["edges"][0].target == "B"
    assert parsed["edges"][0].weight == 5.0

    serialized = serialize_tg(parsed["nodes"], parsed["edges"], True, True)
    assert "u A 10;" in serialized
    assert "u B 20;" in serialized
    assert "h A > B 5 :" in serialized

    reparsed = parse_tg(serialized)
    assert [(n.id, n.weight) for n in reparsed["nodes"]] == [("A", 10.0), ("B", 20.0)]
    assert reparsed["edges"][0].weight == 5.0


def test_reverse_arrow_normalization() -> None:
    """Edges using '<' operator are normalized into source=right, target=left."""
    tg = """
    u A;
    u B;
    h A < B 7 :e1;
    """
    parsed = parse_tg(tg)
    assert parsed["directed"] is True
    assert parsed["weighted"] is True
    assert len(parsed["edges"]) == 1
    edge = parsed["edges"][0]
    assert edge.source == "B"
    assert edge.target == "A"
    assert edge.weight == 7.0
    assert edge.id == "e1"
    assert edge.label == "e1"

    # Round-trip emits canonical '>' direction
    out = serialize_tg(parsed["nodes"], parsed["edges"], True, True)
    assert "h B > A 7 :e1;" in out


def test_negative_weights_loops_and_comments() -> None:
    """Parser supports negative/float weights, self-loops, and '#' / '//' comments."""
    tg = """
    # Hash comment
    // Slash comment
    u X; // inline comment
    u Y; # inline hash
    h X > Y -4.5 :neg;
    h Y > Y 2 :loop;
    """
    parsed = parse_tg(tg)
    assert parsed["directed"] is True
    assert parsed["weighted"] is True
    assert [n.id for n in parsed["nodes"]] == ["X", "Y"]
    assert len(parsed["edges"]) == 2

    neg_edge, loop_edge = parsed["edges"]
    assert (neg_edge.source, neg_edge.target, neg_edge.weight) == ("X", "Y", -4.5)
    assert (loop_edge.source, loop_edge.target, loop_edge.weight) == ("Y", "Y", 2.0)


def test_roundtrip_custom_graph() -> None:
    """Serialize -> parse round-trip on manually constructed NodeModel/EdgeModel."""
    nodes = [NodeModel(id="A", label="A"), NodeModel(id="B", label="B"), NodeModel(id="C", label="C")]
    edges = [
        EdgeModel(id="h1", source="A", target="B", weight=-3.0, label="h1"),
        EdgeModel(id="h2", source="B", target="C", weight=5.0, label="h2"),
    ]
    tg = serialize_tg(nodes, edges, directed=False, weighted=True)
    parsed = parse_tg(tg)
    assert parsed["directed"] is False
    assert parsed["weighted"] is True
    assert [(e.source, e.target, e.weight) for e in parsed["edges"]] == [
        ("A", "B", -3.0),
        ("B", "C", 5.0),
    ]


@pytest.mark.parametrize(
    "invalid_tg",
    [
        "",
        "   \n  # only comment\n",
        "u A",  # missing semicolon
        "x A B;",  # invalid keyword
        "h A > B not_a_number :e1;",  # invalid weight
        "h A > B 1 2 3;",  # too many edge parameters
        "h A > B :;",  # empty label after colon
    ],
)
def test_parse_tg_invalid_inputs_raise_value_error(invalid_tg: str) -> None:
    """Malformed .tg input raises descriptive ValueError."""
    with pytest.raises(ValueError):
        parse_tg(invalid_tg)
