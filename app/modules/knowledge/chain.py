import os

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import (
    RunnableParallel,
    RunnablePassthrough,
    RunnableLambda,
    RunnableBranch,
)
from langchain_core.output_parsers import StrOutputParser


INSUFFICIENT_EVIDENCE = (
    "I couldn't find sufficient scientific evidence in ASTRA's "
    "knowledge base to answer this question reliably. "
    "Try asking about another space-science topic or a more specific question."
)


def get_chat_model():
    """Return the configured open-weight chat model.

    Hugging Face's current OpenAI-compatible router is used for production.
    The OpenAI-compatible client library does not require an OpenAI API key;
    the Hugging Face inference token authenticates the request.
    """
    load_dotenv()
    provider = os.getenv("ASTRA_LLM_PROVIDER", "huggingface").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            temperature=0,
        )

    if provider == "huggingface":
        from langchain_openai import ChatOpenAI

        token = os.getenv("HUGGINGFACEHUB_API_TOKEN") or os.getenv("HF_TOKEN")
        if not token:
            raise RuntimeError(
                "Set HUGGINGFACEHUB_API_TOKEN for hosted Hugging Face inference, "
                "or set ASTRA_LLM_PROVIDER=ollama for local development."
            )

        return ChatOpenAI(
            base_url="https://router.huggingface.co/v1",
            api_key=token,
            model=os.getenv(
                "HF_MODEL_ID",
                "Qwen/Qwen2.5-7B-Instruct",
            ),
            temperature=0,
            max_tokens=int(os.getenv("HF_MAX_NEW_TOKENS", "700")),
        )

    raise ValueError(
        "Unsupported ASTRA_LLM_PROVIDER. Choose 'huggingface' or 'ollama'."
    )


def format_documents(documents):
    formatted_documents = []

    for document in documents:
        source = document.metadata.get("source_title", "Unknown source")
        formatted_documents.append(
            f"Source: {source}\n"
            f"Scientific content: {document.page_content}"
        )

    return "\n\n".join(formatted_documents)


def format_sources(documents):
    sources = []
    for document in documents:
        source = {
            "organization": document.metadata.get("organization"),
            "title": document.metadata.get("source_title"),
            "url": document.metadata.get("source_url"),
        }
        if source not in sources:
            sources.append(source)
    return sources


def format_evidence(documents):
    return [
        {
            "content": document.page_content,
            "source": document.metadata.get("source_title"),
            "url": document.metadata.get("source_url"),
        }
        for document in documents
    ]


def has_evidence(data):
    return bool(data["documents"])


def create_investigation_chain(retriever):
    llm = get_chat_model()

    prompt = ChatPromptTemplate.from_template("""
    You are ASTRA, a scientific astronomy investigation assistant.

    Your purpose is to explain astronomy and space science using
    reliable scientific evidence.

    Rules:
    1. Use the provided scientific evidence as your primary basis.
    2. Never invent scientific facts or unsupported explanations.
    3. Distinguish confirmed scientific facts from hypotheses.
    4. If the evidence does not support an answer, clearly say so.
    5. Explain scientific concepts accurately and clearly.
    6. Never claim that a source supports something it does not.
    7. You may discuss different space-science domains, but do not
       pretend that information is supported when it is absent
       from the retrieved evidence.

    Scientific evidence:
    {context}

    User question:
    {question}

    Provide a clear, evidence-based answer.
    """)

    answer_chain = prompt | llm | StrOutputParser()

    process_documents = (
        RunnableLambda(
            lambda data: {
                "question": data["question"],
                "documents": data["documents"],
                "context": format_documents(data["documents"]),
            }
        )
        | RunnableParallel(
            {
                "answer": answer_chain,
                "documents": RunnableLambda(lambda data: data["documents"]),
            }
        )
        | RunnableLambda(
            lambda data: {
                "answer": data["answer"],
                "sources": format_sources(data["documents"]),
                "evidence": format_evidence(data["documents"]),
            }
        )
    )

    insufficient_evidence = RunnableLambda(
        lambda data: {
            "answer": INSUFFICIENT_EVIDENCE,
            "sources": [],
            "evidence": [],
        }
    )

    return (
        RunnableParallel(
            {
                "documents": retriever,
                "question": RunnablePassthrough(),
            }
        )
        | RunnableBranch(
            (lambda data: not has_evidence(data), insufficient_evidence),
            process_documents,
        )
    )
