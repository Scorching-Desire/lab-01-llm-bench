"""Multimodal receipt intake reusing the Lab 02 contract and verifier."""
import base64
from pathlib import Path

from pydantic import ValidationError

from bench import clients, data, media, prompts, verify
from bench.schema_fields import DocFields
from coursework.src import config as c
from coursework.src.runtime import Failure


def extract(run, *, image: Path | None = None, text: str | None = None) -> DocFields:
    if (image is None) == (text is None):
        raise Failure("choose_one_receipt_input")
    if text is not None and len(text.encode()) > 7000:
        raise Failure("input_budget")
    version = prompts.load_prompt("prompts/lab2-fields-v2.md")
    example = data.Example("receipt", text if text is not None else "[квитанція на зображенні]", None, "live", [])
    messages = prompts.render(version, example, [])
    if image is not None:
        def image_content():
            try:
                return base64.b64encode(media.encode(str(image))[1]).decode("ascii")
            except (media.MediaError, ValueError):
                raise Failure("invalid_image") from None

        messages[-1]["images"] = [run.tool("vision", "image_decode", image_content)]
    answer = run.model("vision", c.VISION, messages, schema=clients.to_strict_schema(DocFields))
    try:
        fields = DocFields.model_validate_json(answer.get("content", ""))
    except (ValidationError, TypeError):
        raise Failure("invalid_response") from None
    if verify.check(fields.model_dump(mode="json")):
        raise Failure("receipt_rule")
    return fields
