import sqlite3

DB_PATH = os.getenv("DB_PATH", os.path.join("docs", "sqlite", "Carton_Caps_Data.sqlite"))

sql = """
PRAGMA foreign_keys=ON;

-- 1) Create an FTS5 table mirroring product name + description
CREATE VIRTUAL TABLE IF NOT EXISTS products_fts
USING fts5(name, description, content='Products', content_rowid='id', tokenize='porter');

-- 2) Backfill existing products (skip rows already in index)
INSERT INTO products_fts(rowid, name, description)
SELECT id, name, description FROM Products
WHERE id NOT IN (SELECT rowid FROM products_fts);

-- 3) Keep FTS in sync with Products table
CREATE TRIGGER IF NOT EXISTS products_ai AFTER INSERT ON Products BEGIN
  INSERT INTO products_fts(rowid, name, description)
  VALUES (new.id, new.name, new.description);
END;

CREATE TRIGGER IF NOT EXISTS products_ad AFTER DELETE ON Products BEGIN
  DELETE FROM products_fts WHERE rowid = old.id;
END;

CREATE TRIGGER IF NOT EXISTS products_au AFTER UPDATE ON Products BEGIN
  UPDATE products_fts
  SET name=new.name, description=new.description
  WHERE rowid=new.id;
END;
"""

def setup():
    with sqlite3.connect(DB_PATH) as cx:
        cx.executescript(sql)
    print("Products FTS setup complete")

if __name__ == "__main__":
    setup()
