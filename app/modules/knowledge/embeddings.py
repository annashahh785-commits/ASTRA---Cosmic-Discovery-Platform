import math
import os
from typing import List

from huggingface_hub import InferenceClient
from langchain_core.embeddings import Embeddings


class HuggingFaceInferenceEmbeddings(Embeddings):
    """Generate embeddings through Hugging Face's routed inference API."""

    def __init__(self, model_name: str, token: str, timeout: int = 60):
        self.model_name = model_name
        # Do not pin hf-inference: let the Hub router select a provider
        # that currently serves this feature-extraction model.
        self.client = InferenceClient(
            api_key=token,
            timeout=timeout,
        )

    @staticmethod
    def _to_vectors(result, expected_count: int) -> List[List[float]]:
        if hasattr(result, "tolist"):
            result = result.tolist()

        if not isinstance(result, list) or not result:
            raise RuntimeError("Hugging Face returned an empty embedding response.")

        # Handle token-level output [batch, tokens, dimensions] by mean pooling.
        if (
            isinstance(result[0], list)
            and result[0]
            and isinstance(result[0][0], list)
        ):
            pooled = []
            for token_vectors in result:
                if not token_vectors:
                    raise RuntimeError("Hugging Face returned an empty token embedding.")
                dimensions = len(token_vectors[0])
                pooled.append([
                    sum(float(token[dimension]) for token in token_vectors) / len(token_vectors)
                    for dimension in range(dimensions)
                ])
            result = pooled

        if result and isinstance(result[0], (int, float)):
            result = [result]

        if len(result) != expected_count:
            raise RuntimeError(
                "Hugging Face returned an unexpected number of embeddings: "
                f"expected {expected_count}, received {len(result)}."
            )

        # Normalize locally instead of passing provider-specific normalize flags.
        vectors = []
        for vector in result:
            values = [float(value) for value in vector]
            norm = math.sqrt(sum(value * value for value in values))
            if norm == 0:
                raise RuntimeError("Hugging Face returned a zero-length embedding.")
            vectors.append([value / norm for value in values])
        return vectors

    def _embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        try:
            result = self.client.feature_extraction(
                texts,
                model=self.model_name,
                truncate=True,
            )
        except Exception as exc:
            raise RuntimeError(
                "Hugging Face feature-extraction failed for "
                f"'{self.model_name}': {type(exc).__name__}: {exc}"
            ) from exc

        return self._to_vectors(result, len(texts))

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._embed([text])[0]


def get_embedding_model():
    """Create the hosted embedding client used by ASTRA's RAG pipeline."""
    token = os.getenv("HUGGINGFACEHUB_API_TOKEN") or os.getenv("HF_TOKEN")
    if not token:
        raise RuntimeError(
            "HUGGINGFACEHUB_API_TOKEN (or HF_TOKEN) is required for embeddings."
        )

    return HuggingFaceInferenceEmbeddings(
        model_name=os.getenv(
            "ASTRA_EMBEDDING_MODEL",
            "BAAI/bge-small-en-v1.5",
        ),
        token=token,
        timeout=int(os.getenv("HF_EMBEDDING_TIMEOUT", "60")),
    )
