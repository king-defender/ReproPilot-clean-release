"""UTF-8 Markdown or CSV product source per trusted project."""
import csv
import re
from pathlib import Path

def source_name(folder: Path):
    files=[name for name in ('product.md','product.csv') if (folder/name).is_file()]
    docs=folder/'documents'
    if docs.exists() or docs.is_symlink():
        if files or docs.is_symlink() or not docs.is_dir():
            raise ValueError('Use documents/ alone or one product file')
        paths=sorted(docs.iterdir())
        if not paths or any(p.is_symlink() or not p.is_file() or p.suffix not in ('.md','.csv') for p in paths):
            raise ValueError('Expected flat documents/ with Markdown or CSV files')
        return 'documents'
    if len(files)!=1:
        raise ValueError('Provide exactly one product.md or product.csv')
    return files[0]

def records(folder):
    """Yield physical line, module, original text, ID and rule. None marks a heading."""
    name=source_name(folder)
    if name!='documents':
        yield from read_file(folder,name)
        return
    for path in sorted((folder/name).iterdir()):
        relative=path.relative_to(folder).as_posix()
        for line,*fields in read_file(folder,relative):
            yield (f'{relative}:{line}',*fields)

def read_file(folder,name):
    if name.endswith('.csv'):
        with (folder/name).open(encoding='utf-8-sig',newline='') as stream:
            reader=csv.reader(stream,strict=True)
            try:
                if next(reader,None)!=['module','id','requirement']:
                    raise ValueError(f'Expected {name} header module,id,requirement')
                for row in reader:
                    if not row:
                        continue
                    if len(row)!=3 or any('\n' in x or '\r' in x for x in row):
                        raise ValueError(f'Expected three single-line fields at {name}:{reader.line_num}')
                    module,key,rule=row
                    yield reader.line_num,module.strip(),rule,key.strip(),rule.strip()
            except csv.Error as exc:
                raise ValueError(f'Invalid CSV at {name}:{reader.line_num}') from exc
        return
    module=''
    for line,original in enumerate((folder/name).read_text(encoding='utf-8-sig').splitlines(),1):
        s=original.strip()
        if not s:
            continue
        if m:=re.fullmatch(r'#{1,6}\s+(.+)',s):
            module=m[1].strip()
            yield line,module,original,'',None
            continue
        s=re.sub(r'^(?:[-*]|[0-9]+[.)])\s+','',s)
        key,rule='',s
        if re.match(r'^[A-Za-z0-9_-]+: ',s):
            key,_,rule=s.partition(': ')
        yield line,module,original,key.strip(),rule
