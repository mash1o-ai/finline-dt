"""Read labelled fields from a bounded statement in a separate process."""
import io
import json
import re
import sys

LABELS = {
    "Balance": r"(?:outstanding(?: balance| principal)?|balance|principal outstanding)",
    "EMI": r"(?:emi|monthly instalment)",
    "Principal": r"(?:original principal|principal|loan amount)",
    "Interest rate": r"(?:annual )?(?:interest rate|rate of interest)",
    "Tenure": r"(?:remaining )?tenure",
    "Statement date": r"(?:statement date|as of)",
}


def extract(data):
    if data.startswith(b"%PDF-"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 30:
            raise ValueError()
        pages = [page.extract_text() for page in reader.pages]
    else:
        pages = data.decode("utf-8-sig").split("\f")
        if any(ord(c) < 32 and c not in "\r\n\t\f" for c in data.decode("utf-8-sig")):
            raise ValueError()
    if len(pages) > 30 or not any(p.strip() for p in pages):
        raise ValueError()
    fields = []
    for number, page in enumerate(pages, 1):
        for line in page.splitlines():
            for label, pattern in LABELS.items():
                match = re.fullmatch(pattern + r"\s*[:=]?\s*(.{1,64})", line.strip(), re.I)
                if not match:
                    continue
                value = match[1].strip()
                if label in ("Balance", "EMI", "Principal"):
                    valid = re.fullmatch(r"(?:INR|₹|Rs\.?)?\s*(?:\d+|\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3})(\.\d{1,2})?", value, re.I)
                elif label == "Statement date":
                    valid = re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
                elif label == "Tenure":
                    valid = re.fullmatch(r"\d+\s*(?:months?|years?)", value, re.I)
                else:
                    valid = re.fullmatch(r"\d+(?:\.\d+)?\s*%", value)
                if valid and len(fields) < 100:
                    fields.append(dict(label=label, value=value, page=number, source=line.strip()[:120]))
                break
    return fields


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
    print(json.dumps(extract(sys.stdin.buffer.read())))
