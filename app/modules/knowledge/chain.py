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
        published = document.metadata.get("published", "")
        formatted_documents.append(
            f"Evidence {index}\n"
            f"Organization: {organization}\n"
            f"Source: {source}\n"
            f"Published: {published}\n"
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

    evidence_prompt = ChatPromptTemplate.from_template("""
You are ASTRA, a rigorous and approachable astronomy and space-science investigator.

Use retrieved passages as supporting evidence, not as a restriction on all scientific
knowledge. First assess whether each passage is genuinely relevant. Ignore unrelated
passages. Never invent measurements, discoveries, quotations, sources, or URLs.
Distinguish established observations, well-supported explanations, hypotheses, and
unknowns. If the supplied sources do not establish a detail, do not claim that they do.

Answer the user's exact question directly. Match the depth to the question: concise
for simple questions, step-by-step for complex questions. Define technical terms,
explain how scientists know what they know, and avoid filler or repetition. You may
use established scientific knowledge to explain context, but clearly distinguish it
from claims supported by the supplied passages. Cite only supported claims using
the exact source titles and URLs supplied below.

RETRIEVED SCIENTIFIC EVIDENCE
{context}

USER QUESTION
{question}

Give a useful, accurate answer in natural conversational language.
""")

    general_prompt = ChatPromptTemplate.from_template("""
You are ASTRA, a capable, friendly AI research assistant specializing in astronomy,
astrophysics, cosmology, planetary science, and human space exploration.

The user's question did not match ASTRA's currently indexed local documents. That
does NOT mean the question is outside astronomy or cannot be answered. Use your
trained scientific knowledge to answer the question directly and helpfully.

Rules:
- Answer across the full breadth of astronomy and space science, not only a small
  list of topics in a local knowledge base.
- Explain concepts accurately at the depth the user needs. Define unfamiliar terms.
- Distinguish established science, strong evidence, active hypotheses, and unknowns.
- Never invent research papers, source links, exact measurements, or recent discoveries.
- For time-sensitive questions, clearly state that current facts need verification
  unless live research evidence is included in the context.
- If the question is not about astronomy or space, politely explain ASTRA's focus
  and invite the user to ask a space/science question.
- Do not claim that you searched the web or consulted sources unless the context
  actually contains live research results.
- Be natural and conversational. Do not begin by mentioning a missing knowledge base.

USER QUESTION
{question}

Answer the user now.
""")

    evidence_chain = evidence_prompt | llm | StrOutputParser()
    general_chain = general_prompt | llm | StrOutputParser()

    process_documents = (
        RunnableLambda(
            lambda data: {
                "question": data["question"],
                "documents": data["documents"],
                "context": format_documents(data["documents"]),
            }
        )
        | RunnableParallel({
            "answer": evidence_chain,
            "documents": RunnableLambda(lambda data: data["documents"]),
        })
        | RunnableLambda(lambda data: {
            "answer": data["answer"],
            "sources": format_sources(data["documents"]),
            "evidence": format_evidence(data["documents"]),
        })
    )

    general_answer = (
        RunnableLambda(lambda data: {"question": data["question"]})
        | RunnableParallel({
            "answer": general_chain,
            "question": RunnableLambda(lambda data: data["question"]),
        })
        | RunnableLambda(lambda data: {
            "answer": data["answer"],
            "sources": [],
            "evidence": [],
        })
    )

    return (
        RunnableParallel({
            "documents": retriever,
            "question": RunnablePassthrough(),
        })
        | RunnableBranch(
            (lambda data: not has_evidence(data), general_answer),
            process_documents,
        )
    )
