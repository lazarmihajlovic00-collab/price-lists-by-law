"""Reads one price list without correcting it.

The values stay text. What had to be tolerated to read the file (encoding, delimiter, column names)
is recorded, because those are also rules of the standard. Judging the values is the job of dbt.
"""

import csv
import hashlib
import io
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

# Names from section 4 of the technical standard, and the column each one is loaded into.
STANDARD_COLUMNS = {
    "KATEGORIJA": "category",
    "NAZIV KATEGORIJE": "category_name",
    "Naziv proizvoda": "product_name",
    "Robna marka": "brand",
    "Barkod proizvoda": "barcode",
    "Jedinica mere": "unit",
    "Naziv trgovca - formata": "store_format",
    "Datum cenovnika": "list_date",
    "Redovna cena": "regular_price",
    "Cena po jedinici mere": "unit_price",
    "Snižena cena": "discount_price",
    "Datum početka sniženja": "discount_start",
    "Datum kraja sniženja": "discount_end",
    "Stopa PDV": "vat_rate",
    "VRSTA_CENOVNIKA": "list_type",
}
COLUMNS = list(STANDARD_COLUMNS.values())


CYRILLIC = dict(
    zip("абвгдежзијклмнопрстћуфхцчш", "abvgdežzijklmnoprstćufhcčš", strict=True),
    ђ="đ",
    љ="lj",
    њ="nj",
    џ="dž",
)


def simplify(name: str) -> str:
    """'Датум_почетка–снижења ' and 'Datum početka sniženja' -> 'datum pocetka snizenja'"""
    latin = "".join(CYRILLIC.get(char, char) for char in name.lower())
    plain = unicodedata.normalize("NFKD", latin.replace("đ", "dj"))
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


KNOWN_NAMES = {simplify(name): column for name, column in STANDARD_COLUMNS.items()} | {
    "barkod": "barcode",
    "naziv trgovca": "store_format",
    "naziv trgovca format": "store_format",
    "cena po jm": "unit_price",
}


class NotAPriceList(ValueError):
    """The content is something else: an HTML error page, a list of barcodes, an empty file."""


@dataclass
class PriceFile:
    encoding: str
    delimiter: str
    header: list[str]
    header_is_standard: bool
    rows: list[tuple[int, list[str]]] = field(default_factory=list)
    malformed: list[tuple[int, int, str]] = field(default_factory=list)
    nul_characters: int = 0


def decode(content: bytes) -> tuple[str, str]:
    if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return content.decode("utf-16"), "utf-16"
    try:
        return content.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return content.decode("cp1250", errors="replace"), "windows-1250"


def parse(content: bytes) -> PriceFile:
    text, encoding = decode(content)
    nul_characters = text.count("\0")
    text = text.replace("\0", "")  # PostgreSQL cannot store this character
    first_line = text.split("\n", 1)[0]
    delimiter = max(";,\t|", key=first_line.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    header = [name.strip() for name in next(reader, [])]

    columns = [KNOWN_NAMES.get(simplify(name)) for name in header]
    missing = set(COLUMNS) - set(columns)
    if len(missing) > 3:
        raise NotAPriceList(f"{len(missing)} of 15 columns not found, starts with {text[:60]!r}")
    position = {column: columns.index(column) for column in COLUMNS if column in columns}

    parsed = PriceFile(
        encoding=encoding,
        delimiter=delimiter,
        header=header,
        header_is_standard=header == list(STANDARD_COLUMNS),
        nul_characters=nul_characters,
    )
    for row_number, row in enumerate(reader, start=1):
        if not any(value.strip() for value in row):
            continue
        if len(row) != len(header):
            parsed.malformed.append((row_number, len(row), delimiter.join(row)[:2000]))
            continue
        values = [row[position[c]].strip() if c in position else "" for c in COLUMNS]
        parsed.rows.append((row_number, values))
    return parsed


def fingerprints(rows: list[tuple[int, list[str]]]) -> list[tuple[str, str, str, int, str]]:
    """One hash for every published list inside the file, independent of the row order.

    The rulebook forbids changing a monthly snapshot after it was published. Only the newest file
    is kept in the database, so these hashes are what shows a later change.
    """
    fields = [COLUMNS.index(c) for c in ("barcode", "product_name", "regular_price")]
    group = [COLUMNS.index(c) for c in ("store_format", "list_type", "list_date")]
    lists = defaultdict(list)
    for _, values in rows:
        lists[tuple(values[i] for i in group)].append("\x1f".join(values[i] for i in fields))
    return [
        (*key, len(lines), hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest())
        for key, lines in sorted(lists.items())
    ]
