"""Read labelled fields from a bounded statement in a separate process."""
import csv
import io
import json
import re
import sys

LABELS = {
    "Bank": r"(?:issuing )?bank(?: name)?",
    "Card product": r"card (?:product|name|variant|type)",
    "Network": r"(?:card )?network",
    "Frequency": r"(?:premium )?(?:payment )?(?:frequency|mode)",
    "Payment term": r"(?:premium )?(?:paying|payment) term",
    "Premium": r"(?:instalment |modal |insurance )?premium(?: amount)?",
    "Policy term": r"(?:policy|coverage) (?:term|tenure)",
    "Sum assured": r"sum (?:assured|insured)",
    "Reference": r"(?:policy|invoice|serial|warranty) (?:number|no\.?)",
    "First due": r"(?:next |first )?(?:premium |emi )?due date",
    "Start date": r"(?:purchase|invoice|policy start|commencement) date",
    "Balance": r"(?:total amount due|outstanding(?: balance| principal)?|balance|principal outstanding)",
    "Total": r"(?:invoice total|grand total|total amount|purchase price|total(?! amount due))",
    "Down payment": r"down payment",
    "Warranty expiry": r"warranty (?:expiry(?: date)?|expires|valid until|end date)",
    "Warranty term": r"warranty(?: period| term)?",
    "EMI": r"(?:emi|monthly instalment)",
    "Principal": r"(?:original principal|principal|loan amount)",
    "Interest rate": r"(?:annual )?(?:interest rate|rate of interest)",
    "Tenure": r"(?:remaining )?tenure",
    "Statement date": r"(?:statement date|as of)",
}


def extract(data, portfolio=False):
    if data.startswith(b"%PDF-"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 30:
            raise ValueError()
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text().replace("\x00", ""))
            except Exception:
                if portfolio:
                    raise
                pages.append("")
    else:
        pages = data.decode("utf-8-sig").split("\f")
        if any(ord(c) < 32 and c not in "\r\n\t\f" for c in data.decode("utf-8-sig")):
            raise ValueError()
    if len(pages) > 30 or not any(p.strip() for p in pages):
        raise ValueError()
    if portfolio:
        if data.startswith(b"%PDF-") and any("PORTFOLIO COMPOSITION" in p for p in pages):
            return nsdl_positions([p.extract_text(extraction_mode="layout") for p in reader.pages])
        return {"rows": holdings(pages)}
    fields = []
    for number, page in enumerate(pages, 1):
        for line in page.splitlines():
            for label, pattern in LABELS.items():
                match = re.fullmatch(pattern + r"\s*[:=]?\s*(.{1,64})", line.strip(), re.I)
                if not match:
                    continue
                value = match[1].strip()
                if label in ("Balance", "EMI", "Principal", "Total", "Premium", "Down payment", "Sum assured"):
                    valid = re.fullmatch(r"(?:INR|₹|Rs\.?)?\s*(?:\d+|\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3})(\.\d{1,2})?", value, re.I)
                elif label in ("Statement date", "Start date", "First due", "Warranty expiry"):
                    valid = re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
                elif label == "Frequency":
                    valid = re.fullmatch(r"monthly|quarterly|annual(?:ly)?|yearly", value, re.I)
                elif label in ("Bank", "Card product", "Network"):
                    valid = re.fullmatch(r"[a-zA-Z][a-zA-Z .&+()-]{1,59}", value)
                elif label == "Reference":
                    valid = value
                elif label in ("Tenure", "Payment term", "Policy term", "Warranty term"):
                    valid = re.fullmatch(r"\d+\s*(?:months?|years?)", value, re.I)
                else:
                    valid = re.fullmatch(r"\d+(?:\.\d+)?\s*%", value)
                if valid and len(fields) < 100:
                    fields.append(dict(label=label, value=value, page=number, source=line.strip()[:120]))
                break
    # Keep page numbers stable, including image-only pages. Bound persisted text.
    sections = []
    incomplete = []
    for number, page in enumerate(pages, 1):
        lines = []
        for line in page[:100000].splitlines():
            text = " ".join(line.split())
            if text and any(c.isalnum() for c in text):
                lines.extend(text[i:i+400] for i in range(0, len(text), 400))
        if not lines or len(lines) > 500 or len(page) > 100000:
            incomplete.append(number)
        sections.append(lines[:500])
    return {"fields": fields, "pages": sections,
            "incomplete": incomplete}


KINDS = {"stock": "Stock", "equity": "Stock", "bond": "Bond", "debenture": "Bond",
         "etf": "ETF", "reit": "REIT", "invit": "InvIT", "mutual fund": "Mutual fund"}



def nsdl_positions(pages):
    """Read NSDL portfolio composition and holdings only, excluding activity and pledge detail."""
    from decimal import Decimal
    from datetime import datetime

    kinds = {"Equities (E)": "Stock", "Mutual Funds (M)": "Mutual fund",
             "Corporate Bonds (C)": "Bond", "Mutual Fund Folios (F)": "Mutual fund"}
    expected = {}
    totals = {}
    rows = {}
    day = total = section = layout = None
    for number, page in enumerate(pages, 1):
        for raw in page.splitlines():
            line = " ".join(raw.split())
            if not line:
                continue
            if line == "Transactions" and total is not None:
                section = None
                break
            if not total:
                if re.fullmatch(r"as on \d{2}-[A-Za-z]{3}-\d{4}", line):
                    day = datetime.strptime(line[6:], "%d-%b-%Y").date().isoformat()
                if line == "PORTFOLIO COMPOSITION":
                    section = "composition"
                if section == "composition":
                    for label in kinds:
                        if line.startswith(label + " "):
                            expected[label] = Decimal(line.split()[-2].replace(",", ""))
                    if line.startswith("TOTAL "):
                        total = Decimal(line.split()[-1].replace(",", ""))
                        section = None
                continue
            if line in kinds:
                section, layout = line, None
            elif line.startswith(("Sub Total ", "Total ", "ISIN ISIN NAME CATEGORY")):
                section = layout = None
            elif line.startswith("ISIN SECURITY Current Bal."):
                layout = "cdsl"
            elif line.startswith("ISIN Company Name Face Value"):
                layout = "shares"
            elif line.startswith("ISIN Company Name Coupon Rate"):
                layout = "bonds"
            elif line.startswith("ISIN ISIN Description Folio No."):
                layout = "folios"
            elif section and layout and re.match(r"IN[A-Z0-9]{9}\d ", line):
                isin, rest = line.split(" ", 1)
                if layout == "folios":
                    match = re.fullmatch(r"(.+?) \S+ ([\d,]+\.\d{3}) [\d,.]+ [\d,.]+ [\d,.]+ ([\d,.]+) .+", rest)
                    if not match:
                        raise ValueError()
                    name, units, value = match.groups()
                else:
                    parts = rest.rsplit(" ", 4 if layout == "shares" else 5)
                    name, value = parts[0], parts[-1]
                    units = parts[1] if layout == "cdsl" else parts[-3]
                if not all(re.fullmatch(r"[0-9,]{1,24}(?:\.[0-9]{1,8})?", n) for n in (units, value)):
                    raise ValueError()
                amount = Decimal(value.replace(",", ""))
                quantity = Decimal(units.replace(",", ""))
                if amount < 0 or quantity < 0 or amount.as_tuple().exponent < -2:
                    raise ValueError()
                totals[section] = totals.get(section, 0) + amount
                if not quantity and not amount:
                    continue
                kind = kinds[section]
                entry = rows.setdefault(isin, [name, kind, Decimal(0), Decimal(0), number])
                if entry[1] != kind:
                    raise ValueError()
                entry[2] += quantity
                entry[3] += amount
    if not day or not total or not expected or sum(totals.values()) != total or any(
            totals.get(label, 0) != value for label, value in expected.items()):
        raise ValueError("Unreconciled NSDL statement")
    result = []
    for isin, (name, kind, units, amount, page) in rows.items():
        # Short printed company names can repeat across distinct issues.
        name = name.replace("|", " ")[:65] + " " + isin
        row, = holdings([f"{isin}|{name}|{kind}|{units:f}|{amount:f}"])
        result.append(dict(row, page=page))
    if not 1 <= len(result) <= 500:
        raise ValueError()
    return {"rows": result, "observed_on": day}


def holdings(pages):
    """Accept one consolidated INR market value per ISIN. Never infer value from price."""
    from decimal import Decimal
    rows = {}
    columns = None
    section = None
    aliases = [
        {"isin", "isin code"},
        {"name", "security", "security name", "name of security", "scheme name", "company name"},
        {"type", "instrument type", "asset class", "security type"},
        {"units", "quantity", "qty", "closing balance", "balance units"},
        {"value", "value inr", "market value", "market value inr", "total value in inr", "current value"},
    ]
    for page, text in enumerate(pages, 1):
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if len(line) > 1000:
                raise ValueError()
            if re.fullmatch(r"(?:(?:NSDL|CDSL)\s+)?(?:eCAS|Consolidated Account Statement)", line, re.I):
                continue
            if line.lower() in {"equity", "equities", "equity shares", "bonds", "debentures", "bonds and debentures"}:
                section = "Stock" if line.lower().startswith("equ") else "Bond"
                columns = None
                continue
            sep = "|" if "|" in line else "\t" if "\t" in line else ","
            if sep != "," or line.count(",") >= (3 if section else 4):
                cells = [v.strip() for v in next(csv.reader([line], delimiter=sep, strict=True))]
                headings = [re.sub(r"[^a-z]+", " ", v.lower()).strip() for v in cells]
                if "isin" in headings or "isin code" in headings:
                    columns = []
                    for choices in aliases:
                        indices = [n for n, heading in enumerate(headings) if heading in choices]
                        if not indices and choices == aliases[2] and section:
                            columns.append(None)
                            continue
                        index, = indices
                        columns.append(index)
                    width = len(cells)
                    continue
                if columns and len(cells) != width:
                    raise ValueError()
                isin, name, kind, units, amount = [cells[i] if i is not None else section for i in columns] if columns else cells
            elif line.lower() == "isin name type units value":
                continue
            else:
                match = re.fullmatch(r"(\S+)\s+(.+?)\s+(stock|equity|bond|debenture|ETF|REIT|InvIT|mutual fund)\s+(\S+)\s+(\S+)", line, re.I)
                if not match:
                    raise ValueError()
                isin, name, kind, units, amount = match.groups()
            if section and KINDS[kind.lower()] != section:
                raise ValueError()
            isin = isin.upper()
            if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin) or isin in rows or len(rows) >= 500:
                raise ValueError()
            if not 1 <= len(name) <= 80 or not re.fullmatch(r"\d{1,14}(?:\.\d{1,8})?", units):
                raise ValueError()
            if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?", amount):
                raise ValueError()
            value = int(Decimal(amount.replace(",", "")) * 100)
            if value > 10**15 or (not Decimal(units) and value):
                raise ValueError()
            rows[isin] = dict(isin=isin, name=name, kind=KINDS[kind.lower()], page=page,
                              units=format(Decimal(units).normalize(), "f"),
                              amount_paise=value)
    if not rows:
        raise ValueError()
    return list(rows.values())


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
    print(json.dumps(extract(sys.stdin.buffer.read(), "--portfolio" in sys.argv)))
