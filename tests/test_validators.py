import pytest
from src.validators import validate
from src.content_selector import Chunk
from test_quiz_pipeline import Fake
from src.quiz_generator import candidate


@pytest.mark.parametrize("change", ["quote","duplicate","type","level","blank","false_options"])
def test_invalid(change):
    chunk = Chunk("c", 2, "first second")
    kind = "true_false" if change=="false_options" else "single_choice"
    raw = candidate(Fake(),chunk,kind,"easy",1,[])
    previous = []
    if change=="duplicate":
        previous.append(raw["stem"])
    if change=="quote":
        raw["evidence_quote"]="wrong"
    if change=="type":
        raw["type"]="true_false"
    if change=="level":
        raw["difficulty"]="hard"
    if change=="blank":
        raw["explanation"]="   "
    if change=="false_options":
        raw["options"][0]["text"]="A"
    with pytest.raises(ValueError):
        validate(raw,chunk,kind,"easy",previous)
