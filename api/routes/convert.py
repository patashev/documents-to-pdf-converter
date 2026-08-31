from pathlib import Path
import uuid

import aiofiles

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
)
from fastapi.responses import Response

from api.services.onlyoffice import OnlyOfficeConverter
from api.config import UPLOAD_DIR, OUTPUT_DIR

from openpyxl import load_workbook
from docx import Document
from docx.shared import Inches
from docx.shared import Pt
from urllib.parse import quote


router = APIRouter()
converter = OnlyOfficeConverter()

def normalize_docx_file(path):

    doc = Document(path)

    for paragraph in doc.paragraphs:
        paragraph.paragraph_format.space_after = Pt(10)

    for section in doc.sections:

        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)

        section.left_margin = Inches(0.5)
        section.right_margin = Inches(0.5)

    doc.save(path)


def normalize_excel_file(path):

    wb = load_workbook(path)

    for ws in wb.worksheets:

        max_row = ws.max_row
        max_col = ws.max_column

        ws.page_setup.orientation = "landscape"

        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0

        ws.sheet_properties.pageSetUpPr.fitToPage = True

        ws.print_options.horizontalCentered = True

        last_col_letter = ws.cell(
            row=1,
            column=max_col
        ).column_letter

        ws.print_area = (
            f"A1:{last_col_letter}{max_row}"
        )

    wb.save(path)


@router.post("/office")
@router.post("/forms/libreoffice/convert")
# async def convert_file(
#     file: UploadFile = File(...)
# ):
async def convert_file(
    file: UploadFile = File(..., alias="files")
):

    allowed_extensions = {
        "docx",
        "doc",
        "xlsx",
        "xls",
        "pptx",
        "ppt",
        "odt",
        "ods",
        "odp",
        "rtf",
        "txt",
        "csv",
    }

    extension = (
        Path(file.filename)
        .suffix
        .replace(".", "")
        .lower()
    )

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: .{extension}"
        )

    print("FILENAME:", file.filename)
    print("CONTENT TYPE:", file.content_type)

    file_id = str(uuid.uuid4())

    input_path = UPLOAD_DIR / f"{file_id}_{file.filename}"

    async with aiofiles.open(input_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            await f.write(chunk)

    normalized_path = input_path

    if extension == "xlsx":
        normalize_excel_file(input_path)

    elif extension == "docx":
        normalize_docx_file(input_path)

    encoded_name = quote(normalized_path.name)

    file_url = (
        f"http://127.0.0.1/files/uploads/"
        f"{encoded_name}"
    )
    print("FILE URL:", file_url)

    try:
        pdf_bytes = await converter.convert_to_pdf(
            file_url=file_url,
            file_name=file.filename,
        )
    except Exception as e:
        import traceback

        print("CONVERSION ERROR:")
        print(str(e))
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    output_filename = f"{Path(file.filename).stem}.pdf"

    output_path = OUTPUT_DIR / output_filename

    async with aiofiles.open(output_path, "wb") as f:
        await f.write(pdf_bytes)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                f'attachment; filename="{output_filename}"'
        },
    )
