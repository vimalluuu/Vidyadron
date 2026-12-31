import csv
from asyncio import to_thread
from io import BytesIO, StringIO
from zipfile import ZipFile

from fastapi import HTTPException, UploadFile
from openpyxl import load_workbook

MAX_BYTES = 2 * 1024 * 1024


def _excel(raw: bytes):
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 200 or sum(entry.file_size for entry in entries) > 16 * MAX_BYTES:
            raise ValueError("Workbook is too large")
    workbook = load_workbook(BytesIO(raw), read_only=True, keep_links=False)
    try:
        if len(workbook.worksheets) != 1:
            raise ValueError("Use one worksheet")
        sheet = workbook.worksheets[0]
        sheet.reset_dimensions()
        for row in sheet.iter_rows():
            if len(row) > 32 or any(cell.data_type in ("e", "f") for cell in row):
                raise ValueError("Use at most 32 columns and plain values without formulas or errors")
            yield [str(cell.value) if cell.value is not None else "" for cell in row]
    finally:
        workbook.close()


def _read(raw: bytes, excel: bool, fields: tuple[str, ...], limit: int):
    rows = []
    try:
        reader = _excel(raw) if excel else csv.reader(StringIO(raw.decode("utf-8-sig")), strict=True)
        header = [key.strip().lower() for key in next(reader, [])]
        if not set(fields).issubset(header) or len(set(header)) != len(header) or "" in header or len(header) > 32:
            raise HTTPException(422, f"Use unique column names including {', '.join(fields)}")
        for line, values in enumerate(reader, 2):
            if line > limit + 1:
                raise HTTPException(422, f"Upload at most {limit:,} rows at a time")
            if not any(values):
                continue
            if len(values) > len(header) or any("\x00" in value for value in values):
                raise HTTPException(422, f"Invalid cells on row {line}")
            rows.append((line, dict(zip(header, values))))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Use a UTF-8 CSV or a single-sheet XLSX with plain values, without formulas.") from exc
    if not rows:
        raise HTTPException(422, "No data rows")
    return rows


async def read_sheet(file: UploadFile, *fields: str, limit: int = 1000) -> list[tuple[int, dict]]:
    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "File exceeds 2 MB")
    return await to_thread(_read, raw, (file.filename or "").lower().endswith(".xlsx"), fields, limit)


async def rows_by_email(file: UploadFile, *fields: str) -> dict[str, dict]:
    rows = {}
    for line, row in await read_sheet(file, "email", *fields):
        email = row.get("email", "").strip().lower()
        if not email or email in rows:
            raise HTTPException(422, f"Missing or duplicate student on row {line}")
        rows[email] = row
    return rows
