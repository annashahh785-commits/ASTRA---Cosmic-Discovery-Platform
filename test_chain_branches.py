from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from app.modules.knowledge.retriever import create_retriever, expand_query
from app.modules.knowledge.chain import (\n    create_investigation_chain,\n    format_conversation_history,\n    build_retrieval_query,\n)
from app.modules.knowledge.intent import (
    classify_conversation_intent,
    conversational_response,
)


def sample_documents():
    return [
        Document(
            page_content=(
                "A black hole is a compact region of spacetime bounded by an "
                "event horizon. Strong gravity bends the paths of light."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Black Holes",
                "source_url": "https://science.nasa.gov/universe/black-holes/",
            },
        ),
        Document(
            page_content=(
                "Exoplanets are planets beyond our Solar System. "
                "Transit observations measure dips in stellar brightness."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Exoplanets",
                "source_url": "https://science.nasa.gov/exoplanets/",
            },
        ),
        Document(
            page_content=(
                "Neutron stars are dense remnants of massive stars. "
                "Pulsars emit beams of radiation as they rotate."
            ),
            metadata={
                "organization": "NASA",
                "source_title": "Neutron Stars",
                "source_url": "https://science.nasa.gov/universe/stars/",
            },
        ),
    ]


def test_unmatched_astronomy_question_uses_general_model_knowledge():
    mock_llm = RunnableLambda(lambda prompt: "Quasars are powered by accretion onto supermassive black holes.")
    with patch("app.modules.knowledge.chain.get_chat_model", return_value=mock_llm):
        chain = create_investigation_chain(create_retriever(sample_documents()))
        result = chain.invoke({"question": "What powers distant quasars and their jets?", "conversation_history": []})

    assert "Quasars" in result["answer"]
    assert result["sources"] == []
    assert result["evidence"] == []


def test_chain_uses_relevant_evidence_and_returns_source_metadata():
    mock_llm = RunnableLambda(lambda prompt: "A black hole has an event horizon.")
    with patch("app.modules.knowledge.chain.get_chat_model", return_value=mock_llm):
        chain = create_investigation_chain(create_retriever(sample_documents()))
        result = chain.invoke({"question": "What is a black hole and what is its event horizon?", "conversation_history": []})

    assert "event horizon" in result["answer"]
    assert len(result["sources"]) == 1
    assert result["sources"][0]["organization"] == "NASA"
    assert result["evidence"]


def test_greeting_is_handled_without_scientific_retrieval():
    assert classify_conversation_intent("Hi") == "greeting"
    assert "Hello" in conversational_response("greeting")


def test_thanks_and_goodbye_are_natural_conversation_intents():
    assert classify_conversation_intent("Thank you!") == "thanks"
    assert classify_conversation_intent("Goodbye") == "farewell"


def test_astrology_is_outside_astra_scope():
    assert classify_conversation_intent("Can you read my zodiac sign?") == "out_of_scope"
    assert "outside" in conversational_response("out_of_scope")



def test_space_math_queries_expand_for_retrieval():
    orbital_query = expand_query("Derive Kepler's third law for an orbit")
    escape_query = expand_query("Calculate escape velocity")
    assert "orbital mechanics" in orbital_query
    assert "gravitational parameter" in orbital_query
    assert "gravitational potential energy" in escape_query


def test_short_greeting_is_valid_chat_input():
    from app.schemas.chat import ChatRequest

    assert ChatRequest(question="hi").question == "hi"



def test_follow_up_context_is_added_to_retrieval_query():
    history = [
        {"role": "user", "content": "Explain circular satellite orbits."},
        {"role": "assistant", "content": "A circular orbit has constant orbital speed."},
    ]
    query = build_retrieval_query("What about its period?", history)
    assert "circular satellite orbits" in query
    assert "What about its period?" in query


def test_conversation_history_is_formatted_with_roles():
    history = [
        {"role": "user", "content": "What is escape velocity?"},
        {"role": "assistant", "content": "It is the minimum speed to escape."},
    ]
    formatted = format_conversation_history(history)
    assert "USER: What is escape velocity?" in formatted
    assert "ASSISTANT: It is the minimum speed to escape." in formatted


def test_chat_request_accepts_bounded_conversation_history():
    from app.schemas.chat import ChatRequest

    request = ChatRequest(
        question="What about its period?",
        conversation_history=[
            {"role": "user", "content": "Explain circular orbits."},
            {"role": "assistant", "content": "A circular orbit has constant radius."},
        ],
    )
    assert len(request.conversation_history) == 2
