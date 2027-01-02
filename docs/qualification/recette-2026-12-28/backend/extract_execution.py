"""Compact evidence extraction from Django -v2 unittest output.
Run against local test logs; no user data or raw log bodies are emitted.
"""
import csv, re, pathlib, collections, json
base = pathlib.Path(__file__).parent
sha = "2683041703637dc749edd0ce3e0a8f563e3ad02f"
rows = []
for lot, name in [('B1','test-run.log'),('B2','test-run-p0.log')]:
    raw=(base/name).read_text()
    active=None
    statuses={}
    errors=collections.Counter()
    for line in raw.splitlines():
        m=re.search(r'(test_\S+) \(([^)]+)\)(?: \.\.\.\s*(.*))?$',line) if not line.startswith('  test_') else None
        if m and ".test_" in m[2]:
            active=m[2]
            state=(m[3] or '').strip()
            if state.startswith(('ok','FAIL','ERROR','skipped')):
                statuses[active]=state.split()[0]
                active=None
        elif active and line.strip().startswith(('ok','FAIL','ERROR','skipped')):
            statuses[active]=line.strip().split()[0]
            active=None
    for block in re.split(r'={70,}\n',raw)[1:]:
        if not block.startswith(("FAIL:","ERROR:")):continue
        line=block.splitlines()[0]
        m=re.match(r'(FAIL|ERROR): \S+ \(([^)]+)\)',line)
        if not m:continue
        outcome, key=m.groups()
        statuses[key]=outcome
        errors[key]+=1
    for test,status in sorted(statuses.items()):
        rows.append((sha,lot,test,status,errors[test]))
    print(lot,dict(collections.Counter(statuses.values())), "distinct="+str(len(statuses)))
    print(re.search(r'Ran \d+ tests? in [\d.]+s',raw)[0], re.search(r'FAILED \([^\n]+\)',raw)[0])
with (base/'BACKEND-TESTS.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['sha','lot','test','etat_methode','sous_echecs']);w.writerows(rows)
