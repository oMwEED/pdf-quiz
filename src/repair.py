from dataclasses import dataclass, field
from pydantic import ValidationError
from .proofreader import corrected, proofread
from .quiz_generator import candidate, scheduled_slots, source_groups
from .reviewer import review
from .validators import UnclearQuestion, validate


@dataclass
class Report:
    questions: list = field(default_factory=list)
    history: list = field(default_factory=list)
    excluded: int = 0
    generated: int = 0
    regenerated: int = 0


def generate(client, parts, kind, level, count, progress=lambda stage, report: None, *, on_progress=None):
    report = Report()
    stems = []
    groups = source_groups(parts)
    for chunk, selected, difficulty, number in scheduled_slots(groups, kind, level, count):
        def notify(stage):
            progress(stage, report)
            if on_progress:
                on_progress(number, count, stage, report)
        raw, feedback = None, ""
        for attempt in range(3):
            event = dict(number=number, attempt=attempt, stage="生成題目")
            try:
                if raw is None:
                    notify("生成題目")
                    report.regenerated += int(attempt > 0)
                    raw = candidate(client, chunk, selected, difficulty, number, stems, feedback)
                    report.generated += 1
                event["stage"] = "格式與來源檢查"
                notify(event["stage"])
                q = validate(raw, chunk, selected, difficulty, stems)
                event["stage"] = "錯字校對"
                notify(event["stage"])
                issues = proofread(client, q, chunk)
                if issues:
                    event["issues"] = [i.model_dump() for i in issues]
                    retained = []
                    raw = corrected(q, issues, chunk, retained)
                    if retained:
                        event["保留教材原詞"] = retained
                    if raw is None:
                        raise ValueError("校對建議需要整題重生")
                    if raw != q.model_dump():
                        event.update(status="REVISE", reason="低風險文字修正，須完整重驗")
                        continue
                event["stage"] = "錯題與答案審查"
                notify(event["stage"])
                review(client, q, chunk)
                q.id = f"q{number:03}"
                report.questions.append(q)
                stems.append(q.stem)
                event.update(status="PASS", reason="通過全部檢查")
                break
            except ValueError as exc:
                feedback = "資料結構不符" if isinstance(exc, ValidationError) else str(exc)
                event.update(status="REJECT", reason=feedback)
                raw = None
                # Allow one correction on the original source before switching.
                if attempt == 1 or isinstance(exc, UnclearQuestion):
                    group = groups[chunk.source_file]
                    start = group.index(chunk) + 1
                    following = group[start:] + group[:start]
                    chunk = next((part for part in following if part.page != chunk.page), following[0])
            finally:
                report.history.append(event)
        else:
            report.excluded += 1
    progress("檢查完成", report)
    return report
