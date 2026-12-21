import pytest
from src.content_selector import chunks
from src.demo import DemoClient, DIRECTORY
from src.pdf_reader import read_pages
from src.repair import generate
from test_repair_pipeline import Reviewed
from test_pdf_reader import pdf_bytes


@pytest.mark.parametrize("count",[5,10,15,20])
@pytest.mark.parametrize("kind",["single_choice","true_false","multiple_choice","mixed"])
@pytest.mark.parametrize("level",["easy","medium","hard"])
def test_all_settings(count, kind, level):
    parts = chunks(read_pages(pdf_bytes("First source material", "Another chapter")),1,2)
    result = generate(Reviewed(), parts, kind, level, count)
    assert len(result.questions) == count
    expected = {"single_choice", "true_false", "multiple_choice"} if kind == "mixed" else {kind}
    assert {q.type for q in result.questions} == expected
    assert all(len(q.options) == (4 if q.type!="true_false" else 2) for q in result.questions)
    assert len({q.id for q in result.questions}) == count
    assert {q.difficulty for q in result.questions} == {level}
    assert result.questions[-1].source_page == 2


def test_demo_pdf_and_review():
    pages = read_pages((DIRECTORY / "statistics.pdf").read_bytes())
    result = generate(DemoClient(), chunks(pages,1,5),"single_choice","medium",5)
    assert len(result.questions) == 5
    assert result.regenerated == 1 and any(e["status"] == "REVISE" for e in result.history)
