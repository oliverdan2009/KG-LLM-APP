import os, re
from typing import Dict, Any, List
import networkx as nx
import pickle
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

KG_DIR = os.getenv("KG_DIR", "kg_data")
GRAPH_PATH = os.path.join(KG_DIR, "graph.gpickle")

_G = None
def _ensure_graph():
    global _G
    if _G is None:
        if not os.path.exists(GRAPH_PATH):
            raise FileNotFoundError(f"Knowledge graph not found. Run {os.path.join('scripts', 'ingest_kg_from_pdfs.py')} first.")
        with open(GRAPH_PATH, 'rb') as f:
            _G = pickle.load(f)
    return _G

def _seed_nodes(G, query: str) -> List[Any]:
    tokens = set(re.findall(r"[A-Za-z0-9_]+", query.lower()))
    seeds = []
    for n, attrs in G.nodes(data=True):
        label = str(attrs.get("label","")).lower()
        if any(tok in label for tok in tokens):
            seeds.append(n)
    return seeds[:20] or list(G.nodes())[:5]

def kg_query(question: str, depth: int = 2, max_triples: int = 40) -> Dict[str, Any]:
    G = _ensure_graph()
    seeds = _seed_nodes(G, question)
    visited_edges = []
    visited_nodes = set(seeds)

    frontier = list(seeds)
    for _ in range(depth):
        next_frontier = []
        for n in frontier:
            for _, v, _, data in G.out_edges(n, keys=True, data=True):
                visited_edges.append((n, v, data))
                visited_nodes.add(v)
                next_frontier.append(v)
                if len(visited_edges) >= max_triples: break
            for u, _, _, data in G.in_edges(n, keys=True, data=True):
                visited_edges.append((u, n, data))
                visited_nodes.add(u)
                next_frontier.append(u)
                if len(visited_edges) >= max_triples: break
            if len(visited_edges) >= max_triples: break
        frontier = next_frontier
        if len(visited_edges) >= max_triples: break

    ctx_lines = []
    for u, v, data in visited_edges[:max_triples]:
        su = G.nodes[u]; sv = G.nodes[v]
        pred = data.get("pred","")
        src = data.get("source",""); page = data.get("page","")
        ctx_lines.append(f"{su.get('type')}:{su.get('label')} --{pred}--> {sv.get('type')}:{sv.get('label')} (source={src} p.{page})")

    return {"context_triples": ctx_lines, "question": question}

    
