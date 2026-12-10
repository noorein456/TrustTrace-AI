
import networkx as nx


def compare_hashes(hash1: str, hash2: str):
    return {
        "hashes_match": hash1 == hash2,
        "message": (
            "Both versions have identical fingerprints."
            if hash1 == hash2
            else "The fingerprints are different."
        )
    }


def create_provenance_graph(events: list):
    graph = nx.DiGraph()

    for event in events:
        event_id = event.get("event_id")
        event_type = event.get("event_type")

        graph.add_node(
            event_id,
            event_type=event_type,
            timestamp=str(event.get("timestamp"))
        )

    for i in range(len(events) - 1):
        graph.add_edge(
            events[i].get("event_id"),
            events[i + 1].get("event_id")
        )

    return {
        "nodes": [
            {"id": node, **data}
            for node, data in graph.nodes(data=True)
        ],
        "edges": [
            {"source": source, "target": target}
            for source, target in graph.edges()
        ]
    }
