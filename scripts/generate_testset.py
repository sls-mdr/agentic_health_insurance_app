"""Generate a RAGAs test set from a knowledge collection (design 6.14).

Usage: uv run python scripts/generate_testset.py --collection legal_knowledge --size 35
Writes tests/rag_evaluation/testset_<collection>.jsonl with rows
{id, question, reference, reference_contexts, synthesizer, reviewed, keep}.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import scripts.ragas_compat  # noqa: E402,F401  (must precede ragas)

GERMAN_CONTEXT = (
    "Die Wissensbasis ist deutschsprachig (Sozialrecht, Pflege). Formuliere alle Fragen "
    "und Referenzantworten auf Deutsch, so wie Versicherte einer Krankenkasse fragen würden."
)


def _chunks(collection: str, embedding_model: str):
    """Our own chunks (the ones in Chroma), so reference contexts match retrievable text.
    ragas' default document splitting fails on the short law sections."""
    from langchain_core.documents import Document

    from rag.chunking import chunk_document, load_documents

    return [Document(page_content=c.text, metadata={"chunk_id": c.id, "title": c.metadata.title,
                                                    "section": c.metadata.section})
            for d in load_documents(ROOT / "knowledge" / collection)
            for c in chunk_document(d, embedding_model)]


async def _german_distribution(llm):
    from ragas.testset.synthesizers import default_query_distribution

    dist = default_query_distribution(llm)
    for synthesizer, _ in dist:
        try:
            prompts = await synthesizer.adapt_prompts("german", llm=llm)
            synthesizer.set_prompts(**prompts)
        except Exception as exc:  # adaptation is best effort; llm_context still applies
            print(f"prompt adaptation skipped for {synthesizer.name}: {exc}")
    return dist


def main() -> int:
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.run_config import RunConfig
    from ragas.testset import TestsetGenerator

    from app_settings import get_settings
    from model_gateway import ModelRegistry, ModelRole, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings

    p = argparse.ArgumentParser()
    p.add_argument("--collection", required=True,
                   choices=["legal_knowledge", "care_knowledge"])
    p.add_argument("--size", type=int, default=35)
    args = p.parse_args()

    settings = get_settings()
    chat = openrouter_chat_factory(settings)(ModelRegistry(settings).spec(
        ModelRole.CLOUD_STANDARD))
    llm = LangchainLLMWrapper(chat)
    embeddings = LangchainEmbeddingsWrapper(make_embeddings(settings))
    generator = TestsetGenerator(llm=llm, embedding_model=embeddings,
                                 llm_context=GERMAN_CONTEXT)
    distribution = asyncio.run(_german_distribution(llm))
    testset = generator.generate_with_chunks(
        _chunks(args.collection, settings.embedding_model), testset_size=args.size,
        query_distribution=distribution,
        run_config=RunConfig(max_workers=4, timeout=180))
    out = ROOT / "tests" / "rag_evaluation" / f"testset_{args.collection}.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for i, row in enumerate(testset.to_list(), start=1):
            fh.write(json.dumps({
                "id": f"{args.collection}-{i:03d}", "question": row["user_input"],
                "reference": row.get("reference", ""),
                "reference_contexts": row.get("reference_contexts", []),
                "synthesizer": row.get("synthesizer_name", ""),
                "reviewed": False, "keep": True}, ensure_ascii=False) + "\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
