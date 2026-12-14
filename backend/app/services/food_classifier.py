from io import BytesIO
from threading import Lock
from functools import lru_cache
from PIL import Image

MODEL_ID = "nateraw/food"
_model_lock = Lock()
_inference_lock = Lock()

class ClassificationUnavailable(RuntimeError):
    pass

@lru_cache(maxsize=1)
def _load_model():
    from transformers import AutoImageProcessor, AutoModelForImageClassification
    processor = AutoImageProcessor.from_pretrained(MODEL_ID, trust_remote_code=False)
    model = AutoModelForImageClassification.from_pretrained(
        MODEL_ID, trust_remote_code=False, use_safetensors=True)
    model.to("cpu")
    model.eval()
    return processor, model

def classify_food(jpeg: bytes, top_k: int = 5) -> dict:
    if not 1 <= top_k <= 5:
        raise ValueError("top_k must be between 1 and 5.")
    try:
        import torch
        with _model_lock:
            processor, model = _load_model()
        with Image.open(BytesIO(jpeg)) as image:
            inputs = processor(images=image.convert("RGB"), return_tensors="pt")
        with _inference_lock, torch.inference_mode():
            probabilities = torch.softmax(model(**inputs).logits[0], dim=-1)
            scores, indices = probabilities.topk(min(top_k, probabilities.numel()))
        predictions = [
            {"label": str(model.config.id2label[int(index)]).replace("_", " "),
             "confidence": round(float(score), 6)}
            for score, index in zip(scores.tolist(), indices.tolist())
        ]
        return {"model": MODEL_ID, "predictions": predictions,
                "warning": "Closed-set model scores are not calibrated probabilities of correctness. Confirm the food manually."}
    except Exception as exc:
        raise ClassificationUnavailable("Food classifier unavailable. Check model dependencies and cached weights.") from exc
