"""Inspecciona un PDF e imprime las primeras páginas (texto extraído).
Uso: .venv\Scripts\python tools\inspect_pdf.py data/<file.pdf>
"""
import sys
from pathlib import Path

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('data/2025.12.05_Tarifario-Web_PF.v1-1.pdf')
try:
    from PyPDF2 import PdfReader as R
except Exception:
    try:
        from pypdf import PdfReader as R
    except Exception:
        R = None

if R is None:
    print('No hay PyPDF2/pypdf disponible en el entorno')
    sys.exit(2)

if not path.exists():
    print('No existe', path)
    sys.exit(1)

reader = R(str(path))
pages = min(len(reader.pages), 6)
out = []
for i in range(pages):
    try:
        t = reader.pages[i].extract_text() or ''
    except Exception:
        t = ''
    out.append(f'--- PAGE {i+1} ---\n' + t[:3000])

print('\n'.join(out))
