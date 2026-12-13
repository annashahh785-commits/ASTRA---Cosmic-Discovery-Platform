import os

from langchain_community.embeddings import FastEmbedEmbeddings


def get_embedding_model():
    """Load a lightweight open-weight embedding model.

    The model is configurable. Changing it requires rebuilding the Chroma
    collection because vector spaces are model-specific.
    """
    return FastEmbedEmbeddings(
        model_name=os.getenv(
            "ASTRA_EMBEDDING_MODEL",
            "BAAI/bge-small-en-v1.5",
        ),
        max_length=512,
        threads=int(os.getenv("ASTRA_EMBEDDING_THREADS", "2")),
        batch_size=32,
    )
