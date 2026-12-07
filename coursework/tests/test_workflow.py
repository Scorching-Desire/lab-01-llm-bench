import json
from dataclasses import asdict

import httpx
import pytest
from PIL import Image

from bench.schema_fields import DocFields
from coursework.src import cli, rag, triage, vision
from coursework.src.runtime import Failure, Run

RECEIPT = dict(doc_no="MS-1001", total=12.50, issued_on="2026-01-01",
               items=["Кабель"], note=None, label="ремонт")
EVIDENCE = rag.Evidence("m00", "m00-00", "Пломбою станції «лазер Оріон» опікується сектор А01.", "сектор А01")


def transport(*messages):
    items = iter(messages)

    def fake(*args, **kwargs):
        msg = next(items)
        if isinstance(msg, Exception):
            raise msg
        return dict(prompt_eval_count=50, eval_count=20, message=msg)

    return fake


def run(*messages):
    return Run("offline", trace=False, transport=transport(*messages))


def response(content):
    return {"role": "assistant", "content": json.dumps(content, ensure_ascii=False)}


def call(name="lookup_policy", arguments=None):
    return dict(role="assistant", content="", tool_calls=[
        {"function": {"index": 0, "name": name, "arguments": {} if arguments is None else arguments}}])


def receipt():
    return DocFields.model_validate(RECEIPT)


def test_vision_schema_with_image(tmp_path):
    path = tmp_path / "receipt.png"
    Image.new("RGB", (15, 15)).save(path)
    assert vision.extract(run(response(RECEIPT)), image=path).doc_no == "MS-1001"


def test_vision_bad_arguments():
    with pytest.raises(Failure, match="choose_one_receipt_input"):
        vision.extract(run())


def test_vision_over_budget():
    with pytest.raises(Failure, match="input_budget"):
        vision.extract(run(), text="А" * 5000)


def test_vision_invalid_json():
    with pytest.raises(Failure, match="invalid_response"):
        vision.extract(run(response({"label": "ремонт"})), text="receipt")


def test_vision_guard_rejects_bad_total():
    with pytest.raises(Failure, match="receipt_rule"):
        vision.extract(run(response(dict(RECEIPT, total=-10))), text="receipt")


def test_timeout():
    with pytest.raises(Failure, match="timeout"):
        vision.extract(run(httpx.ReadTimeout("synthetic")), text="receipt")


def test_unavailable():
    with pytest.raises(Failure, match="model_unavailable"):
        vision.extract(run(httpx.ConnectError("synthetic")), text="receipt")


def test_rag_citation_is_verbatim():
    picked = rag.answer(run(response({"citation": 1})), "сектор «лазер Оріон»", find=lambda *a: [EVIDENCE])
    assert asdict(picked) == asdict(EVIDENCE)


def test_rag_rejects_nonexistent_citation():
    with pytest.raises(Failure, match="invalid_citation"):
        rag.answer(run(response({"citation": 2})), "сектор «лазер Оріон»", find=lambda *a: [EVIDENCE])


def test_empty_search(tmp_path):
    from bench import index

    path = tmp_path / "fts.db"
    index.build_index(path, [{"chunk_id": "c1", "doc_id": "m", "text": EVIDENCE.quote}], backend="lex")
    with pytest.raises(Failure, match="no_evidence"):
        rag.answer(run(), "сектор «невідома станція»", find=lambda q, k: rag.search(q, k, path))


def test_wrong_tool_fails_closed():
    result = triage.decide(run(call("other")), receipt(), "лазер Оріон")
    assert result["status"] == "review" and result["reason"] == "invalid_tool"


def test_unverified_draft_fails_closed():
    result = triage.decide(run(response({"status": "draft", "sector": "сектор А01"})), receipt(), "лазер Оріон")
    assert result["status"] == "review" and result["reason"] == "unverified_route"


def test_policy_rejects_payment_without_model():
    result = triage.decide(run(), DocFields.model_validate(dict(RECEIPT, label="оплата")), "лазер Оріон")
    assert result["status"] == "review" and result["reason"] == "receipt_policy"


def test_pipeline_vision_to_grounded_agent(tmp_path, monkeypatch):
    path = tmp_path / "receipt.png"
    Image.new("RGB", (15, 15)).save(path)
    real = triage.decide

    def decide(context, receipt, station, *, baseline=False):
        def lookup(context, question, **kw):
            return rag.answer(context, question, find=lambda *a: [EVIDENCE], **kw)

        return real(context, receipt, station, lookup=lookup, baseline=baseline)

    monkeypatch.setattr(cli.triage, "decide", decide)
    context = run(response(RECEIPT), call(arguments={"station": "лазер Оріон"}), response({"citation": 1}),
                  response({"status": "draft", "sector": "A01"}))
    output = cli.pipeline(context, path, "лазер Оріон")
    assert output["receipt"]["doc_no"] == "MS-1001"
    assert output["decision"]["evidence"]["quote"] == EVIDENCE.quote
    assert output["decision"]["status"] == "draft"
    assert [r["component"] for r in context.calls] == ["vision", "vision", "triage", "rag", "rag", "triage"]
