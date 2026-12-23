from evaluation.intent_loader import load_intents


def test_loads_official_intents_without_mutation():
    intents = load_intents()
    assert len(intents) == 40
    assert [item["id"] for item in intents] == list(range(1, 41))


def test_subset_preserves_requested_ids():
    assert [item["id"] for item in load_intents(ids={3, 1})] == [1, 3]
