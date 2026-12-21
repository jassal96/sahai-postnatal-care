from app.models.risk_model import FEATURE_LABELS, FEATURE_ORDER, get_risk_model


def _plain(feature: str, impact: float) -> str:
    name = FEATURE_LABELS.get(feature, feature.replace("_", " "))
    if impact == 0:
        return f"Your {name} had no measured effect on this class score."
    if impact > 0:
        return f"Your {name} increased the model score for the predicted class."
    return f"Your {name} reduced the model score for the predicted class."


def shap_top_factors(features: dict, prediction: dict, top_k: int = 3) -> list[dict]:
    """Return top SHAP contributions toward the predicted class.

    An empty list means the model could not be explained.
    """
    model = prediction["model"]
    x = prediction["vector"]
    class_names = list(prediction["probabilities"].keys())
    predicted = prediction["risk_level"]
    class_index = class_names.index(predicted)

    values = None
    try:
        import shap

        explainer = shap.TreeExplainer(model)
        sv = explainer.shap_values(x)
        if isinstance(sv, list):
            values = sv[class_index][0]
        else:
            # shap >= 0.46 may return (n, features, classes)
            arr = sv.values if hasattr(sv, "values") else sv
            if getattr(arr, "ndim", 0) == 3:
                values = arr[0, :, class_index]
            else:
                values = arr[0]
    except Exception:
        values = None

    import math
    if values is None or len(values) != len(FEATURE_ORDER):
        return []
    if not all(math.isfinite(float(v)) for v in values):
        return []

    pairs = []
    for feat, val in zip(FEATURE_ORDER, values):
        impact = float(val)
        pairs.append(
            {
                "feature": feat,
                "impact": abs(impact),
                "signed_impact": impact,
                "direction": "increases_class_score" if impact > 0 else ("decreases_class_score" if impact < 0 else "neutral"),
                "plain_language": _plain(feat, impact),
            }
        )
    pairs.sort(key=lambda p: p["impact"], reverse=True)
    top = []
    for p in pairs[:top_k]:
        top.append(
            {
                "feature": p["feature"],
                "impact": round(p["impact"], 4),
                "direction": p["direction"],
                "plain_language": p["plain_language"],
            }
        )
    return top


def technical_shap(features: dict, prediction: dict, factors=None) -> dict:
    if factors is None:
        factors = shap_top_factors(features, prediction, top_k=6)
    return {
        "model_version": get_risk_model().version,
        "predicted_class": prediction["risk_level"],
        "probabilities": prediction["probabilities"],
        "factors": factors,
        "note": "SHAP explains the predicted class score." if factors else "Explanation unavailable.",
    }
