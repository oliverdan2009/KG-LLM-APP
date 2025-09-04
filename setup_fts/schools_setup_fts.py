import sqlite3

DB_PATH = os.getenv("DB_PATH", os.path.join("docs", "sqlite", "Carton_Caps_Data.sqlite"))

sql = """
PRAGMA foreign_keys=ON;
CREATE VIRTUAL TABLE IF NOT EXISTS schools_fts
USING fts5(name, address, content='Schools', content_rowid='id', tokenize='porter');

INSERT INTO schools_fts(rowid, name, address)
SELECT id, name, address FROM Schools
WHERE id NOT IN (SELECT rowid FROM schools_fts);

CREATE TRIGGER IF NOT EXISTS schools_ai AFTER INSERT ON Schools BEGIN
  INSERT INTO schools_fts(rowid, name, address)
  VALUES (new.id, new.name, new.address);
END;

CREATE TRIGGER IF NOT EXISTS schools_ad AFTER DELETE ON Schools BEGIN
  DELETE FROM schools_fts WHERE rowid = old.id;
END;

CREATE TRIGGER IF NOT EXISTS schools_au AFTER UPDATE ON Schools BEGIN
  UPDATE schools_fts SET name=new.name, address=new.address WHERE rowid=new.id;
END;
"""

with sqlite3.connect(DB_PATH) as cx:
    cx.executescript(sql)
