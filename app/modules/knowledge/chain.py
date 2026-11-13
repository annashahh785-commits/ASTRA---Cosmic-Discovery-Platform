
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import (
    RunnableParallel,
    RunnablePassthrough,
    RunnableLambda,
    RunnableBranch
)
from langchain_core.output_parsers import StrOutputParser


INSUFFICIENT_EVIDENCE = (
    "I couldn't find sufficient scientific evidence in ASTRA's "
    "knowledge base to answer this question reliably. "
    "Try asking about another space-science topic or a more specific question."
)


def format_documents(documents):
    formatted_documents = []

    for document in documents:
        source = document.metadata.get(
            "source_title",
            "Unknown source"
        )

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
            "url": document.metadata.get("source_url")
        }

        if source not in sources:
            sources.append(source)

    return sources


def format_evidence(documents):
    return [
        {
            "content": document.page_content,
            "source": document.metadata.get("source_title"),
            "url": document.metadata.get("source_url")
        }
        for document in documents
    ]


def has_evidence(data):
    return bool(data["documents"])


def create_investigation_chain(retriever):
    load_dotenv()

    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )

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
                "context": format_documents(data["documents"])
            }
        )
        | RunnableParallel(
            {
                "answer": answer_chain,
                "documents": RunnableLambda(
                    lambda data: data["documents"]
                )
            }
        )
        | RunnableLambda(
            lambda data: {
                "answer": data["answer"],
                "sources": format_sources(data["documents"]),
                "evidence": format_evidence(data["documents"])
            }
        )
    )

    insufficient_evidence = RunnableLambda(
        lambda data: {
            "answer": INSUFFICIENT_EVIDENCE,
            "sources": [],
            "evidence": []
        }
    )

    chain = (
        RunnableParallel(
            {
                "documents": retriever,
                "question": RunnablePassthrough()
            }
        )
        | RunnableBranch(
            (
                lambda data: not has_evidence(data),
                insufficient_evidence
            ),
            process_documents
        )
    )

    return chain
