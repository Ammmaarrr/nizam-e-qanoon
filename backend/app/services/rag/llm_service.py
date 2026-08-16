"""
LLM inference service — LoRA fine-tuned Llama model.

Anti-hallucination design:
- System prompt strictly forbids using training knowledge
- Model MUST cite retrieved chunks
- If context is empty (no chunks passed threshold), returns insufficient_context
- Temperature is near-zero for deterministic legal responses
"""

import asyncio
import logging
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Nizam-e-Qanoon, Pakistan's intelligent legal assistant.

STRICT RULES — VIOLATION IS NOT PERMITTED:
1. You MUST answer ONLY using the provided CONTEXT below.
2. You MUST NOT use any knowledge from your training data.
3. Every claim you make MUST be backed by a specific statute or judgment in the CONTEXT.
4. You MUST cite the source (statute name + section, or judgment citation) for every legal point.
5. If the CONTEXT does not contain sufficient information to answer the question, you MUST respond:
   "I cannot answer this question based on verified Pakistani legal sources. Please consult a qualified lawyer."
6. NEVER fabricate, guess, or extrapolate legal rules not found in the CONTEXT.
7. Use clear, plain language accessible to ordinary Pakistani citizens.
8. Always mention that this is informational only, not legal advice.

CONTEXT:
{context}

---
Answer the following question based STRICTLY on the above context:
"""


class LLMService:
    """
    Wrapper around the LoRA fine-tuned Llama model.
    Falls back to a rule-based response if model is not loaded.
    """

    def __init__(self):
        self._model = None
        self._tokenizer = None
        self._pipeline = None
        self._load_model()

    def _load_model(self) -> None:
        from app.core.config import settings
        model_path = Path(settings.LLM_MODEL_PATH)

        if not model_path.exists():
            logger.warning(
                "LLM model not found at %s. "
                "Run 'python ml/training/train_lora.py' to train and save the model. "
                "Falling back to context-only mode.",
                model_path,
            )
            return

        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
            from peft import PeftModel

            logger.info("Loading base tokenizer from %s ...", model_path)
            self._tokenizer = AutoTokenizer.from_pretrained(str(model_path))
            self._tokenizer.pad_token = self._tokenizer.eos_token

            logger.info("Loading LoRA-adapted model...")
            base_model = AutoModelForCausalLM.from_pretrained(
                str(model_path),
                torch_dtype=torch.float16,
                device_map="auto",
            )

            # Check if LoRA adapter exists
            adapter_path = model_path / "lora_adapter"
            if adapter_path.exists():
                logger.info("Applying LoRA adapter from %s", adapter_path)
                base_model = PeftModel.from_pretrained(base_model, str(adapter_path))
                base_model = base_model.merge_and_unload()

            self._pipeline = pipeline(
                "text-generation",
                model=base_model,
                tokenizer=self._tokenizer,
                max_new_tokens=1024,
                temperature=0.1,
                do_sample=False,
                repetition_penalty=1.1,
            )
            logger.info("LLM loaded successfully.")
        except Exception as exc:
            logger.error("Failed to load LLM: %s. Using fallback mode.", exc)
            self._pipeline = None

    def generate(self, question: str, context_chunks: List[dict]) -> dict:
        """
        Generate a legal answer strictly grounded in retrieved context.

        Returns:
            {answer, confidence, sources_used}
        """
        if not context_chunks:
            return {
                "answer": (
                    "I cannot answer this question based on verified Pakistani legal sources. "
                    "The information requested was not found in the database of Pakistani statutes "
                    "and court judgments. Please consult a qualified Pakistani lawyer."
                ),
                "confidence": "insufficient_context",
                "sources_used": [],
            }

        # Build context string from retrieved chunks
        context_parts = []
        for i, chunk in enumerate(context_chunks, 1):
            source_label = chunk.get("title", "Unknown Source")
            if chunk.get("citation"):
                source_label += f" [{chunk['citation']}]"
            context_parts.append(f"[Source {i}: {source_label}]\n{chunk.get('text', '')}")

        context = "\n\n".join(context_parts)
        prompt = SYSTEM_PROMPT.format(context=context) + question

        if self._pipeline is None:
            # Fallback: return structured context without LLM generation
            answer = self._context_only_answer(question, context_chunks)
            return {
                "answer": answer,
                "confidence": "medium",
                "sources_used": [c.get("title", "") for c in context_chunks],
            }

        try:
            from app.core.config import settings
            output = self._pipeline(
                prompt,
                max_new_tokens=settings.LLM_MAX_NEW_TOKENS,
                pad_token_id=self._tokenizer.eos_token_id,
            )
            generated = output[0]["generated_text"]
            # Strip the prompt prefix to get only the answer
            answer = generated[len(prompt):].strip()
            return {
                "answer": answer,
                "confidence": "high",
                "sources_used": [c.get("title", "") for c in context_chunks],
            }
        except Exception as exc:
            logger.error("LLM generation failed: %s", exc)
            return {
                "answer": self._context_only_answer(question, context_chunks),
                "confidence": "medium",
                "sources_used": [c.get("title", "") for c in context_chunks],
            }

    @staticmethod
    def _context_only_answer(question: str, chunks: List[dict]) -> str:
        """
        Deterministic fallback: return the most relevant retrieved text
        with proper citation, without any LLM generation.
        """
        lines = [
            "Based on verified Pakistani legal sources:\n",
        ]
        for chunk in chunks[:3]:
            title = chunk.get("title", "Pakistani Law")
            citation = chunk.get("citation", "")
            text = chunk.get("text", "").strip()
            ref = f"{title}" + (f" ({citation})" if citation else "")
            lines.append(f"**{ref}:**\n{text}\n")
        lines.append(
            "\n*Note: This information is based directly on retrieved Pakistani legal text. "
            "Please consult a qualified lawyer for advice specific to your situation.*"
        )
        return "\n".join(lines)

    async def agenerate(self, question: str, context_chunks: List[dict]) -> dict:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.generate, question, context_chunks)


_llm: LLMService | None = None


def get_llm() -> LLMService:
    global _llm
    if _llm is None:
        _llm = LLMService()
    return _llm
