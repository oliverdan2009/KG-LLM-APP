import sqlite3
import os

db_path = "docs/sqlite/Carton_Caps_Data.sqlite"

if not os.path.exists(db_path):
    print(f"Database file not found: {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row 
cursor = conn.cursor()

cursor.execute("""
    SELECT name FROM sqlite_master 
    WHERE type = 'table'
    ORDER BY name;
""")

tables = cursor.fetchall()

print("Tables found in the database:")
if tables:
    for table in tables:
        print(f"- {table[0]}")
else:
    print("No tables found in the database.")

print("\nProducts in the Products table:")
try:
    cursor.execute("""
        SELECT id, name, description, price 
        FROM Products
        ORDER BY name;
    """)
    
    products = cursor.fetchall()
    
    if products:
        for product in products:
            print(f"ID: {product['id']}")
            print(f"Name: {product['name'].strip()}")
            print(f"Description: {product['description'].strip()}")
            print(f"Price: ${product['price']:.2f}")
            print("-" * 50)
    else:
        print("No products found in the Products table.")
except sqlite3.OperationalError as e:
    print(f"Error accessing Products table: {e}")

conn.close()