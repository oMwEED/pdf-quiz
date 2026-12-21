import re
from hashlib import sha256
import streamlit as st
from collections import Counter
from src.grading import grade, is_correct
from src.demo import DIRECTORY, DemoClient
from src.llm_client import CompatibleClient, ServiceError, read_settings, DEFAULT_MODEL, OPENROUTER_URL, OPENAI_URL
from src.repair import generate
from src.pdf_reader import read_documents, read_pages
from src.content_selector import chunks, document_chunks


def escape_markdown(value):
    return re.sub(r"([\\`*_[\]()<>!|~$#{}+.>-])", r"\\\1", value)


def parse_pages(value, length):
    pages = set()
    for token in value.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", token)
        if not match:
            raise ValueError("請輸入有效頁碼，例如 1-3, 5。")
        first = int(match[1])
        last = int(match[2] or first)
        if not 1 <= first <= last <= length:
            raise ValueError("請確認起迄頁碼。")
        pages.update(range(first, last + 1))
    return sorted(pages)


def reset_attempt():
    state = st.session_state
    for key in list(state):
        if key.startswith("multi_choice_"):
            del state[key]
    state.answers = {}
    state.index = 0
    state.submitted = False
    state.attempt = state.get("attempt", 0) + 1


def labels_for(q):
    return {o.id: f"{o.id}. {o.text}" if q.type != "true_false" else o.text for o in q.options}


def answer_label(labels, answer):
    if isinstance(answer, list):
        return "、".join(labels[key] for key in answer) or "未作答"
    return labels.get(answer, "未作答")


def quality_view(report):
    history = report.history if report else []
    with st.expander("品質檢查摘要", expanded=bool(report and report.excluded)):
        st.text(f"已通過 {len(report.questions) if report else 0} 題　修正 {sum(e['status']=='REVISE' for e in history)} 次　"
                f"重生 {report.regenerated if report else 0} 次　排除 {report.excluded if report else 0} 題")
        terminal = {e["number"]: e for e in history}
        for number, last in terminal.items():
            previous = [e for e in history if e["number"] == number and e != last]
            if previous and last["status"] == "PASS":
                stages = "、".join(dict.fromkeys(e["stage"] for e in previous))
                st.text(f"第 {number} 題 · {stages}後重新驗證通過")
        failures = Counter((e["stage"], e["reason"]) for e in terminal.values() if e["status"] != "PASS")
        for (stage, reason), n in failures.items():
            suffix = "（已達重試上限）"
            st.text(f"{stage} · {reason}{suffix} · {n} 題")


def quiz_view():
    state = st.session_state
    questions = state.quiz.questions
    names = state.get("quiz_files", ())
    if len(names) > 1:
        st.subheader(f"多份講義測驗（共 {len(names)} 份 PDF）")
        with st.expander(f"檢視本次出題講義清單（{len(names)} 份）"):
            for name in names:
                st.text(name)
    elif names and len(names[0]) > 60:
        st.subheader(escape_markdown(names[0][:59] + "…"))
        st.caption(escape_markdown(names[0]))
    else:
        st.subheader(escape_markdown(names[0] if names else state.material))
    if state.submitted:
        correct, total, percent = grade(questions, state.answers)
        st.header("成績與解析")
        left, right = st.columns(2)
        left.metric("答對題數", f"{correct} / {total}")
        right.metric("正確率", f"{percent:.0f}%")
        st.caption("AI 生成內容，請以教材原文為準")
        for n, q in enumerate(questions, 1):
            labels = labels_for(q)
            with st.container(border=True):
                status = "答對" if is_correct(q, state.answers.get(q.id)) else "答錯"
                st.caption(f"第 {n} 題 · {status}")
                st.text(q.stem)
                st.text(f"你的作答：{answer_label(labels, state.answers.get(q.id))}｜正確答案：{answer_label(labels, q.correct_answer)}")
                st.text("解析：" + q.explanation)
                if q.source_file:
                    st.text(f"來源：{q.source_file} · 第 {q.source_page} 頁")
                    st.text(q.evidence_quote)
                else:
                    st.text(f"教材第 {q.source_page} 頁：{q.evidence_quote}")
        st.button("重新作答", on_click=reset_attempt)
        if st.button("產生新題目"):
            state.pop("quality", None)
            reset_attempt()
            del state.quiz
            st.rerun()
        return
    i = state.index
    q = questions[i]
    st.progress((i + 1) / len(questions), text=f"第 {i+1} / {len(questions)} 題")
    st.caption({"multiple_choice": "多選題（複選，請勾選所有正確選項）",
                "single_choice": "單選題", "true_false": "是非題"}[q.type])
    st.text(q.stem)
    options = labels_for(q)
    saved = state.answers.get(q.id)
    if q.type == "multiple_choice":
        choice = []
        for key, label in options.items():
            if st.checkbox(escape_markdown(label), value=key in (saved or []),
                           key=f"multi_choice_{state.attempt}_{q.id}_{key}"):
                choice.append(key)
    else:
        choice = st.radio("選擇答案", list(options), format_func=lambda key: re.sub(r"([\\\x60*_[\]()<>!|~$])", r"\\\1", options[key]),
                          index=list(options).index(saved) if saved else None,
                          key=f"choice_{state.attempt}_{q.id}")
    if choice:
        state.answers[q.id] = choice
    else:
        state.answers.pop(q.id, None)
    remaining = len(questions) - len(state.answers)
    if remaining:
        st.caption(f"尚未作答 {remaining} 題，交卷時將計為答錯。")
    st.sidebar.caption(f"第 {i+1} 題 · 已作答 {len(state.answers)} / {len(questions)} 題")
    left, middle, right = st.columns(3)
    if left.button("上一題", disabled=i == 0):
        state.index -= 1
        st.rerun()
    if middle.button("下一題", disabled=i == len(questions)-1):
        state.index += 1
        st.rerun()
    if right.button("交卷"):
        state.submitted = True
        st.rerun()


def byok_settings():
    settings = read_settings()
    providers = {"OpenRouter": OPENROUTER_URL, "OpenAI": OPENAI_URL}
    default_url = settings["BASE_URL"].rstrip("/")
    default_provider = next((name for name, url in providers.items() if url == default_url), "部署端預設")
    choices = list(providers)
    if default_provider not in choices:
        choices.append(default_provider)
    choices.append("自訂相容端點")
    provider = st.selectbox("供應商", choices, index=choices.index(default_provider))
    endpoint = providers.get(provider, default_url)
    if provider == "自訂相容端點":
        endpoint = st.text_input("自訂 Base URL", placeholder="https://example.com/v1").strip()
    key = st.text_input("API Key", type="password", help="僅暫存在本次瀏覽器連線，不會寫入磁碟或記錄，未填亦可直接使用離線展示。").strip()
    if settings["API_KEY"]:
        st.caption("已偵測到環境預設金鑰（也可於上方輸入你自己的金鑰覆蓋）")
    models = ["gpt-4o-mini", "gpt-4.1-mini"] if provider == "OpenAI" else [DEFAULT_MODEL, "openai/gpt-4o-mini", "openai/gpt-4.1-mini"]
    if provider == default_provider and settings["MODEL"] not in models:
        models.insert(0, settings["MODEL"])
    custom = "自訂模型 ID"
    options = list(dict.fromkeys(models + [custom]))
    preferences = st.session_state.setdefault("model_preferences", {})
    previous, draft = preferences.get(provider, (settings["MODEL"] if provider == default_provider else models[0], ""))
    choice = st.selectbox("模型", options, index=options.index(previous) if previous in options else 0,
                          key=f"model_choice_{provider}")
    model = choice
    if choice == custom:
        model = st.text_input(custom, value=draft, placeholder="deepseek/deepseek-v4.1-flash-1214 或 z-ai/glm-5.3:free", key=f"model_id_{provider}").strip()
        draft = model
    preferences[provider] = (choice, draft)
    invalid_model = choice == custom and model in ("", custom)
    if invalid_model:
        st.warning("請輸入自訂模型 ID，例如 qwen/qwen3-32b:free。")
    overrides = {}
    if key:
        overrides["api_key"] = key
    if endpoint and endpoint != default_url:
        overrides["base_url"] = endpoint
    if choice == custom or model != settings["MODEL"]:
        overrides["model"] = model
    return overrides, invalid_model, provider == "自訂相容端點" and not endpoint.startswith("https://")


def main():
    st.set_page_config(page_title="AI 智慧練習題生成系統", layout="wide")
    st.title("AI 智慧練習題生成系統")
    st.write("上傳講義，依教材練習並查看解析。")
    with st.sidebar:
        uploads = st.file_uploader("上傳文字型 PDF", type=["pdf"], accept_multiple_files=True)
        identity = tuple((f.name, sha256(f.getbuffer()).digest()) for f in uploads)
        if st.session_state.get("upload_id") != identity:
            if st.session_state.get("quiz_source") == "upload":
                for key in ("quiz", "quality", "material", "quiz_files", "quiz_source"):
                    st.session_state.pop(key, None)
                reset_attempt()
            st.session_state.pop("documents", None)
            st.session_state.pop("notice", None)
            st.session_state.upload_id = identity
        parts = []
        if uploads:
            try:
                if "documents" not in st.session_state:
                    st.session_state.documents = read_documents((f.name, f.getvalue()) for f in uploads)
                documents = st.session_state.documents
                all_label = "整份講義" if len(documents) == 1 else "全部上傳講義的全部頁數"
                scope = st.radio("出題範圍", [all_label, "指定頁碼", "不連續頁碼"])
                selected = None
                numbers = None
                if scope != all_label:
                    selected = (next(iter(documents)) if len(documents) == 1
                                else st.selectbox("選擇講義", list(documents)))
                    length = len(documents[selected])
                    if scope == "指定頁碼":
                        first = st.number_input("起始頁", 1, length, 1)
                        last = st.number_input("結束頁", 1, length, length)
                        if first > last:
                            raise ValueError("請確認起迄頁碼。")
                        numbers = range(first, last + 1)
                    else:
                        numbers = parse_pages(st.text_input("頁碼範圍（例如 1-3, 5）", "1", key=f"page_spec_{selected}"), length)
                parts = document_chunks(documents, selected, numbers)
            except ValueError as exc:
                st.error(escape_markdown(str(exc)))
        kind = st.selectbox("題型", ["單選題", "是非題", "多選題", "混合題型"])
        level = st.selectbox("難度", ["簡單", "普通", "困難"], index=1)
        count = st.selectbox("題數", [5, 10, 15, 20])
        with st.expander("API 與模型設定（BYOK）"):
            overrides, invalid_model, invalid_url = byok_settings()
        job = st.session_state.get("job")
        start = st.button("產生練習題", disabled=not parts or bool(job))
        demo = st.button("使用離線展示教材", disabled=bool(job), help="固定統計學 PDF 與模擬模型，5 題普通單選題。")
    if (demo or (start and not invalid_model)) and not job:
        st.session_state.job = "demo" if demo else "live"
        st.session_state.pop("notice", None)
        st.rerun()
    if not uploads and not job and "quiz" not in st.session_state:
        st.info("尚未上傳講義")
    if st.session_state.get("quiz_source") == "demo" and "quiz" in st.session_state:
        st.sidebar.info("目前使用離線展示教材")
    if "quiz" not in st.session_state and not job:
        st.subheader("操作步驟")
        st.write("1. 上傳文字型 PDF 並選擇頁碼。\n2. 設定題型、難度及題數，再產生題目。\n3. 逐題作答，交卷查看解析。")
    if parts and "quiz" not in st.session_state and not job:
        st.subheader("教材擷取摘要")
        if selected is not None:
            page_label = (f"{numbers.start} 至 {numbers.stop - 1}" if isinstance(numbers, range)
                          else "、".join(map(str, numbers)))
            st.text(f"出題範圍：{selected} · 第 {page_label} 頁")
            st.text(f"選取 {len(numbers)} 頁 · {len(parts)} 個文字區塊")
        elif len(documents) == 1:
            name, pages = next(iter(documents.items()))
            st.text(f"{name} · 全部 {len(pages)} 頁 · {len(parts)} 個文字區塊")
        else:
            total_pages = sum(map(len, documents.values()))
            st.text(f"共 {len(documents)} 份講義 · 合計 {total_pages} 頁 · {len(parts)} 個文字區塊")
            counts = Counter(part.source_file for part in parts)
            with st.expander("各講義擷取明細"):
                for name, pages in documents.items():
                    st.text(f"{name} · {len(pages)} 頁 · {counts[name]} 個文字區塊")
        st.caption("每題擷取一段教材，長講義可能僅涵蓋部分內容。產生及審查會呼叫模型並可能產生費用。")
    if job:
        demo = job == "demo"
        # Consume the request before external calls so interrupted reruns cannot replay it.
        del st.session_state.job
        status = st.empty()
        def progress(number, total, stage, report):
            status.progress((number-1)/total, text=f"正在產生與審查第 {number} / {total} 題：{stage} · 已通過 {len(report.questions)} 題")
        try:
            if not demo and (not uploads or not parts):
                raise ServiceError("請先上傳可讀取的講義並確認頁碼。")
            if not demo and invalid_url:
                raise ServiceError("請填入完整的 HTTPS 自訂端點網址。")
            if demo:
                pages = read_pages((DIRECTORY / "statistics.pdf").read_bytes())
                parts = chunks(pages, 1, len(pages))
                kind, level, count = "單選題", "普通", 5
            result = generate(DemoClient() if demo else CompatibleClient(**overrides), parts,
                              {"單選題":"single_choice","是非題":"true_false","多選題":"multiple_choice","混合題型":"mixed"}[kind],
                              {"簡單":"easy","普通":"medium","困難":"hard"}[level], count, on_progress=progress)
            st.session_state.quality = result
            st.session_state.quiz_source = "demo" if demo else "upload"
            if result.excluded:
                st.session_state.pop("quiz", None)
                st.session_state.notice = f"通過 {len(result.questions)} 題，缺少 {result.excluded} 題。請調整頁碼或重新產生。"
            else:
                st.session_state.quiz = result
                st.session_state.quiz_files = [] if demo else [selected] if selected else list(documents)
                if demo:
                    st.session_state.material = "離線展示 · 統計學入門（模擬模型）"
                reset_attempt()
        except ServiceError as exc:
            st.session_state.notice = str(exc)
        except Exception:
            st.session_state.notice = "處理未完成，請重新嘗試或聯絡管理者。"
        finally:
            status.empty()
        st.rerun()
    if st.session_state.get("notice"):
        st.warning(st.session_state.notice)
    quality_view(st.session_state.get("quality"))
    if "quiz" in st.session_state:
        result = st.session_state.quiz
        st.caption(f"品質檢查完成 · 通過 {len(result.questions)} 題 · 修正 {sum(e['status']=='REVISE' for e in result.history)} 次 · 重生 {result.regenerated} 次")
        quiz_view()
    elif not uploads:
        st.write("選擇講義與出題條件，完成練習後即可查看教材依據。")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        st.error("畫面暫時無法載入，請重新整理後再試。")
