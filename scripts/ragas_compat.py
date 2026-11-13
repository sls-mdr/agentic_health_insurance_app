"""Import shim: ragas 0.4.3 (latest) imports langchain_community.chat_models.vertexai,
which langchain-community 0.4.x no longer ships. ragas only uses the class in an
isinstance() tuple, so a placeholder class is enough. Import this before ragas."""

import sys
import types


def install() -> None:
    name = "langchain_community.chat_models.vertexai"
    if name in sys.modules:
        return
    try:
        __import__(name)
    except ModuleNotFoundError:
        module = types.ModuleType(name)

        class ChatVertexAI:  # never instantiated
            pass

        module.ChatVertexAI = ChatVertexAI
        sys.modules[name] = module


install()
