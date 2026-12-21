from types import SimpleNamespace
from src.grading import grade


def test_unanswered_is_wrong():
    qs = [SimpleNamespace(id=str(i), correct_answer="B") for i in range(4)]
    assert grade(qs, {"0":"B", "1":"A"}) == (1, 4, 25)
