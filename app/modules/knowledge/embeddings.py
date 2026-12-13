import os

from langchain_huggingface import HuggingFaceEmbeddings


def get_embedding_model():
    """Load a local, open-weight embedding model for ASTRA's RAG pipeline.

    The model is intentionally configurable. Changing this model requires
    rebuilding the Chroma collection because embedding dimensions and vector
    spaces are model-specific.
    """
    return HuggingFaceEmbeddings(
        model_name=os.getenv(
            "ASTRA_EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2",
        ),
        model_kwargs={"device": os.getenv("ASTRA_EMBEDDING_DEVICE", "cpu")},
        encode_kwargs={"normalize_embeddings": True},
    )
