# this file reads Excel files and validates their contents by translate an Excel test export into validated rows
from typing import BinaryIO
from zipfile import ZipFile
# openpyxl reads excel workbook
from openpyxl import load_workbook

FIELDS = ("test_id", "scenario_id", "software_version", "configuration_id", "verdict")
VERDICTS = {"PASS", "FAIL", "ERROR", "NOT_EXECUTED"}
MAX_ROWS = 10000


class InvalidWorkbook(ValueError):
    """Input error that can be shown to an engineer."""


def parse_sheet(sheet) -> list[dict[str, str]]:
    # Ignore misleading Excel dimension metadata. Limit columns for small test exports
    sheet.reset_dimensions()
    rows = sheet.iter_rows(max_col=64)
    header = next(rows, ())
    names = [str(cell.value or "").strip().lower() for cell in header]
    invalid = [name for name in FIELDS if names.count(name) != 1]

    if invalid:
        raise InvalidWorkbook("Missing or repeated column(s): " + ", ".join(invalid))
    
    positions = {name: names.index(name) for name in FIELDS}
    results = []
    seen = set()
    for number, cells in enumerate(rows, start=2):

        if number > MAX_ROWS + 1:
            raise InvalidWorkbook(f"Maximum {MAX_ROWS} data rows per sheet.")
        if all(c.value is None for c in cells):
            continue

        row = {}

        for name, pos in positions.items():
            cell = cells[pos]
            value = "" if cell.value is None else str(cell.value).strip()

            if not value or len(value) > 160 or cell.data_type in ("e", "f"):
                raise InvalidWorkbook(f"Row {number}: {name} must be a plain value of 1–160 characters.")
            row[name] = value

        row["verdict"] = row["verdict"].upper()

        if row["verdict"] not in VERDICTS:
            raise InvalidWorkbook(f"Row {number}: expected PASS, FAIL, ERROR or NOT_EXECUTED.")
        
        if row["test_id"] in seen:
            raise InvalidWorkbook(f"Row {number}: duplicate test_id {row['test_id']}.")
        
        if results and row["software_version"] != results[0]["software_version"]:
            raise InvalidWorkbook(f"Row {number}: use one software_version per workbook.")
        
        seen.add(row["test_id"])
        results.append(row)
        
    if not results:
        raise InvalidWorkbook("The results sheet contains no tests.")
    return results


def read_results(stream: BinaryIO) -> list[dict[str, str]]:
    try:
        with ZipFile(stream) as archive:
            if sum(item.file_size for item in archive.infolist()) > 32 * 1024**2:
                raise InvalidWorkbook("The expanded workbook exceeds 32 MiB.")
        stream.seek(0)
        book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
        try:
            sheet = book["test_results"] if "test_results" in book.sheetnames else book.worksheets[0]
            return parse_sheet(sheet)
        finally:
            book.close()
    except InvalidWorkbook:
        raise
    except Exception as exc:
        raise InvalidWorkbook("Cannot read this workbook. Use an unencrypted .xlsx file.") from exc
