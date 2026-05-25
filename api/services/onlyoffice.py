from pathlib import Path
import uuid
import json
import urllib.request
import xml.etree.ElementTree as ET

from api.config import ONLYOFFICE_URL


class OnlyOfficeConverter:

    async def convert_to_pdf(
        self,
        file_url: str,
        file_name: str,
    ) -> bytes:

        file_extension = (
            Path(file_name)
            .suffix
            .replace(".", "")
        )

        conversion_key = str(uuid.uuid4())

        

        payload = {
            "async": False,
            "filetype": file_extension,
            "key": conversion_key,
            "outputtype": "pdf",
            "title": file_name,
            "url": file_url,
            "documentType": "word"
        }

        req = urllib.request.Request(
            f"{ONLYOFFICE_URL}/ConvertService.ashx",
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json"
            }
        )

        response = urllib.request.urlopen(req)

        response_text = response.read().decode()

        print("ONLYOFFICE BODY:")
        print(response_text)

        root = ET.fromstring(response_text)

        end_convert = (
            root.findtext("EndConvert") == "True"
        )

        if not end_convert:

            error_code = root.findtext("Error")

            raise RuntimeError(
                f"OnlyOffice conversion failed with error: {error_code}"
            )

        pdf_url = root.findtext("FileUrl")

        pdf_response = urllib.request.urlopen(pdf_url)

        return pdf_response.read()