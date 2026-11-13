from unittest.mock import Mock, patch

from app.modules.mystery import service


def test_investigation_chain_is_initialized_once():
    service._investigation_chain = None

    fake_vector_store = Mock()
    fake_retriever = Mock()
    fake_chain = Mock()

    with patch(
        "app.modules.mystery.service.index_knowledge_base",
        return_value=fake_vector_store
    ) as mock_index, patch(
        "app.modules.mystery.service.create_retriever",
        return_value=fake_retriever
    ) as mock_retriever, patch(
        "app.modules.mystery.service.create_investigation_chain",
        return_value=fake_chain
    ) as mock_chain:

        first_result = service.get_investigation_chain()
        second_result = service.get_investigation_chain()

        assert first_result is fake_chain
        assert second_result is fake_chain

        mock_index.assert_called_once()
        mock_retriever.assert_called_once()
        mock_chain.assert_called_once()

    service._investigation_chain = None