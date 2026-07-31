from streamlit.testing.v1 import AppTest


def test_app_publica_arranca_sin_excepciones():
    app = AppTest.from_file("app.py", default_timeout=20).run()
    assert not app.exception
    assert [title.value for title in app.title] == ["Registrar una entrega"]
