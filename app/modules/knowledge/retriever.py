from langchain_core.runnables import RunnableLambda


RELEVANCE_THRESHOLD = 0.70


def retrieve_relevant_documents(vector_store, question):
    results = vector_store.similarity_search_with_relevance_scores(
        question,
        k=3
    )

    relevant_documents = []

    for document, score in results:
        if score >= RELEVANCE_THRESHOLD:
            relevant_documents.append(document)

    return relevant_documents


def create_retriever(vector_store):
    retriever = RunnableLambda(
        lambda question: retrieve_relevant_documents(
            vector_store,
            question
        )
    )

    return retriever