# ASTRA — System Architecture

## 1. Project Overview

ASTRA (Cosmic Mystery Lab) is an AI-powered astronomy discovery and investigation platform. It combines scientific discovery feeds, evidence-based AI responses, astronomy resources and interactive learning experiences.

## 2. Architectural Approach

ASTRA uses a **Modular Monolith Architecture**.

The application runs as one FastAPI backend, organized into independent modules with clearly defined responsibilities.

This approach was selected because it:
- Keeps development and deployment manageable.
- Separates responsibilities between modules.
- Makes individual components easier to maintain and test.
- Avoids the operational complexity of microservices for a student prototype.

## 3. Main Components

### API Layer
Responsible for receiving HTTP requests, validating inputs and returning responses.

Current routes:
- `GET /discover` — retrieves astronomy discoveries.
- `POST /chat` — accepts scientific investigation questions.

### Discovery Module
Responsible for retrieving and normalizing astronomy content from NASA and ESA.

### Knowledge Module
Responsible for:
- Loading scientific documents.
- Splitting documents into chunks.
- Generating embeddings.
- Storing vectors in ChromaDB.
- Retrieving relevant evidence.
- Preparing context for the AI model.

### Mystery Module
Coordinates the investigation workflow and connects retrieval with the AI response chain.

### Schemas
Pydantic models define and validate the structure of API requests and responses.

### Frontend
The frontend is planned as a responsive HTML, CSS and JavaScript application.

## 4. AI Investigation Workflow

1. The user submits a scientific question.
2. The retriever searches the scientific knowledge base.
3. Relevant evidence is selected using a relevance threshold.
4. The evidence is passed into the investigation prompt.
5. The language model generates an evidence-based explanation.
6. ASTRA returns the answer, sources and supporting evidence.

If sufficient evidence is unavailable, ASTRA returns a fallback response instead of presenting an unsupported answer.

## 5. External Dependencies

- NASA Science discovery feed.
- ESA/Hubble image feed.
- OpenAI embeddings.
- OpenAI language model.
- LangChain orchestration.
- ChromaDB vector storage.
- FastAPI and Pydantic.

## 6. Error Handling and Reliability

The discovery service handles NASA and ESA failures independently, allowing partial results when one source is unavailable.

The chat service exposes a controlled HTTP error response when an investigation fails.

## 7. Current Implementation Status

Implemented:
- FastAPI application.
- NASA and ESA discovery integration.
- Discovery normalization and filtering.
- RAG pipeline architecture.
- AI investigation chain.
- Evidence and source response schemas.
- Automated regression tests.

Pending:
- Live AI and vector indexing verification with API credits.
- Broader scientific knowledge-base coverage.
- Frontend implementation.
- Astronomy events functionality.
- Educational challenges functionality.
- Full frontend/backend integration.

## 8. Current Limitations

The current knowledge base contains a limited astronomy sample, including a dark matter document. It does not yet provide comprehensive coverage of astronomy.

Live AI functionality requires a valid OpenAI API key and available API credits.

The events and challenges modules are placeholders awaiting implementation.

## 9. Future Improvements

- Expand the scientific knowledge base with reliable sources.
- Improve retrieval relevance through evaluation.
- Add astronomy events and interactive challenges.
- Improve monitoring, logging and fault tolerance.
- Optimize performance and frontend responsiveness