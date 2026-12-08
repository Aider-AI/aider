from aider.models_metadata import report, warnings_for_describedby

DESCRIPTOR = {"mediaType": "text/tab-separated-values", "digest": "sha256:x", "size": 1}


def test_native_listing_members_are_not_checked():
    assert report({"data": [{"id": "m", "object": "model", "pricing": {"prompt": "0"}}]}) == []


def test_the_descriptor_itself_is_inside_the_grammar():
    assert warnings_for_describedby([DESCRIPTOR]) == []


def test_outside_the_grammar_is_a_warning_not_an_error():
    lines = report({"data": [{"id": "m", "describedby": [dict(DESCRIPTOR, bogus=2)]}]})
    assert lines == ["models-metadata: describedby.bogus: unknown member (not in models-metadata v0)"]


def test_warnings_are_deduplicated():
    item = {"describedby": [dict(DESCRIPTOR, bogus=2)]}
    assert len(report({"data": [item, item]})) == 1
