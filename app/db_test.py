import os
import mysql.connector

# Reuse the login saved in ~/.my.cnf, so there's no password in the code
conn = mysql.connector.connect(
    option_files=os.path.expanduser("~/.my.cnf")
)
cur = conn.cursor()

cur.execute("SELECT COUNT(*) FROM orders")
(count,) = cur.fetchone()
print(f"Connected! There are {count} orders.")

cur.close()
conn.close()