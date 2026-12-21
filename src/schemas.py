from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1)


class ReviewRecord(Record):
    model_config = ConfigDict(extra="ignore")


class Option(Record):
    id: str
    text: str


class Question(Record):
    id: str
    type: Literal["single_choice", "true_false"]
    difficulty: Literal["easy", "medium", "hard"]
    stem: str
    options: list[Option]
    correct_answer: str
    explanation: str
    source_chunk_id: str
    source_file: str | None = None
    source_page: int = Field(ge=1)
    evidence_quote: str
