"""Services that keep the app awake often ask only for the headers of the page."""


def test_the_page_answers_a_request_for_its_headers(make):
    answer = make().head("/")
    assert answer.status_code == 200 and not answer.content
