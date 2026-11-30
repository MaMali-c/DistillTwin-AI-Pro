"""Package distributable sources, compiled UI and actual evidence (no local sessions)."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root=Path(__file__).resolve().parents[1]
target=root.parent/'distilltwin-phase1.zip'
excluded={'.venv','node_modules','.git','.pytest_cache','__pycache__','.pnpm-store','var'}
with ZipFile(target,'w',ZIP_DEFLATED) as archive:
    for file in sorted(root.rglob('*')):
        relative=file.relative_to(root)
        if not file.is_file() or any(part in excluded or part.endswith('.egg-info') for part in relative.parts):
            continue
        if file.suffix in {'.pyc','.tsbuildinfo'} or file.name=='.DS_Store':
            continue
        archive.write(file,Path(root.name)/relative)
with ZipFile(target) as archive:
    assert archive.testzip() is None
    assert root.name+'/frontend/dist/index.html' in archive.namelist()
print(target, target.stat().st_size, 'bytes')
