"""Retrieval, citations and confidence scoring."""

from pathlib import Path

import pytest

from oss_community_agent.config import HIGH_CONFIDENCE, LOW_CONFIDENCE, PROJECT_ROOT
from oss_community_agent.tools import rag as rag_module
from oss_community_agent.tools.rag import NO_ANSWER, RAGTool, split_document


def test_split_tracks_lines_and_ignores_headings_inside_code():
    text = "# Guide\n\nIntro\n\n## Install\n```bash\n# not a heading\npip install x\n```\n"
    chunks = split_document(text, "guide.md")
    assert [(c.section, c.start_line, c.end_line) for c in chunks] == [("Guide", 3, 3), ("Guide \u203a Install", 6, 9)]
    assert "# not a heading" in chunks[1].content


def test_long_sections_are_split_without_cutting_code_blocks():
    block = "```\n" + "\n\n".join(["x = 1" * 40] * 12) + "\n```"
    chunks = split_document(f"# T\n{'word ' * 300}\n\n{block}\n\ntail", "t.md")
    assert len(chunks) > 1
    assert all(chunk.content.count("```") % 2 == 0 for chunk in chunks)


def test_citations_match_the_file_on_disk(rag):
    for citation in rag.search_docs("How do I set up the environment?"):
        lines = (PROJECT_ROOT / citation["file"]).read_text(encoding="utf-8").splitlines()
        assert "\n".join(lines[citation["start_line"] - 1 : citation["end_line"]]) == citation["content"]


def test_uses_chromadb(rag):
    assert rag.vector_ready
    assert rag._collection.count() == len(rag.chunks) > 0


@pytest.mark.parametrize(
    ("question", "expected_file"),
    [
        ("How do I set up the environment?", "data/corpus/faq.md"),
        ("What are the Reddit API rate limits?", "data/corpus/faq.md"),
        ("How do I define a function in Python?", "data/corpus/python_basics.md"),
    ],
)
def test_documented_questions_score_high(rag, question, expected_file):
    result = rag.retrieve(question)
    assert result.confidence >= HIGH_CONFIDENCE
    assert result.chunks[0].file == expected_file


@pytest.mark.parametrize(
    "question",
    [
        "Is there a Helm chart for deploying to Kubernetes?",
        "Can the agent reply in Spanish and French?",
        "What's the best pizza in Rome?",
    ],
)
def test_undocumented_questions_score_low_and_are_not_answered(rag, question):
    draft = rag.draft(question)
    assert draft.retrieval.confidence < LOW_CONFIDENCE
    assert draft.retrieval.missing_terms
    assert draft.text == NO_ANSWER


@pytest.mark.parametrize("question", ["", "   ", "??? !!!", "how do I"])
def test_questions_without_content_are_handled(rag, question):
    assert rag.retrieve(question).chunks == []
    assert rag.draft(question).text == NO_ANSWER


def test_index_follows_the_corpus(tmp_path):
    corpus = tmp_path / "docs"
    corpus.mkdir()
    (corpus / "a.md").write_text("# Widgets\nTurn the frobnicator clockwise.", encoding="utf-8")
    tool = RAGTool(corpus=corpus, db=tmp_path / "db")
    assert tool.retrieve("mastodon bridge").confidence < LOW_CONFIDENCE
    (corpus / "b.md").write_text("# Mastodon bridge\nEnable the Mastodon bridge in settings.", encoding="utf-8")
    tool.refresh()
    assert tool.retrieve("mastodon bridge").confidence >= HIGH_CONFIDENCE
    assert tool._collection.count() == 2


def test_empty_corpus_is_safe(tmp_path):
    tool = RAGTool(corpus=tmp_path / "missing", db=tmp_path / "db")
    assert tool.draft("anything at all").text == NO_ANSWER


def test_falls_back_to_keywords_when_chroma_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(RAGTool, "_open_collection", lambda *_: (_ for _ in ()).throw(RuntimeError("corrupt")))
    tool = RAGTool(db=tmp_path / "db")
    assert not tool.vector_ready
    assert tool.retrieve("What are the Reddit API rate limits?").confidence >= HIGH_CONFIDENCE


class _FakeLLM:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.messages = reply, error, None

    def invoke(self, messages):
        self.messages = messages
        if self.error:
            raise self.error
        return type("Message", (), {"content": self.reply})()


def test_llm_sees_only_retrieved_docs(rag, monkeypatch):
    llm = _FakeLLM("Use uv. Source: faq.md")
    monkeypatch.setattr(rag, "llm", llm)
    monkeypatch.setattr(rag, "llm_label", "fake/model")
    draft = rag.draft("How do I set up the environment?")
    assert (draft.text, draft.source) == ("Use uv. Source: faq.md", "fake/model")
    assert "uv venv" in llm.messages[1][1]


def test_llm_is_not_called_without_supporting_docs(rag, monkeypatch):
    llm = _FakeLLM("made-up answer")
    monkeypatch.setattr(rag, "llm", llm)
    assert rag.draft("Is there a Helm chart for Kubernetes?").text == NO_ANSWER
    assert llm.messages is None


def test_llm_failure_quotes_docs(rag, monkeypatch):
    monkeypatch.setattr(rag, "llm", _FakeLLM(error=TimeoutError()))
    draft = rag.draft("How do I set up the environment?")
    assert "uv venv" in draft.text and "LLM call failed" in draft.source


def test_placeholder_keys_do_not_enable_an_llm(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "your_api_key")
    assert rag_module._make_llm()[0] is None


def test_relative_paths_are_project_relative(monkeypatch):
    monkeypatch.setenv("RAG_DB_DIR", "rag_db")
    assert rag_module.db_dir() == Path(PROJECT_ROOT) / "rag_db"
