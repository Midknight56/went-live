import re

from went_live import richtext


def html(text):
    return str(richtext.render(text))


def test_a_script_tag_is_text_not_code():
    out = html('Hello <script>alert("x")</script> and <img src=x onerror=alert(1)>')
    assert "<script" not in out and "<img" not in out
    assert "&lt;script&gt;" in out


def test_bold_bullets_and_numbers():
    out = html("**Met**\n- one\n- two\n1. first\n2. second")
    assert "<strong>Met</strong>" in out
    assert out.count("<ul>") == 1 and out.count("<li>") == 4 and "<ol>" in out


def test_bold_cannot_carry_markup():
    out = html("**<b onclick=x>hi</b>**")
    assert "<b " not in out and "&lt;b" in out


def test_http_and_https_links_work_and_others_stay_text():
    out = html("See https://docs.aws.amazon.com/x and [guide](http://example.com/a) and [bad](javascript:alert(1)) and ftp://host/file and mailto:a@example.com")
    assert '<a href="https://docs.aws.amazon.com/x"' in out and 'rel="noopener noreferrer"' in out
    assert '<a href="http://example.com/a"' in out and ">guide</a>" in out
    assert "javascript:" in out and 'href="javascript' not in out
    assert 'href="ftp' not in out and 'href="mailto' not in out


def test_a_link_cannot_break_out_of_its_attribute():
    from html.parser import HTMLParser
    names = []

    class Collect(HTMLParser):
        def handle_starttag(self, tag, attrs):
            names.extend(name for name, _ in attrs)

    Collect().feed(html('https://example.com/a"onmouseover="alert(1)'))
    assert "onmouseover" not in names and set(names) <= {"href", "rel"}


def test_long_answers_show_eight_lines_and_a_show_all_control():
    text = "\n".join(f"line {i}" for i in range(1, 13))
    out = html(text)
    assert "<details" in out and "Show all" in out
    assert '<span class="when-open">Show less</span>' in out and '<span class="when-closed">Show all (4 more lines)</span>' in out
    before, after = out.split("<details", 1)
    assert "line 8" in before and "line 9" not in before and "line 12" in after
    assert "Show all (1 more line)" in html("\n".join(f"line {i}" for i in range(1, 10)))


def test_a_short_answer_has_no_show_all():
    assert "<details" not in html("one\ntwo\nthree")


def test_headings_are_plain_bold_lines():
    out = html("# Title\n## Met")
    assert "#" not in re.sub(r"<[^>]+>", "", out) and "<strong>Title</strong>" in out


def test_a_value_between_backticks_stays_on_one_line_and_keeps_its_marks():
    html = str(richtext.render("The stack `wentlive-a` in region `us-east-2` is **ready**."))
    assert '<span class="keep">`wentlive-a`</span>' in html and '<span class="keep">`us-east-2`</span>' in html
    assert "<strong>ready</strong>" in html


def test_markup_inside_backticks_is_still_text():
    html = str(richtext.render("Run `<img src=x onerror=alert(1)>` now."))
    assert "<img" not in html and "&lt;img" in html
