import sqlite3,csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'data/banking_database'
def export():
 with sqlite3.connect(ROOT/'tunance.sqlite3') as c:
  counts={}; (ROOT/'exports').mkdir(exist_ok=True)
  for (table,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
   q=c.execute('SELECT * FROM '+table); rows=q.fetchall(); counts[table]=len(rows)
   with (ROOT/'exports'/f'{table}.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f); w.writerow([x[0] for x in q.description]); w.writerows(rows)
  (ROOT/'counts.json').write_text(json.dumps(counts,indent=2),encoding='utf-8')
if __name__=='__main__': export()
