"""What a connected buyer sees of a declared shipment.

The frozen evidence pack names producers (farmer names) in several places:
the producer list, custody inputs, the plot list and the GeoJSON
ProducerName. Unless the supplier turns names on for that buyer, every
occurrence of a farmer's name or id is replaced by a stable code
("Producer 01"), and documents attached to farmers are left out.
National ID and phone numbers are never in the pack to begin with.
"""
import copy


def _codes(pack: dict) -> dict[str, str]:
    codes: dict[str, str] = {}
    for i, p in enumerate(pack.get("producers") or [], start=1):
        code = f"Producer {i:02d}"
        for key in ("name", "farmer_id"):
            v = p.get(key)
            if isinstance(v, str) and v.strip() and v not in codes:
                codes[v] = code
    return codes


def _replace(node, codes: dict[str, str]):
    if isinstance(node, dict):
        return {k: _replace(v, codes) for k, v in node.items()}
    if isinstance(node, list):
        return [_replace(v, codes) for v in node]
    if isinstance(node, str) and node in codes:
        return codes[node]
    return node


def buyer_pack(pack: dict, geojson: dict, show_producer_names: bool, include_documents: bool) -> tuple[dict, dict]:
    """(pack, geojson) as this buyer may see them."""
    pack = copy.deepcopy(pack or {})
    geojson = copy.deepcopy(geojson or {})
    if not show_producer_names:
        codes = _codes(pack)
        pack = _replace(pack, codes)
        geojson = _replace(geojson, codes)
        for p in pack.get("producers") or []:
            p.pop("has_national_id", None)
    pack["documents"] = allowed_documents(pack, show_producer_names, include_documents)
    pack["shared_view"] = {
        "producer_names": "shown" if show_producer_names else "hidden by the supplier",
        "documents": "included" if include_documents else "not shared",
    }
    return pack, geojson


def allowed_documents(pack: dict, show_producer_names: bool, include_documents: bool) -> list[dict]:
    if not include_documents:
        return []
    docs = pack.get("documents") or []
    if show_producer_names:
        return list(docs)
    return [d for d in docs if not str(d.get("linked_to", "")).startswith("farmer:")]
