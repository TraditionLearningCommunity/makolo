"""Static route map, supporting evidence only; route presence not a completed need."""
import ast,csv
from pathlib import Path
from collections import Counter
root=Path('/workspace/shared/makolo-qual/repo')
D=Path(__file__).resolve().parent
def parse(path):
    tree=ast.parse(path.read_text())
    for n in ast.walk(tree):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('path','re_path') and n.args and isinstance(n.args[0],ast.Constant):
            val=ast.unparse(n.args[1]) if len(n.args)>1 else ''
            name=next((k.value.value for k in n.keywords if k.arg=='name' and isinstance(k.value,ast.Constant)),None)
            yield n.lineno,n.args[0].value,val,name
rows=[]
for lin,prefix,target,name in parse(root/'config/urls.py'):
    if str(prefix).startswith('api/') or prefix=='admin/':continue
    if target.startswith('include('):
        module=target.split("'")[1] if "'" in target else ''
        p=root/(module.replace('.','/')+'.py')
        if p.is_file():
            for num,relative,view,route in parse(p):
                rows.append([str(prefix)+str(relative),module,str(p.relative_to(root)),num,view,route,'route only; recursive include expansion not attempted'])
        else:rows.append([prefix,module,'config/urls.py',lin,target,name,'third-party or unresolved local path'])
    else:rows.append([prefix,'','config/urls.py',lin,target,name,'root special'])
with open(D/'routes-web.csv','w') as fh:
    w=csv.writer(fh);w.writerow(['route','module','source','line','view','name','evidence']);w.writerows(rows)
print(len(rows),'route declarations (1 layer include)')
