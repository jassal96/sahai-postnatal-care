import sys
from app.services.shap_service import shap_top_factors


def test_unavailable_explainer_does_not_invent_attributions(monkeypatch):
    monkeypatch.setitem(sys.modules, "shap", None)
    prediction = {"risk_level": "sample", "probabilities": {"sample": 1.0},
                  "model": None, "vector": None}
    assert shap_top_factors({}, prediction) == []
