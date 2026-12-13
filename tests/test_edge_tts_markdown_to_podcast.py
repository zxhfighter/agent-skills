import importlib.util
from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "edge-tts"
    / "scripts"
    / "markdown_to_podcast.py"
)


def load_module():
    spec = importlib.util.spec_from_file_location("edge_tts_markdown_to_podcast", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_clean_markdown_preserves_technical_identifiers():
    module = load_module()
    source = (
        "# 标题\n\n"
        "请保留 `foo_bar()`、`MY_VAR` 和 __init__。\n"
        "这里有 *强调* 和 **重点**。"
    )

    cleaned = module.clean_markdown(source)

    assert "foo_bar()" in cleaned
    assert "MY_VAR" in cleaned
    assert "__init__" in cleaned
    assert "强调" in cleaned
    assert "重点" in cleaned


def test_clean_markdown_preserves_versions_and_domains():
    module = load_module()
    source = "版本 v1.2.3，访问 example.com，圆周率约等于 3.14。"

    cleaned = module.clean_markdown(source)

    assert "v1.2.3" in cleaned
    assert "example.com" in cleaned
    assert "3.14" in cleaned


def test_clean_markdown_removes_front_matter_and_code_blocks():
    module = load_module()
    source = (
        "---\n"
        "title: demo\n"
        "---\n\n"
        "# 标题\n\n"
        "正文\n\n"
        "```python\n"
        "print('debug')\n"
        "```\n"
    )

    cleaned = module.clean_markdown(source)

    assert "title: demo" not in cleaned
    assert "print('debug')" not in cleaned
    assert "标题" in cleaned
    assert "正文" in cleaned


def test_split_text_for_tts_prefers_paragraph_grouping():
    module = load_module()
    source = "第一段很短。\n\n第二段也很短。\n\n第三段需要单独成段。"

    chunks = module.split_text_for_tts(source, max_chars=18)

    assert chunks == ["第一段很短。\n\n第二段也很短。", "第三段需要单独成段。"]


def test_split_text_for_tts_splits_long_paragraph_by_sentence():
    module = load_module()
    source = "第一句比较长但是还可以。第二句也比较长而且应该被拆开。第三句继续补充内容。"

    chunks = module.split_text_for_tts(source, max_chars=16)

    assert len(chunks) == 3
    assert all(len(chunk) <= 16 for chunk in chunks)
    assert chunks[0].endswith("。")
    assert chunks[1].endswith("。")


def test_split_text_for_tts_hard_splits_extremely_long_text():
    module = load_module()
    source = "A" * 35

    chunks = module.split_text_for_tts(source, max_chars=10)

    assert chunks == ["A" * 10, "A" * 10, "A" * 10, "A" * 5]
