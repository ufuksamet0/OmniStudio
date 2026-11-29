"""Workflow DAG: typed ports, cycle + type validation, ComfyUI import with report."""
from __future__ import annotations

# Node type → (input ports {name: type}, output ports {name: type})
NODE_TYPES: dict[str, dict] = {
    "prompt": ({"text": "string"}, {"prompt": "string"}),
    "seed": ({"value": "int"}, {"seed": "int"}),
    "generate_image": ({"prompt": "string", "seed": "int"}, {"image": "image"}),
    "generate_audio": ({"prompt": "string", "seed": "int"}, {"audio": "audio"}),
    "generate_video": ({"prompt": "string", "seed": "int"}, {"video": "video"}),
    "generate_3d": ({"prompt": "string", "seed": "int"}, {"model3d": "model3d"}),
    "upscale": ({"image": "image"}, {"image": "image"}),
    "transcode": ({"video": "video"}, {"video": "video"}),
    "output": ({"image": "image", "audio": "audio", "video": "video", "model3d": "model3d"}, {}),
}

# Minimal ComfyUI class mapping; everything else is reported, never guessed.
COMFY_MAP = {
    "CLIPTextEncode": "prompt",
    "Seed": "seed",
    "KSampler": "generate_image",
    "SaveImage": "output",
    "SaveAudio": "output",
    "VHS_VideoCombine": "transcode",
}


def validate(graph: dict) -> tuple[bool, list[str], list[dict]]:
    """Return (ok, errors, topo_order)."""
    errors: list[str] = []
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    by_id = {n.get("id"): n for n in nodes if isinstance(n, dict) and n.get("id")}
    if len(by_id) != len(nodes):
        errors.append("duplicate or missing node ids")
    for n in nodes:
        t = n.get("type")
        if t not in NODE_TYPES:
            errors.append(f"unknown node type '{t}' (node {n.get('id')})")
    indeg = {nid: 0 for nid in by_id}
    adj: dict[str, list[str]] = {nid: [] for nid in by_id}
    for e in edges:
        f, t, p = e.get("from"), e.get("to"), e.get("port")
        if f not in by_id or t not in by_id:
            errors.append(f"edge references unknown node: {e}")
            continue
        ft = by_id[f].get("type")
        tt = by_id[t].get("type")
        if ft in NODE_TYPES and tt in NODE_TYPES:
            outs = NODE_TYPES[ft][1]
            ins = NODE_TYPES[tt][0]
            if p not in outs:
                errors.append(f"node {f} has no output port '{p}'")
            elif p not in ins:
                errors.append(f"port type mismatch: '{p}' into node {t} ({tt} has no such input)")
        indeg[t] += 1
        adj[f].append(t)
    # Kahn's algorithm for cycle detection
    queue = sorted([n for n, d in indeg.items() if d == 0])
    order = []
    while queue:
        n = queue.pop(0)
        order.append(n)
        for m in adj[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) != len(by_id):
        errors.append("cycle detected in workflow graph")
    topo = [by_id[n] for n in order]
    return (len(errors) == 0, errors, topo)


def import_comfy(payload: dict) -> tuple[list[dict], list[dict], list[str]]:
    """Map ComfyUI prompt JSON to nodes/edges; unsupported classes are reported."""
    nodes, edges, unsupported = [], [], []
    raw = payload if isinstance(payload, dict) else {}
    for nid, nd in raw.items():
        cls = nd.get("class_type", "?")
        mapped = COMFY_MAP.get(cls)
        if mapped is None:
            unsupported.append(f"{nid}:{cls}")
            continue
        nodes.append({"id": f"n{nid}", "type": mapped, "params": nd.get("inputs", {})})
    return nodes, edges, sorted(set(unsupported))
