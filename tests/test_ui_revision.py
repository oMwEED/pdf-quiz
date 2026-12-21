from pathlib import Path
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from src import llm_client
from src.demo import DIRECTORY
from src.proofreader import PROOF
from src.reviewer import SOLVE
from test_pdf_reader import pdf_bytes
from test_repair_pipeline import Reviewed


def start():
    return AppTest.from_file("../app.py").run()


def press(at,label):
    next(b for b in at.button if b.label==label).click().run()
    assert not at.exception


def upload(at,data,name="講義.pdf"):
    at.file_uploader[0].upload(name,data,"application/pdf").run()


def test_demo_survives_removal(monkeypatch):
    at=start()
    upload(at,(DIRECTORY/"statistics.pdf").read_bytes())
    seen=[]
    original=st.info
    def track(message,*args,**kwargs):
        seen.append(message)
        return original(message,*args,**kwargs)
    monkeypatch.setattr(st,"info",track)
    press(at,"使用離線展示教材")
    at.file_uploader[0].clear().run()
    assert at.session_state.quiz_source=="demo" and len(at.session_state.quiz.questions)==5
    assert "尚未上傳講義" not in seen


@pytest.mark.parametrize("data,notice",[(b"broken","無法讀取"),(pdf_bytes(""),"掃描"),(bytes(20*1024*1024+1),"20 MB")], ids=["broken","scan","oversize"])
def test_bad_upload(data,notice):
    at=start()
    upload(at,data)
    assert any(notice in e.value for e in at.error)
    assert next(b for b in at.button if b.label=="產生練習題").disabled


def test_range_true_false_and_reupload(monkeypatch):
    monkeypatch.setattr(llm_client,"CompatibleClient",Reviewed)
    at=start()
    upload(at,(DIRECTORY/"statistics.pdf").read_bytes())
    at.radio[0].set_value("指定頁碼").run()
    at.number_input[0].set_value(3).run()
    at.number_input[1].set_value(2).run()
    assert "起迄頁碼" in at.error[0].value
    at.number_input[1].set_value(3).run()
    at.selectbox[0].set_value("是非題").run()
    press(at,"產生練習題")
    assert {q.source_page for q in at.session_state.quiz.questions}=={3}
    next(r for r in at.radio if r.label=="選擇答案").set_value("正確").run()
    press(at,"交卷")
    assert at.metric[0].value=="1 / 5"
    upload(at,Path("tests/fixtures/閱讀策略.pdf").read_bytes(),"其他.pdf")
    assert "quiz" not in at.session_state and not at.metric


def test_shortage_clears_old_and_only_lists_terminal_failures(monkeypatch):
    class Partial(Reviewed):
        def request(self,instruction,data):
            reply=super().request(instruction,data)
            if instruction==PROOF and "第 2 題" in data["text"]["stem"]:
                reply["issues"]=[]
            if instruction==SOLVE and "第 2 題" in data["stem"]:
                reply.update(supported=["A","B"],reason="正確答案是測試機密")
            return reply
    monkeypatch.setattr(llm_client,"CompatibleClient",lambda:Partial("typo"))
    at=start()
    upload(at,(DIRECTORY/"statistics.pdf").read_bytes())
    press(at,"使用離線展示教材")
    press(at,"產生練習題")
    assert "quiz" not in at.session_state and not any(b.label=="交卷" for b in at.button)
    terminal=[t.value for t in at.text if "已達重試上限" in t.value]
    assert len(terminal)==1 and "多個合理答案" in terminal[0] and "機密" not in terminal[0]
