# Carton Caps AI Prototype

## Environment Setup
### Prerequisites
- Python 3.8 or higher
- pip (Python package installer)

### Installation
1. Clone the repository
  ```bash
  git clone https://github.com/oliverdan2009/KG-LLM-APP.git
  cd KG-LLM-APP
  ```
2. Create and activate a virtual environment (optional but recommended)
  ```bash
  python -m venv venv
  ```
3. Install dependencies
  ```bash
  pip install -r requirements.txt
  ```

### .env file
1. Provide an OpenAI API key in a .env file.
2. Include a path to database in the .env file as well.
3. There is an .env.example provided.

### Run Application
## Run LLM Application with Interactive UI
1. In a terminal, run:
  ```bash
  uvicorn main:app --reload --port 8000
  ```
2. Open http://localhost:8000/ and chat away!

## Run LLM Application in Terminal
1. In a terminal, run:
  ```bash
  uvicorn main:app --reload
  ```
2. In another terminal, here is an example query:
  ```bash
  curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"conversation_id":"t1","message":"Provide me with cereal snack options under $6"}'
  ```

### Setup-Data (In-Case Data is not provided processed already)
## Build Knowledge Graph from PDFs
The following will build a knowledge graph of provided PDF's and save them to the directory kg_data.
1. Place PDF's in docs/pdfs
2. Run the code: 
    ```bash
    python scripts/ingest_kg_from_pdfs.py --pdf_dir docs/pdfs --out_dir kg_data
    ```

## Build FTS5 (full-text search tool) for sqlite database tables
For this project, I added FTS5 only to the Products and Schools tables in the .sqlite database. FTS5 allos for easy text searches conducted by LLM across data.

1. In setup_fts directory, run each script respectively.
    ```bash
    python schools_setup_fts.py
    python setup_products_fts.py
    ```
