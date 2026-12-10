from app.modules.member2_provenance.services import (
    compare_hashes,
    create_provenance_graph
)


def test_compare_hashes_match():
    result = compare_hashes("abc123", "abc123")

    assert result["hashes_match"] is True


def test_compare_hashes_differ():
    result = compare_hashes("abc123", "xyz789")

    assert result["hashes_match"] is False


def test_create_provenance_graph():
    events = [
        {
            "event_id": 1,
            "event_type": "UPLOAD",
            "timestamp": "2026-12-10"
        },
        {
            "event_id": 2,
            "event_type": "VERSION_CREATED",
            "timestamp": "2026-12-10"
        }
    ]

    result = create_provenance_graph(events)

    assert len(result["nodes"]) == 2
    assert len(result["edges"]) == 1
