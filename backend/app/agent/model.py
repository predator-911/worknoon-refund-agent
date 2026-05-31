from __future__ import annotations

import logging
import threading
from typing import Any

from ..config import MODEL_ID

logger = logging.getLogger(__name__)


class LocalModel:
    """Thread-safe singleton for asynchronous local Qwen loading and inference."""

    _instance: "LocalModel | None" = None
    _instance_lock = threading.Lock()

    def __new__(cls) -> "LocalModel":
        with cls._instance_lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance.status = "not_started"
                instance._pipeline = None
                instance._load_thread = None
                instance._load_lock = threading.Lock()
                instance._inference_lock = threading.Lock()
                cls._instance = instance
            return cls._instance

    def start_loading(self) -> None:
        if self.status != "not_started":
            return
        with self._load_lock:
            if self.status != "not_started":
                return
            self.status = "downloading"
            self._load_thread = threading.Thread(target=self._load, daemon=True, name="qwen-model-loader")
            self._load_thread.start()

    def _load(self) -> None:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

            device_map: Any = "auto" if torch.cuda.is_available() else "cpu"
            dtype = torch.float16 if torch.cuda.is_available() else torch.float32
            tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
            model = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=dtype, device_map=device_map)
            self._pipeline = pipeline("text-generation", model=model, tokenizer=tokenizer)
            self.status = "ready"
            logger.info("Local model is ready: %s", MODEL_ID)
        except Exception:
            self.status = "unavailable"
            logger.exception("Local model could not be loaded; deterministic responses remain available")

    def generate(self, system_prompt: str, required_response: str) -> str | None:
        """Generate optional local wording while preserving the deterministic policy response."""
        if self.status == "not_started":
            self.start_loading()
        if self.status != "ready" or self._pipeline is None:
            return None
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Return this required customer message verbatim:\n{required_response}"},
        ]
        try:
            with self._inference_lock:
                result = self._pipeline(messages, max_new_tokens=160, do_sample=False)
            generated = result[0]["generated_text"][-1]["content"].strip()
        except Exception:
            logger.exception("Local inference failed; using the deterministic response")
            return None
        # The deterministic response is authoritative. Reject wording that removes or mutates it.
        return generated if required_response in generated and len(generated) <= len(required_response) + 200 else None


model_loader = LocalModel()
