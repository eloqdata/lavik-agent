from pathlib import Path as P
import csv,statistics as st,sys
results=[]
for f in sorted(P('results').glob('scan'+sys.argv[1]+'-*.csv')):
 rows=list(csv.DictReader(f.open()))
 assert len(rows)==4 and all(int(r['get_ops'])==0 and int(r['ops'])==int(r['set_ops'])>0 for r in rows)
 results.append((int(rows[0]['threads']),*[st.median(float(r[k]) for r in rows[1:]) for k in ['ops_s','write_p99_us']]))
assert len(results)>1
top=max(x[1] for x in results)
print(min([x for x in results if x[1]>=.98*top],key=lambda x:x[2])[0])
