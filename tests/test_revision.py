import json
from pathlib import Path
import httpx
import openai
import pytest
from src import llm_client as llm
from src.pdf_reader import read_pages
from src.content_selector import Chunk, chunks
from src.proofreader import Issue, corrected, PROOF
from src.reviewer import SOLVE
from src.repair import generate
from src.schemas import Question
from src.quiz_generator import candidate
from src.validators import validate
from test_repair_pipeline import Reviewed


@pytest.mark.parametrize("content", ['```json\n{"n":1}\n```', '結果：\n```\n{"n":1}\n``` 完成', '結果 {"n":1} 完成'])
def test_wrapped_json(content):
    assert llm.parse_content(content)=={"n":1}


@pytest.mark.parametrize("content", [None,"","  ","[]","null","[{}]"])
def test_invalid_content(content):
    with pytest.raises(llm.InvalidReply):
        llm.parse_content(content)


@pytest.mark.parametrize("status",[400,401])
def test_format_and_sanitization(monkeypatch,status):
    calls=[]
    def handle(request):
        body=json.loads(request.content)
        calls.append(body)
        if len(calls)==1:
            return httpx.Response(status,json={"error":{"message":"unsupported response_format secret-in-test"}})
        return httpx.Response(200,json={"choices":[{"message":{"content":"{}"}}]})
    monkeypatch.setenv("BASE_URL","  ")
    monkeypatch.setenv("MODEL","  ")
    monkeypatch.setenv("API_KEY","secret-in-test")
    factory=openai.OpenAI
    def create(**kwargs):
        assert kwargs["base_url"]=="https://openrouter.ai/api/v1"
        return factory(**kwargs,http_client=httpx.Client(transport=httpx.MockTransport(handle)))
    monkeypatch.setattr(llm,"OpenAI",create)
    client=llm.CompatibleClient()
    with client.api:
        if status==400:
            assert client.request("test",{})=={}
            assert len(calls)==2 and "response_format" not in calls[1]
        else:
            with pytest.raises(llm.ServiceError) as error:
                client.request("test",{})
            assert "secret-in-test" not in str(error.value) and len(calls)==1
    assert "reasoning" not in calls[0]
    assert calls[0]["model"]=="deepseek/deepseek-v4.1-flash-1214" and calls[0]["response_format"]=={"type":"json_object"}


SOURCE=Chunk("id",1,"統計教材，引用文字與 API")


def question():
    return Question.model_validate(candidate(Reviewed(),SOURCE,"single_choice","medium",1,[]))


@pytest.mark.parametrize("field,old,new", [("stem","，","。"),("stem","了",""),("options.B.text","『","「"),("explanation","）","》")])
def test_safe_edit(field,old,new):
    q=question()
    if field=="options.B.text":
        q.options[1].text="內容"+old
    else:
        setattr(q,field,"內容"+old)
    issue=Issue(field=field,original=old,suggestion=new,reason="用字",severity="low")
    data=corrected(q,[issue],SOURCE)
    actual=data["options"][1]["text"] if field=="options.B.text" else data[field]
    assert actual=="內容"+new


@pytest.mark.parametrize("field,severity",[("source_page","low"),("evidence_quote","low"),("correct_answer","low"),("stem","high")])
def test_forbidden_edit(field,severity):
    assert corrected(question(),[Issue(field=field,original="正卻",suggestion="正確",reason="測試",severity=severity)],SOURCE) is None


def test_preserve_term():
    result=generate(Reviewed("term"),[SOURCE],"single_choice","medium",1)
    assert "API" in result.questions[0].stem and result.history[0]["保留教材原詞"]==["API"]


def test_review_retry_then_regenerate():
    class Client(Reviewed):
        attempts=0
        def request(self,instruction,data):
            if instruction==SOLVE:
                self.attempts+=1
                if self.attempts==1:
                    raise llm.InvalidReply()
                if self.attempts==2:
                    return {"clear":False,"reason":"題幹不清","supported":["A"],"extra":2}
            if "feedback" in data and self.attempts:
                assert "題意不清" in data["feedback"]
            return dict(super().request(instruction,data),extra=1) if instruction in (PROOF,SOLVE) else super().request(instruction,data)
    client=Client()
    events=[]
    r=generate(client,[SOURCE],"single_choice","medium",1,on_progress=lambda n,m,s,r: events.append((n,m,s)))
    assert client.attempts==3 and len(r.questions)==1 and r.regenerated==1
    assert all(n==m==1 for n,m,s in events)


def test_short_material_needs_full_quote():
    chunk=Chunk("tiny",1,"定義")
    raw=question().model_dump()
    raw.update(source_chunk_id="tiny",source_page=1,evidence_quote="定義")
    validate(raw,chunk,"single_choice","medium",[])
    raw["evidence_quote"]="義"
    with pytest.raises(ValueError):
        validate(raw,chunk,"single_choice","medium",[])


def test_page_limit_and_effective_characters(monkeypatch):
    from src import pdf_reader
    from test_pdf_reader import pdf_bytes
    monkeypatch.setattr(pdf_reader,"MAX_PAGES",1)
    with pytest.raises(ValueError,match="500"):
        read_pages(pdf_bytes("page one","page two"))
    with pytest.raises(ValueError,match="文字過少"):
        read_pages(pdf_bytes("a    b    c    d"))


def test_chinese_pdf():
    pages=read_pages(Path("tests/fixtures/閱讀策略.pdf").read_bytes())
    assert len(pages)==3 and "\n" in pages[0]
    chunk=chunks(pages,1,1)[0]
    raw=question().model_dump()
    raw.update(source_page=1,source_chunk_id=chunk.id,evidence_quote="先閱讀標題再整理段落重點")
    validate(raw,chunk,"single_choice","medium",[])


@pytest.mark.parametrize("short",["。","教材","引用文"])
def test_short_quote(short):
    raw=question().model_dump()
    raw["evidence_quote"]=short
    with pytest.raises(ValueError,match="過短"):
        validate(raw,SOURCE,"single_choice","medium",[])


def test_paragraph_sentence_and_overlong():
    text="第一段。\n\n第二段！第三段？後面長句必須切開"
    pieces=[p.text for p in chunks([text],1,1,8)]
    assert pieces[:2]==["第一段。","第二段！第三段？"]
    assert all(len(p)<=8 for p in pieces)

@pytest.mark.parametrize("model_id", [
    "deepseek/deepseek-v4.1-flash-1214", "google/gemini-2.5-flash", "qwen/qwen3-32b:free",
])
def test_custom_model_transport(monkeypatch, model_id):
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        if len(calls) == 1:
            return httpx.Response(422, json={"error": "response_format: extra inputs are not permitted"})
        return httpx.Response(200, json={"choices": [{"message": {"content": [
            {"type": "text", "text": "{}"}
        ]}}]})

    factory = openai.OpenAI
    monkeypatch.setattr(llm, "OpenAI", lambda **kw: factory(
        **kw, http_client=httpx.Client(transport=httpx.MockTransport(handle))))
    client = llm.CompatibleClient(api_key="test", model=model_id)
    with client.api:
        assert client.request("test", {}) == {}
    assert [call["model"] for call in calls] == [model_id, model_id]
    assert "response_format" not in calls[1]


@pytest.mark.parametrize("model_id", [" ", "自訂模型 ID"])
def test_invalid_explicit_model(model_id):
    with pytest.raises(llm.ServiceError, match="請輸入自訂模型 ID"):
        llm.CompatibleClient(api_key="test", model=model_id)
