"""
Script temporal para analizar el PDF de Banco Ciudad
"""
import PyPDF2
import re

pdf_path = "data/ciudad_tasas.pdf"

with open(pdf_path, 'rb') as f:
    reader = PyPDF2.PdfReader(f)
    print(f"Total páginas: {len(reader.pages)}")
    
    for i, page in enumerate(reader.pages[:3]):  # Primeras 3 páginas
        text = page.extract_text()
        print(f"\n{'='*60}")
        print(f"PÁGINA {i+1}")
        print('='*60)
        print(text[:1500])  # Primeros 1500 caracteres
