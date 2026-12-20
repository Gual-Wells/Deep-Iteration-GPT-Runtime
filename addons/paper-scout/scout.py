"""Paper Scout, an offline, source-bound index. Only the explicit add command writes records."""
import argparse,collections,json,os,re,sys,unicodedata
from pathlib import Path
KEY=re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{1,79}\Z')
def norm(t):
 return ''.join(re.findall(r'[0-9a-z\u3400-\u9fff]+',unicodedata.normalize('NFKC',t).lower()))
def validate(r,kind=None):
 for k in ('id','kind','title','source','claim','status'):
  if not isinstance(r.get(k),str) or not r[k].strip():raise ValueError('missing '+k)
 if not KEY.fullmatch(r['id']) or r['kind']not in ('cause','fruit') or (kind and r['kind']!=kind):raise ValueError('invalid id or kind: '+r['id'])
 for k in ('tags','links'):
  if not isinstance(r.get(k,[]),list) or not all(isinstance(v,str) and v for v in r.get(k,[])):raise ValueError(k)
 if not isinstance(r.get('priority',False),bool):raise ValueError('priority')
 for k in ('scope','reuse','date'):
  if not isinstance(r.get(k,''),str):raise ValueError(k)
 if r['kind']=='fruit' and not r.get('scope'):raise ValueError('supply the scope of this observation')
def path(d,name):
 import stat
 d=d.absolute()
 p=d/name
 for f in [*reversed(d.parents),d,p]:
  try:s=os.lstat(f)
  except FileNotFoundError:break
  if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&1024:raise ValueError('redirected path')
 return p
def read(d):
 rows={}
 for kind in ['cause','fruit','updates']:
  p=path(d,kind+'.jsonl')
  if not p.exists()and kind=='updates':continue
  with p.open(encoding='utf-8-sig')as f:
   for i,line in enumerate(f,1):
    if not line.strip():continue
    x=json.loads(line);validate(x,kind if kind!='updates'else None)
    if x['id'] in rows:raise ValueError('duplicate '+x['id'])
    rows[x['id']]=x
 edges=collections.defaultdict(set)
 for k,r in rows.items():
  for link in r.get('links',[]):
   if link not in rows or link==k:raise ValueError('invalid link '+k+' -> '+link)
   edges[k].add(link);edges[link].add(k)
 return rows,edges
def search(d,terms,limit=5):
 rows,edges=read(d);orig=norm(' '.join(terms))
 if not orig:raise ValueError('specify a question or an ID')
 alias=path(d,'aliases.json');groups=json.loads(alias.read_bytes())if alias.is_file()else []
 phrases=[set(norm(w)for w in grp)for grp in groups if any(norm(w) in orig for w in grp)]
 direct=set(norm(w)for term in terms for w in term.split() if norm(w))
 tokens=set(re.findall('[a-z0-9]{2,}',orig))
 tokens.update(re.findall(r'(?=([\u3400-\u9fff]{2}))',orig))
 scores={}
 for k,r in rows.items():
  head=norm(r['title']+' '+' '.join(r.get('tags',[])))
  body=norm(' '.join([r.get(c,'')for c in ('claim','scope','reuse')]))
  score=(300 if norm(k)==orig else 0)+sum(28 if w in head else 8 if w in body else 0 for w in direct)
  for group in phrases: score+=13 if any(w in head for w in group)else 4 if any(w in body for w in group)else 0
  score+=sum(2 if w in head else .45 if w in body else 0 for w in tokens)
  if score>0:scores[k]=score*(1.25 if r.get('priority') else 1)
 boosted=dict(scores)
 for k,n in scores.items():
  for target in edges[k]:boosted[target]=max(boosted.get(target,0),min(42,n*.68))
 res=[]
 for role in ('fruit','cause'):
  hits=sorted((k for k in boosted if rows[k]['kind']==role),key=lambda k:(-boosted[k],k))
  for k in hits[:limit]:res.append(dict(rows[k],related=sorted(edges[k])))
 return res
def add(d,r):
 lock=path(d,'.write-lock')
 with lock.open('x')as f:
  try:_append(d,r)
  finally:
   f.close()
   lock.unlink()
def _append(d,r):
 import datetime
 rows,edges=read(d);validate(r)
 if r['id'] in rows or any(k not in rows for k in r.get('links',[])):raise ValueError('duplicate ID or missing reference')
 r.setdefault('date',datetime.date.today().isoformat())
 p=path(d,'updates.jsonl')
 old=p.read_bytes()if p.exists()else b''
 tmp=path(d,'.pending')
 with tmp.open('xb')as f:
  f.write(old+(b'\n' if old and not old.endswith(b'\n')else b'')+(json.dumps(r,ensure_ascii=False)+'\n').encode('utf8'))
  f.flush();os.fsync(f.fileno())
 os.replace(tmp,p)
def main(d=None,argv=None):
 p=argparse.ArgumentParser()
 if d is None:p.add_argument('--db',type=Path,required=True)
 p.add_argument('mode',choices=['recall','show','add','check'])
 p.add_argument('terms',nargs='*');p.add_argument('-n',type=int,default=4);p.add_argument('--json',action='store_true')
 a=p.parse_args(argv);d=d or a.db
 if a.mode=='add':
  r=json.load(sys.stdin);add(d,r);print(r['id']);return
 if a.mode=='check':
  rows,e=read(d);print(dict(collections.Counter(x['kind']for x in rows.values())),sum(map(len,e.values()))//2,'links');return
 if a.mode=='show':
  m,e=read(d);rr=[dict(m[k],related=sorted(e[k]))for k in a.terms]
 else:rr=search(d,a.terms,a.n)
 if a.json:print(json.dumps(rr,ensure_ascii=False,indent=1));return
 if not rr:print('本地未命中。请更换术语并检查论文与原实现。')
 for r in rr:
  print('\n'+('因'if r['kind']=='cause'else '果')+' · '+r['id']+' · '+r['title']+'　'+r['status'])
  print(r['claim'])
  if r.get('scope'):print('边界　'+r['scope'])
  if r.get('reuse'):print('再用　'+r['reuse'])
  print('来源　'+r['source'])
  if r.get('related'):print('关联　'+' '.join(r['related']))
if __name__=='__main__':main()
