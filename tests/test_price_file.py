import pytest

from ingestion import price_file

HEADER = ";".join(price_file.STANDARD_COLUMNS)
ROW = (
    "1;Mleko;Jogurt 1kg;Marka;8600000000015;kg;Prodavnica;01-12-2026;159.99;159.99;;;;10;"
    "MESECNI_PRESEK"
)


def content(*rows, header=HEADER, encoding="utf-8"):
    return "\r\n".join([header, *rows]).encode(encoding)


def value(parsed, column, row=0):
    return parsed.rows[row][1][price_file.COLUMNS.index(column)]


def test_standard_file():
    parsed = price_file.parse(content(ROW))
    assert (parsed.encoding, parsed.delimiter, parsed.header_is_standard) == ("utf-8", ";", True)
    assert value(parsed, "barcode") == "8600000000015"
    assert value(parsed, "discount_price") == ""


def test_byte_order_mark_is_not_part_of_the_first_column():
    assert price_file.parse(content(ROW, encoding="utf-8-sig")).header_is_standard


@pytest.mark.parametrize("encoding, name", [("cp1250", "windows-1250"), ("utf-16", "utf-16")])
def test_other_encodings_are_read_and_reported(encoding, name):
    parsed = price_file.parse(content(ROW.replace("Mleko", "Šećer i čaj"), encoding=encoding))
    assert parsed.encoding == name
    assert value(parsed, "category_name") == "Šećer i čaj"


def test_other_column_names_are_mapped_and_reported():
    header = (
        "KATEGORIJA;NAZIV_KATEGORIJE;NAZIV_PROIZVODA;ROBNA_MARKA;BARKOD;JEDINICA_MERE;NAZIV_TRGOVCA;"
        "DATUM_CENOVNIKA;REDOVNA_CENA;CENA_PO_JM;SNIZENA_CENA;DATUM_POCETKA_SNIZENJA;"
        "DATUM_KRAJA_SNIZENJA;STOPA_PDV;VRSTA_CENOVNIKA"
    )
    parsed = price_file.parse(content(ROW, header=header))
    assert not parsed.header_is_standard
    assert value(parsed, "barcode") == "8600000000015"
    assert value(parsed, "list_type") == "MESECNI_PRESEK"


def test_cyrillic_column_names_are_mapped_and_reported():
    header = (
        "КАТЕГОРИЈА;НАЗИВ КАТЕГОРИЈЕ;Назив производа;Робна марка;Баркод производа;Јединица мере;"
        "Назив трговца - формата;Датум ценовника;Редовна цена;Цена по јединици мере;Снижена цена;"
        "Датум почетка снижења;Датум краја снижења;Стопа ПДВ;ВРСТА_ЦЕНОВНИКА"
    )
    parsed = price_file.parse(content(ROW, header=header))
    assert not parsed.header_is_standard
    assert value(parsed, "discount_end") == ""
    assert value(parsed, "list_type") == "MESECNI_PRESEK"


def test_columns_are_found_by_name_not_by_position():
    names, values = HEADER.split(";"), ROW.split(";")
    parsed = price_file.parse(content(";".join(values[::-1]), header=";".join(names[::-1])))
    assert value(parsed, "regular_price") == "159.99"


def test_row_with_a_wrong_number_of_fields_is_kept_aside():
    parsed = price_file.parse(content(ROW, "1;Mleko;Sir; sa ; previse;polja", ROW))
    assert [number for number, _ in parsed.rows] == [1, 3]
    assert parsed.malformed == [(2, 6, "1;Mleko;Sir; sa ; previse;polja")]


def test_nul_characters_are_removed_and_counted():
    parsed = price_file.parse(content(ROW.replace(";;;;", ";0.00;\0;\0;")))
    assert parsed.nul_characters == 2
    assert value(parsed, "discount_start") == ""


@pytest.mark.parametrize(
    "body", [b"", b"<!DOCTYPE html><html>Server error</html>", b"EAN;NAME\n1;2"]
)
def test_other_content_is_refused(body):
    with pytest.raises(price_file.NotAPriceList):
        price_file.parse(body)


def test_fingerprint_ignores_row_order_but_not_prices():
    other = ROW.replace("Jogurt", "Kefir")

    def prints(*rows):
        return price_file.fingerprints(price_file.parse(content(*rows)).rows)

    assert prints(ROW, other) == prints(other, ROW)
    assert prints(ROW) != prints(ROW.replace("159.99;159.99", "149.99;159.99"))
    assert len(prints(ROW, ROW.replace("01-12", "01-11"))) == 2
