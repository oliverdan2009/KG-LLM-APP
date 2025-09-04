#tools.py
from typing import Dict, List, Any, Optional
import os, json, logging, sqlite3

logger = logging.getLogger(__name__)

#DB helpers
def db():
    DB_PATH = os.getenv("DB_PATH", os.path.join("docs", "sqlite", "Carton_Caps_Data.sqlite"))
    cx = sqlite3.connect(DB_PATH)
    cx.row_factory = sqlite3.Row
    return cx


def fts_product_search(q: str, price_max: Optional[float], limit: int = 8) -> List[Dict[str, Any]]:
    """
    Full-text search across Products (name, description) using FTS5 with bm25 ranking.
    Requires a virtual table `products_fts` synced with `Products` and triggers set up.
    """
    print(f"Searching for: {q} with price_max: {price_max} and limit: {limit}")
    sql = """
        SELECT
            f.rowid,
            bm25(products_fts) AS score,
            f.name,
            f.description,
            p.price
        FROM products_fts AS f
        JOIN Products AS p ON p.id = f.rowid
        WHERE products_fts MATCH ?
        {price_clause}
        ORDER BY score
        LIMIT ?;
    """
    price_clause = "AND p.price <= ?" if price_max is not None else ""
    sql = sql.format(price_clause=price_clause)

    with db() as cx:
        try:
            # Check if the tables exist
            if price_max is not None:
                print(f"Executing query with price_max: {sql}")
                rows = cx.execute(sql, (q, price_max, limit)).fetchall()
            else:
                print(f"Executing query without price_max: {sql}")
                rows = cx.execute(sql, (q, limit)).fetchall()
            print(f"Query returned {len(rows)} rows")
        except sqlite3.OperationalError as e:
            raise RuntimeError(
                f"FTS query failed: {e}. Ensure products_fts exists and is synced with Products."
            )
    return [dict(r) for r in rows]

def fts_school_search(q: str == "", limit: int = 8):
    """
    Full-text search over school names/addresses.
    """
    q = q.lower().strip()
    if q == "" or q == "school":
        print('Executing default school query')
        sql = """
        SELECT s.rowid, s.name, s.address, sc.created_at
        FROM schools_fts as s
        JOIN Schools sc ON sc.id = s.rowid
        ORDER BY sc.created_at DESC
        LIMIT ?
        """
        
        with db() as cx:
            rows = cx.execute(sql, (limit,)).fetchall()
            print(f"Default query returned {len(rows)} rows")
    else:
        sql = """
        SELECT s.rowid, s.name, s.address, sc.created_at, bm25(schools_fts) AS score
        FROM schools_fts as s
        JOIN Schools sc ON sc.id = s.rowid
        WHERE schools_fts MATCH ?
        ORDER BY score ASC
        LIMIT ?
        """
        
        with db() as cx:
            rows = cx.execute(sql, (q, limit)).fetchall()
            print(f"Search query for '{q}' returned {len(rows)} rows")
    
    return [dict(r) for r in rows]

def price_search(price_max =1000, limit = 8):
    sql = """
        SELECT
            f.rowid,
            f.name,
            f.description,
            p.price
        FROM products_fts AS f
        JOIN Products AS p ON p.id = f.rowid
        {price_clause}
        LIMIT ?;
    """
    price_clause = "AND p.price <= ?" if price_max is not None else ""
    sql = sql.format(price_clause=price_clause)

    with db() as cx:
        try:
            if price_max is not None:
                print(f"Executing query with price_max: {sql}")
                rows = cx.execute(sql, (price_max, limit)).fetchall()
            print(f"Query returned {len(rows)} rows")
        except sqlite3.OperationalError as e:
            raise RuntimeError(
                f"FTS query failed: {e}. Ensure products_fts exists and is synced with Products."
            )
    return [dict(r) for r in rows]

def call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    logger.info(f"Tool call received - name: {name}, arguments: {json.dumps(arguments)}")
    if name == "fts_product_search":
        results = fts_product_search(
            arguments.get("query", ""),
            arguments.get("price_max"),
            arguments.get("limit", 8),
        )
        logger.info(f"fts_product_search found {len(results)} results")
        return {
            "items": results
        }
    elif name == "price_search":
        results = price_search(int(arguments.get("price_max")))
        logger.info(f"price_search found item: {bool(results)}")
        return {"item": results}
    elif name == "fts_school_search":
        results = fts_school_search(arguments.get("query", ""), arguments.get("limit", 8))
        logger.info(f"fts_school_search found {len(results)} results")
        return {"items": results}
    raise ValueError(f"Unknown tool: {name}")

# Tools list of dictionaries
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "fts_product_search",
            "description": "Full-text search across product names/descriptions, optionally filter by max price (USD).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search phrase, e.g., 'gluten free snacks for kids'"},
                    "price_max": {"type": "number", "description": "Max price in USD", "nullable": True},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "price_search",
            "description": "Searches products by price and returns products below a \
                            given price. Use this for allergy-related queries by setting \
                            a high max_price and then filtering results that don't contain \
                            allergens.",
            "parameters": {
                "type": "object",
                "properties": {
                    "price_max": {"type": "number", "description": "Max price in USD. For \
                    allergy filtering, use a high value like 100.", "nullable": True},
                },
                "required": ["price_max"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fts_school_search",
            "description": "Full-text search across school names and addresses.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search phrase, e.g., 'Cedar Grove Elementary'"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8}
                },
                "required": ["query"]
            }
        }
    }
]