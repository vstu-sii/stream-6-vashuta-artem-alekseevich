"""Execute this lab's plain-Python notebook cells without Jupyter dependencies."""
import contextlib
import io
import json
import os
from pathlib import Path

root=Path(__file__).resolve().parents[1]
os.chdir(root)
path=root/'notebooks/lab1.ipynb'
notebook=json.loads(path.read_text(encoding='utf-8'))
namespace={'__name__':'__main__'}
count=0
for cell in notebook['cells']:
    if cell['cell_type']!='code': continue
    count+=1
    capture=io.StringIO()
    with contextlib.redirect_stdout(capture):
        exec(compile(''.join(cell['source']),str(path)+f':cell{count}','exec'),namespace)
    cell['execution_count']=count
    output=capture.getvalue()
    cell['outputs']=[{'output_type':'stream','name':'stdout','text':output.splitlines(keepends=True)}] if output else []
notebook['metadata']['execution_method']='scripts/run_lab1_notebook.py; sequential exec of plain Python cells; no Jupyter kernel, model, or network'
path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'Executed {count} notebook code cells on CPU: {path}')
