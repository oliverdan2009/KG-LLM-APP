# ingest_kg_from_pdfs.py
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import argparse
from kg_build import build_graph_from_pdfs

def main():
    ap = argparse.ArgumentParser(description="Ingest PDFs into a Knowledge Graph (NetworkX).")
    ap.add_argument("--pdf_dir", required=True, help="Folder containing PDFs")
    ap.add_argument("--out_dir", default="kg_data", help="Directory to write KG artifacts")
    ap.add_argument("--no_llm", action="store_true", help="Use rule-based extraction only (no OpenAI calls)")
    args = ap.parse_args()

    path = build_graph_from_pdfs(args.pdf_dir, out_dir=args.out_dir, use_llm=not args.no_llm)
    print(f"KG built at: {path}")

if __name__ == "__main__":
    main()
