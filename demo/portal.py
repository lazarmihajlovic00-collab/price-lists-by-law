"""Imitates the open data portal and the servers of ten INVENTED retailers.

It makes the whole pipeline runnable without internet, and it breaks things on purpose:

    day 1  one retailer copies the shelf price into the unit price, one writes in Cyrillic, one
           uses commas and a 0 for "no discount", one has rows that cannot be used
    day 2  one retailer changes a price, one rewrites a monthly snapshot (forbidden by the
           rulebook), one publishes nothing new, one server is down, one sends an HTML page

Start it with `python demo/portal.py` and go to the next day with `curl localhost:8099/day/2`.
"""

import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8099
HEADER = (
    "KATEGORIJA;NAZIV KATEGORIJE;Naziv proizvoda;Robna marka;Barkod proizvoda;Jedinica mere;"
    "Naziv trgovca - formata;Datum cenovnika;Redovna cena;Cena po jedinici mere;Snižena cena;"
    "Datum početka sniženja;Datum kraja sniženja;Stopa PDV;VRSTA_CENOVNIKA"
)
CYRILLIC_HEADER = (
    "КАТЕГОРИЈА;НАЗИВ КАТЕГОРИЈЕ;Назив производа;Робна марка;Баркод производа;Јединица мере;"
    "Назив трговца - формата;Датум ценовника;Редовна цена;Цена по јединици мере;Снижена цена;"
    "Датум почетка снижења;Датум краја снижења;Стопа ПДВ;ВРСТА_ЦЕНОВНИКА"
)
SNAPSHOTS = ["01-09-2026", "01-10-2026", "01-11-2026", "01-12-2026"]
TODAY = {1: "30-12-2026", 2: "31-12-2026"}

# name, size in kg or l, price in the first shop
PRODUCTS = [
    ("JOGURT 500G", 0.5, 100),
    ("MLEKO 1,5L", 1.5, 210),
    ("KAFA 200G", 0.2, 380),
    ("TESTENINA 400 GR", 0.4, 120),
    ("SIR 250G", 0.25, 330),
    ("KEKS 150G", 0.15, 135),
    ("SOK 0,2L", 0.2, 50),
    ("ULJE 750ML", 0.75, 255),
]
RETAILERS = ["alfa", "beta", "gama", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kapa"]


def ean13(number: int) -> str:
    digits = f"860{number:09d}"
    total = sum(int(digit) * (3 if i % 2 else 1) for i, digit in enumerate(digits))
    return digits + str(-total % 10)


def price_list(retailer: str, day: int) -> str:
    day = 1 if retailer == "iota" else day
    level = 1 + RETAILERS.index(retailer) * 0.05
    rows = []
    for list_date in [*SNAPSHOTS, TODAY[day]]:
        kind = "VAŽEĆI_CENOVNIK" if list_date == TODAY[day] else "MESEČNI_PRESEK"
        for number, (name, size, base) in enumerate(PRODUCTS, start=1):
            price = round(base * level, 2)
            if list_date != SNAPSHOTS[0] and number == 1:
                price += 10  # everybody raised the price of yogurt in October
            if day == 2 and list_date == TODAY[2] and retailer == "alfa" and number == 3:
                price += 20
            if day == 2 and list_date == SNAPSHOTS[2] and retailer == "beta" and number == 2:
                price += 5  # history was rewritten
            unit_price = price if retailer == "beta" else price / size
            row = [
                "1", "Hrana", name, "", ean13(number), "l" if "L" in name[-2:] else "kg",
                f"{retailer} market", list_date, f"{price:.2f}", f"{unit_price:.2f}",
                "", "", "", "20", kind,
            ]  # fmt: skip
            if retailer == "gama":
                row[-1] = "ВАЖЕЋИ_ЦЕНОВНИК" if kind[0] == "V" else "МЕСЕЧНИ_ПРЕСЕК"
            if retailer == "delta":
                row[8:11] = [row[8].replace(".", ","), row[9].replace(".", ","), "0"]
            if retailer == "epsilon" and number == 8:
                row[8] = ""  # no price
            rows.append(";".join(row))
    header = CYRILLIC_HEADER if retailer == "gama" else HEADER
    return "\n".join([header, *rows]) + "\n"


def answer(path: str, day: int, host: str) -> tuple[int, str, str]:
    """Status, content type and body."""
    if path.startswith("/files/"):
        retailer = path.removeprefix("/files/").removesuffix(".csv")
        if day == 2 and retailer == "zeta":
            return 503, "text/plain", "down"
        if day == 2 and retailer == "delta":
            return 200, "text/html", "<html><body>Sajt je u izradi</body></html>"
        return 200, "text/csv", price_list(retailer, day)
    datasets = [
        {
            "id": retailer,
            "title": "Cenovnici proizvoda prema Pravilniku o uslovima",
            "description": "",
            "organization": {"name": f"{retailer.title()} d.o.o. (izmišljeno)"},
            "resources": [
                {
                    "id": f"{retailer}-file",
                    "title": "cenovnik",
                    "format": "csv",
                    "url": f"http://{host}/files/{retailer}.csv",
                }
            ],
        }
        for retailer in RETAILERS
    ]
    return 200, "application/json", json.dumps({"data": datasets, "next_page": None})


class Handler(BaseHTTPRequestHandler):
    day = 1

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/day/"):
            Handler.day = 2 if path == "/day/2" else 1
            status, kind, text = 200, "text/plain", f"day {Handler.day}\n"
        else:
            status, kind, text = answer(path, Handler.day, self.headers["Host"])
        body = text.encode()
        etag = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
        if status == 200 and self.headers.get("If-None-Match") == etag:
            status, body = 304, b""
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
