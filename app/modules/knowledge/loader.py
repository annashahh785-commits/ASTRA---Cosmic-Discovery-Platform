from langchain_community.document_loaders import TextLoader


def load_document(
    file_path,
    *,
    organization,
    source_title,
    source_url
):
    loader = TextLoader(file_path, encoding="utf-8")
    documents = loader.load()

    for document in documents:
        document.metadata["organization"] = organization
        document.metadata["source_title"] = source_title
        document.metadata["source_url"] = source_url

    return documents