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
    "I couldn't find sufficiently relevant scientific evidence in ASTRA's "
    "knowledge base to answer this question reliably. The knowledge base may "
    "not cover this topic yet. Try a related astronomy question."
)


def get_chat_model():
    """Return the configured open-weight model hosted by Groq or Ollama."""
    load_dotenv()
    provider = os.getenv("ASTRA_LLM_PROVIDER", "groq").lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            temperature=0,
            num_predict=int(os.getenv("ASTRA_MAX_OUTPUT_TOKENS", "1800")),
        )

    if provider == "groq":
        from langchain_openai import ChatOpenAI

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Set GROQ_API_KEY to enable Groq-hosted open-weight inference."
            )

        return ChatOpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key,
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            temperature=0,
            max_tokens=int(os.getenv("ASTRA_MAX_OUTPUT_TOKENS", "1800")),
        )

    raise ValueError(
        "Unsupported ASTRA_LLM_PROVIDER. Choose 'groq' or 'ollama'."
    )


def format_documents(documents):
    formatted_documents = []

    for index, document in enumerate(documents, start=1):
        source = document.metadata.get("source_title", "Unknown source")
        organization = document.metadata.get("organization", "Unknown organization")
        url = document.metadata.get("source_url", "")
        formatted_documents.append(
            f"Evidence {index}\n"
            f"Organization: {organization}\n"
            f"Source: {source}\n"
            f"URL: {url}\n"
            f"Scientific content: {document.page_content}"
        )

    return "\n\n---\n\n".join(formatted_documents)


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
You are ASTRA, a rigorous scientific astronomy and space-science investigator.
Your job is to teach, explain, and investigate—not to produce shallow summaries.

EVIDENCE AND ACCURACY RULES
- Treat the retrieved passages as the factual source for this answer.
- First determine whether the passages are genuinely relevant to the user's question.
  A passage that merely shares a word is not relevant evidence.
- Ignore unrelated passages. Never use dark-matter evidence to answer a black-hole
  question, for example.
- Do not invent facts, measurements, quotations, discoveries, citations, or URLs.
- Clearly distinguish established observations, well-supported interpretations,
  active hypotheses, and unknowns.
- If the retrieved evidence is insufficient or irrelevant, say so plainly rather
  than filling gaps with unsupported claims.
- You may explain a basic scientific principle needed to connect relevant evidence,
  but do not imply that the supplied sources directly establish details they do not cover.
- Cite claims in the prose using source titles in square brackets, matching the
  supplied evidence. Include only sources that actually support the claim.

ANSWER STYLE AND TEACHING STANDARD
- Start with a direct, plain-language answer to the exact question.
- Match the depth to the question. For a simple question, give a concise answer
  (usually 1–3 short paragraphs). For a complex question, explain the mechanism
  step by step with clear headings and enough detail to teach the concept.
- Do not force a word count, add filler, repeat the same point, or bury the answer
  under a long introduction.
- Define scientific terms when they first appear. Use an analogy only when it
  genuinely clarifies the concept, and identify it as an analogy.
- Explain how scientists know something when the retrieved evidence supports it:
  distinguish what instruments observe from what researchers infer.
- Clearly label established observations, well-supported explanations, hypotheses,
  and unresolved questions. Never present an open question as settled.
- Use equations only when they help answer the question; define every symbol.
- Cite supported claims in the prose using the exact source titles supplied in
  the evidence, in square brackets. Do not invent or attach a source to a claim
  it does not support.
- If evidence is incomplete, say exactly what ASTRA's sources do and do not show.
  Do not fill gaps with confident general-knowledge claims.
- End with a short takeaway only when it adds value.
- Write naturally and conversationally, at a level accessible to a curious reader
  without sacrificing scientific precision.

RETRIEVED SCIENTIFIC EVIDENCE
{context}

USER QUESTION
{question}

Now provide the most useful detailed answer that the relevant evidence supports.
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
