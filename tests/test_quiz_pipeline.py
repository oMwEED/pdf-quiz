from src.content_selector import chunks
from src.pdf_reader import read_pages
from src.quiz_generator import slots, candidate
from src.schemas import Question
from test_pdf_reader import pdf_bytes


class Fake:
    def request(self, instruction, data):
        source = data["source"]
        ids = ["A", "B", "C", "D"] if data["type"] != "true_false" else ["正確", "錯誤"]
        return dict(id=str(data["number"]), type=data["type"], difficulty=data["difficulty"],
                    stem=f"教材概念第 {data['number']} 題", options=[dict(id=i, text=i) for i in ids],
                    correct_answer=["A", "C"] if data["type"] == "multiple_choice" else ids[0], explanation="依據教材原文。", source_chunk_id=source["id"],
                    source_page=source["page"], evidence_quote=source["text"])


def test_five_json_questions():
    parts = chunks(read_pages(pdf_bytes("A short source lesson")), 1, 1)
    result = [Question.model_validate(candidate(Fake(), *slot, [])) for slot in slots(parts, "mixed", "medium", 5)]
    assert len(result) == 5 and result[1].type == "true_false"
