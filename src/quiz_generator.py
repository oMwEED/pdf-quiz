from dataclasses import asdict

from .content_selector import select_chunk
from .llm_client import Client
from .prompts import GENERATE
from .schemas import Question


def slots(parts, kind, level, count):
    for i in range(count):
        selected = ("single_choice", "true_false")[i % 2] if kind == "mixed" else kind
        yield select_chunk(parts, i, count), selected, level, i + 1


def candidate(client: Client, chunk, kind, level, number, previous, feedback=""):
    return client.request(GENERATE, dict(source=asdict(chunk), type=kind, difficulty=level,
                          number=number, previous=previous, feedback=feedback,
                          schema=Question.model_json_schema()))
