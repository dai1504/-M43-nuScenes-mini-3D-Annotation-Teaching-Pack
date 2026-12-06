"""Apply the deck font to used cells in embedded chart workbooks."""

from __future__ import annotations

import io
import shutil
import sys
import tempfile
import zipfile
from copy import copy
from pathlib import Path

from openpyxl import load_workbook


def fix_workbook(payload: bytes, family: str) -> bytes:
    source = io.BytesIO(payload)
    workbook = load_workbook(source)
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.value is not None:
                    font = copy(cell.font)
                    font.name = family
                    cell.font = font
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def main() -> None:
    pptx = Path(sys.argv[1]).resolve()
    family = sys.argv[2] if len(sys.argv) > 2 else "Arial"
    with tempfile.TemporaryDirectory(prefix="m43-pptx-font-") as directory:
        candidate = Path(directory) / pptx.name
        with zipfile.ZipFile(pptx, "r") as source, zipfile.ZipFile(candidate, "w") as target:
            for item in source.infolist():
                payload = source.read(item.filename)
                if item.filename.startswith("ppt/") and "/embeddings/" in item.filename and item.filename.endswith(".xlsx"):
                    payload = fix_workbook(payload, family)
                target.writestr(item, payload)
        shutil.copyfile(candidate, pptx)


if __name__ == "__main__":
    main()
