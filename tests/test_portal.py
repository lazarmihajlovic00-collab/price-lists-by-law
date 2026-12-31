from ingestion import portal


def dataset(title, description="", organization="Trgovac", formats=("csv",)):
    return {
        "id": title,
        "title": title,
        "description": description,
        "organization": {"name": organization} if organization else None,
        "resources": [
            {"id": f"{title}-{n}", "title": "cene", "url": "https://x.test", "format": name}
            for n, name in enumerate(formats)
        ],
    }


def find(*datasets):
    return [item["dataset_id"] for item in portal.find_price_lists(pages=lambda tag: datasets)]


def test_both_scripts_are_recognised():
    names = [
        "Ценовници производа према Правилнику о условима",
        "Cenovnici proizvoda prema Pravilniku o uslovima",
    ]
    assert sorted(find(*map(dataset, names))) == sorted(names)


def test_rulebook_may_be_only_in_the_description():
    assert find(dataset("Aktivne cene", "u skladu sa Pravilnikom")) == ["Aktivne cene"]


def test_other_price_lists_and_files_are_left_out():
    assert not find(
        dataset("Ценовник услуга комуналног предузећа"),
        dataset("Registar", "objavljeno prema pravilniku"),
        dataset("Cenovnik po Pravilniku bez trgovca", organization=None),
        dataset("Cenovnik po Pravilniku u Excelu", formats=("xlsx",)),
    )
