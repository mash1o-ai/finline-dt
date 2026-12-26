"""Single PDF worker. Never put the password in a command, file or log."""
import io
import json
import subprocess
import sys

from pypdf import PdfReader, PdfWriter


def read():
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    password = json.loads(sys.stdin.buffer.readline())
    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read()))
    if reader.is_encrypted and not reader.decrypt(password):
        raise ValueError()
    if not 1 <= len(reader.pages) <= 5:
        raise ValueError()
    pages = []
    for page in reader.pages:
        try:
            text = page.extract_text().strip()
        except Exception:
            text = ""
        method = "PDF"
        if len(text) < 20:
            method = "OCR"
            try:
                pdf = PdfWriter()
                pdf.add_page(page)
                stream = io.BytesIO()
                pdf.write(stream)
                image = subprocess.check_output(["pdftoppm","-scale-to","1800","-singlefile","-"],
                                                input=stream.getvalue(),timeout=3)
                text = subprocess.check_output(["tesseract","stdin","stdout","-l","eng+hin"],
                                               input=image,timeout=7).decode().strip() or text
            except Exception:
                method = "Manual review"
        pages.append(dict(text=text[:8000],method=method,uncertain=method!="PDF" or len(text)>8000))
    print(json.dumps(pages))


if __name__ == "__main__":
    read()
