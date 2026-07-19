from pathlib import Path
from io import BytesIO
from openpyxl import load_workbook
import xlrd

HEADERS = {'title','song','lagu','query','url','judul','music','track'}

def parse_excel(data: bytes, filename: str) -> list[str]:
    suffix = Path(filename).suffix.lower()
    if suffix == '.xlsx':
        sheet = load_workbook(BytesIO(data), read_only=True, data_only=True).active
        rows = [list(row) for row in sheet.iter_rows(values_only=True)]
    elif suffix == '.xls':
        book = xlrd.open_workbook(file_contents=data); sheet = book.sheet_by_index(0)
        rows = [sheet.row_values(i) for i in range(sheet.nrows)]
    else: raise ValueError('Format harus .xlsx atau .xls')
    if not rows: raise ValueError('Workbook kosong')
    headers = [str(v or '').strip().lower() for v in rows[0]]
    header_index = next((i for i, h in enumerate(headers) if h in HEADERS), None)
    index, start = (header_index, 1) if header_index is not None else (0, 0)
    values, seen = [], set()
    for row in rows[start:]:
        value = str(row[index] if index < len(row) and row[index] is not None else '').strip()
        if value and value.casefold() not in seen:
            seen.add(value.casefold()); values.append(value)
    if not values: raise ValueError('Tidak ada judul lagu atau URL yang dapat dibaca')
    return values
