from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1)


class ReviewRecord(Record):
    model_config = ConfigDict(extra="ignore")


class Option(Record):
    id: str
    text: str


class Question(Record):
    id: str
    type: Literal["single_choice", "true_false", "multiple_choice"]
    difficulty: Literal["easy", "medium", "hard"]
    stem: str
    options: list[Option]
    correct_answer: str | list[str]
    explanation: str
    source_chunk_id: str
    source_file: str | None = None
    source_page: int = Field(ge=1)
    evidence_quote: str

    @model_validator(mode="after")
    def check_correct_answer(self):
        answer = self.correct_answer
        if self.type == "multiple_choice":
            if not (isinstance(answer, list) and 2 <= len(answer) <= 4
                    and answer == sorted(set(answer)) and set(answer) <= set("ABCD")):
                raise ValueError("多選答案須為排序且不重複的 2～4 個 A/B/C/D 代號")
        elif answer not in (("正確", "錯誤") if self.type == "true_false" else tuple("ABCD")):
            raise ValueError("答案不符合題型")
        return self
