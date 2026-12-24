from types import SimpleNamespace
from unittest.mock import MagicMock
from .charts import Brief, dashboard_plan


def test_missing_measure():
    plan = dashboard_plan(["month", "order_id"], Brief(prompt="monthly sales"))
    assert not plan["panels"]
    assert "No recognized" in plan["notes"][0]


def test_ai_unknown_column(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "testing")
    client = MagicMock()
    monkeypatch.setattr("openai.OpenAI", client)
    complete = client.return_value.__enter__.return_value.chat.completions.create
    content = '{"charts":[{"x":"month","y":"fake","method":"Sum"},{"x":"month","y":"sales","method":"Sum"}]}'
    complete.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content=content))]
    plan = dashboard_plan(["month", "sales"], Brief(prompt="monthly sales", ai=True))
    assert [p.y for p in plan["panels"]] == ["sales"]
