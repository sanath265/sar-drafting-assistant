from sar_assistant.rag import check_citations


def test_flags_ids_outside_packet():
    text = "Two credits were recorded [TX001, TX002]. The total was USD 7,500 [CALC001, TX009]."
    cited, invalid, uncited = check_citations(text, {"TX001", "TX002", "CALC001"})
    assert cited == ["TX001", "TX002", "CALC001", "TX009"]
    assert invalid == ["TX009"]
    assert uncited == 0


def test_counts_uncited_sentences():
    _, _, uncited = check_citations("The customer is a florist with weekend sales.", set())
    assert uncited == 1
