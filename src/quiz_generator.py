from dataclasses import asdict

from .content_selector import is_low_value_chunk, select_chunk
from .llm_client import Client
from .prompts import GENERATE
from .schemas import Question


def source_groups(parts):
    groups = {}
    for part in parts:
        groups.setdefault(part.source_file, []).append(part)
    return {name: [part for part in group if not is_low_value_chunk(part)] or group
            for name, group in groups.items()}


def slots(parts, kind, level, count):
    yield from scheduled_slots(source_groups(parts), kind, level, count)


def scheduled_slots(groups, kind, level, count):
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
