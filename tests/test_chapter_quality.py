from pathlib import Path

import pytest

from src.content_selector import Chunk, chunks, is_low_value_chunk
from src.pdf_reader import read_pages
from src.quiz_generator import source_groups
from src.prompts import GENERATE
from src.repair import generate
from src.reviewer import EXPLAIN
from test_repair_pipeline import Reviewed


LESSONS = ["系統呼叫讓使用者程式能向核心請求服務。",
           "微核心把裝置驅動移到使用者空間，降低故障影響。",
           "處理器執行特權指令之前必須進入核心模式。"]


@pytest.mark.parametrize("heading", ["第2章：作業系統結構", "第 二 節 作業系統結構", "Chapter 2: Operating-System Structures",
                                     "Section 3: Memory", "Unit IV: Processes", "Part II: Kernels"])
def test_os_cover_excluded_with_short_teaching_pages(heading):
    pages = [heading + "\nNational University of Science and Technology\nProfessor A. Brown", *LESSONS]
    parts = chunks(pages, 1, 4)
    assert is_low_value_chunk(parts[0])
    assert [c.page for c in source_groups(parts)[None]] == [2, 3, 4]


def test_statistics_short_document_fallback():
    pages = read_pages(Path("demo/statistics.pdf").read_bytes())
    parts = chunks(pages, 1, len(pages))
    lesson = Chunk("long", 2, "系統呼叫是使用者程式請求核心服務的介面。" * 4, "OS.pdf")
    cover = Chunk("cover", 1, "第2章：作業系統結構", "OS.pdf")
    groups = source_groups([*parts, cover, lesson])
    assert groups[None] == parts
    assert groups["OS.pdf"] == [lesson]


@pytest.mark.parametrize("stem", ["就章節標題的組成與主題範圍而言，下列哪些敘述正確？",
                                  "『作業系統結構』作為章節主題名稱時，下列哪些敘述正確？",
                                  None])
def test_title_question_regenerated_on_next_page(stem):
    class TitleClient(Reviewed):
        def request(self, instruction, data):
            reply = super().request(instruction, data)
            if instruction == GENERATE:
                if data["source"]["page"] == 1 and stem:
                    reply["stem"] = stem
                if data["source"]["page"] == 2:
                    assert "實質" in data["feedback"]
            if instruction == EXPLAIN and not stem and data["source"] == LESSONS[0]:
                reply.update(clear=False, reason="僅同義反覆，缺乏實質概念")
            return reply

    parts = chunks(LESSONS, 1, 3)
    parts.insert(1, Chunk("more", 1, LESSONS[1]))
    report = generate(TitleClient(), parts, "multiple_choice", "easy", 1)
    assert [event["status"] for event in report.history] == ["REJECT", "PASS"]
    assert report.questions[0].source_page == 2
