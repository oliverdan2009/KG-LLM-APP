"""
Knowledge Graph Builder Module

This module extracts information from PDF documents to build a knowledge graph
about products, schools, badges, and referral policies.

It uses rule-based extraction and optional LLM-based extraction to identify entities
and relationships, then constructs a NetworkX graph representing the knowledge.

Author: Daniel Oliver
Date: 09-02-2025
"""

import os, json, uuid, re
from typing import List, Dict, Any
from dataclasses import dataclass
from pypdf import PdfReader
import networkx as nx
import networkx as nx
from dotenv import load_dotenv
from openai import OpenAI
import pickle

load_dotenv()
client = OpenAI()

@dataclass
class Triple:
    subj: str
    subj_type: str
    pred: str
    obj: str
    obj_type: str
    props: Dict[str, Any]

def read_pdf_chunks(path: str, max_chars: int = 1200, overlap: int = 150):
    reader = PdfReader(path)
    for i, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + max_chars)
            yield {
                "file": os.path.basename(path),
                "page": i + 1,
                "chunk_id": f"{os.path.basename(path)}:p{i+1}:{start}-{end}",
                "text": text[start:end],
            }
            if end == len(text): break
            start = end - overlap

def rule_based_extract(chunk) -> List[Triple]:
    text = chunk["text"]
    triples: List[Triple] = []

    # Example: "Honey Oat Crunch - $5.49" or “… at $5.49”
    for name, price in re.findall(r"([A-Z][A-Za-z0-9 '&-]{2,})\s*[-–—:]?\s*\$(\d+(?:\.\d{1,2})?)", text):
        triples.append(Triple(name.strip(), "PRODUCT", "HAS_PRICE", price, "NUMBER", {"confidence": 0.5}))

    # Example: "… gives 12% back", "giveback 10%"
    for name, rate in re.findall(r"([A-Z][A-Za-z0-9 '&-]{2,}).{0,60}?(?:giveback|gives? back|contribute[s]?)\s*(\d{1,2}(?:\.\d+)?)\s?%", text, flags=re.IGNORECASE):
        triples.append(Triple(name.strip(), "PRODUCT", "HAS_GIVEBACK", rate, "PERCENT", {"confidence": 0.5}))

    # Dietary / badges
    for badge in ["nut free","nut-free","gluten free","gluten-free","organic","low sugar","low-sugar"]:
        if re.search(badge, text, flags=re.IGNORECASE):
            triples.append(Triple(badge.replace(" ","_"), "BADGE", "MENTIONS", "dietary", "CONCEPT", {"confidence": 0.4}))

    # Referral policy
    if re.search(r"\breferral\b", text, flags=re.IGNORECASE):
        snippet = text[:1000]
        triples.append(Triple("ReferralPolicy", "CONCEPT", "REFERRAL_RULE", snippet, "TEXT", {"confidence": 0.4}))

    # Schools
    for (school_name, _) in re.findall(r"([A-Z][A-Za-z]+\s+(Elementary|Middle|High|School))", text):
        triples.append(Triple(school_name, "SCHOOL", "MENTIONS", "school", "CONCEPT", {"confidence": 0.3}))

    # attach provenance
    for t in triples:
        t.props.update({"source": chunk["file"], "page": chunk["page"], "chunk_id": chunk["chunk_id"]})
    return triples

def llm_extract(chunk) -> List[Triple]:
    prompt = f"""Extract knowledge triples from the following text about products, schools, and referrals.
Return a JSON array of objects with fields: subj, subj_type (PRODUCT|SCHOOL|BADGE|CONCEPT), pred,
obj, obj_type (NUMBER|PERCENT|BADGE|SCHOOL|TEXT|CONCEPT|PRODUCT), confidence (0..1).
Text:
\"\"\"{chunk['text']}\"\"\""""
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.1,
            messages=[
                {"role":"system","content":"You convert text into clean JSON triples about products, prices, giveback rates, badges, schools, and referral rules."},
                {"role":"user","content": prompt}
            ]
        )
        txt = resp.choices[0].message.content
        arr = json.loads(txt)
        triples = []
        for it in arr:
            triples.append(Triple(
                it.get("subj","").strip(), it.get("subj_type","CONCEPT"),
                it.get("pred","").strip(), it.get("obj","").strip(), it.get("obj_type","TEXT"),
                {"confidence": float(it.get("confidence", 0.6)), "source": chunk["file"], "page": chunk["page"], "chunk_id": chunk["chunk_id"]}
            ))
        return triples
    except Exception:
        # fallback to regex heuristics
        return rule_based_extract(chunk)

def build_graph_from_pdfs(pdf_dir: str, out_dir: str = "kg_data", use_llm: bool = True) -> str:
    os.makedirs(out_dir, exist_ok=True)
    G = nx.MultiDiGraph()
    nodes = {}
    edges = []

    for root, _, files in os.walk(pdf_dir):
        for fn in files:
            if not fn.lower().endswith(".pdf"): 
                continue
            path = os.path.join(root, fn)
            for chunk in read_pdf_chunks(path):
                triples = llm_extract(chunk) if use_llm else rule_based_extract(chunk)
                for t in triples:
                    sid = (t.subj_type, t.subj)
                    oid = (t.obj_type, t.obj)
                    if sid not in nodes:
                        nodes[sid] = {"label": t.subj, "type": t.subj_type}
                        G.add_node(sid, **nodes[sid])
                    if oid not in nodes:
                        nodes[oid] = {"label": t.obj, "type": t.obj_type}
                        G.add_node(oid, **nodes[oid])
                    eprops = {"pred": t.pred, **t.props}
                    G.add_edge(sid, oid, **eprops)
                    edges.append({"subj_type": t.subj_type, "subj": t.subj, "pred": t.pred, "obj_type": t.obj_type, "obj": t.obj, **t.props})

    nodes_path = os.path.join(out_dir, "nodes.jsonl")
    edges_path = os.path.join(out_dir, "edges.jsonl")
    nx_path = os.path.join(out_dir, "graph.gpickle")

    with open(nodes_path, "w", encoding="utf-8") as nf:
        for (ntype, nlabel), attrs in nodes.items():
            nf.write(json.dumps({"type": ntype, "label": nlabel, **attrs}) + "\n")
    with open(edges_path, "w", encoding="utf-8") as ef:
        for e in edges:
            ef.write(json.dumps(e) + "\n")
    with open(nx_path, 'wb') as f:
        pickle.dump(G, f, pickle.HIGHEST_PROTOCOL)
    return nx_path
