from dataclasses import asdict

from .content_selector import select_chunk
from .llm_client import Client
from .prompts import GENERATE
from .schemas import Question


def slots(parts, kind, level, count):
    groups = {}
    for part in parts:
        groups.setdefault(part.source_file, []).append(part)
    sources = list(groups.values())
    for i in range(count):
        source_index = i % len(sources)
        group = sources[source_index]
        quota = (count - 1 - source_index) // len(sources) + 1
        selected = ("single_choice", "true_false", "multiple_choice")[i % 3] if kind == "mixed" else kind
        yield select_chunk(group, i // len(sources), quota), selected, level, i + 1


def candidate(client: Client, chunk, kind, level, number, previous, feedback=""):
    return client.request(GENERATE, dict(source=asdict(chunk), type=kind, difficulty=level,
                          number=number, previous=previous, feedback=feedback,
                          schema=Question.model_json_schema()))
