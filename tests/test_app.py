from streamlit.testing.v1 import AppTest


def test_empty():
    app = AppTest.from_file("../app.py").run()
    assert not app.exception
    assert app.button[0].disabled
    assert app.info[0].value == "尚未上傳講義"

