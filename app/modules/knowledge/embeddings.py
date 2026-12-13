import os
from typing import List

import requests
from langchain_core.embeddings import Embeddings


class HuggingFaceInferenceEmbeddings(Embeddings):
    """Generate embeddings through Hugging Face's hosted feature-extraction API.

    This avoids downloading and initializing an embedding model inside a
    short-lived Vercel serverless function.
    """

    def __init__(self, model_name: str, token: str, timeout: int = 60):
        self.model_name = model_name
        self.token = token
        self.timeout = timeout
        self.endpoint = (
            "https://router.huggingface.co/hf-inference/models/"
            f"{model_name}/pipeline/feature-extraction"
        )

    def _embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        response = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            json={"inputs": texts},
            timeout=self.timeout,
        )

        if not response.ok:
            detail = response.text[:1000]
            raise RuntimeError(
                "Hugging Face embedding request failed "
                f"({response.status_code}): {detail}"
            )

        vectors = response.json()

        # Sentence-embedding models normally return one vector per input.
        # Some feature-extraction backends return token vectors; mean-pool
        # those token vectors to produce one vector per input.
        if (
            isinstance(vectors, list)
            and vectors
            and isinstance(vectors[0], list)
            and vectors[0]
            and isinstance(vectors[0][0], list)
        ):
            pooled = []
            for token_vectors in vectors:
                if not token_vectors:
                    raise RuntimeError("Hugging Face returned an empty token embedding.")
                dimensions = len(token_vectors[0])
                pooled.append([
                    sum(float(token[dimension]) for token in token_vectors) / len(token_vectors)
                    for dimension in range(dimensions)
                ])
            vectors = pooled

        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise RuntimeError(
                "Hugging Face returned an unexpected embedding response shape."
            )

        return [[float(value) for value in vector] for vector in vectors]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._embed([text])[0]


def get_embedding_model():
    """Create a hosted open-weight embedding client for serverless deployment."""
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
