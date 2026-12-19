"""Core-facing operation values. No provider, storage or authority objects."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Operation(StrEnum):
    CHAT = "chat"
    DENSE = "dense_embedding"
    SPARSE = "learned_sparse_embedding"
    RERANK = "rerank"


class ContractValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)


Text = Annotated[str, Field(min_length=1, max_length=32768)]
Name = Annotated[str, Field(pattern=r"^[a-zA-Z_][a-zA-Z0-9_-]{0,63}$")]
Identity = Annotated[str, Field(min_length=1, max_length=256)]
CallID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,128}$")]
Scalar = str | int | bool
PositiveInt = Annotated[int, Field(gt=0)]


class ObjectShape(ContractValue):
    """Intentionally small portable strict JSON Schema subset: required scalar fields."""

    fields: Annotated[tuple[tuple[Name, Literal["string", "integer", "boolean"]], ...], Field(max_length=32)]

    @model_validator(mode="after")
    def unique_fields(self):
        if len(dict(self.fields)) != len(self.fields):
            raise ValueError("duplicate schema field")
        return self

    def wire_schema(self) -> dict:
        return {"type": "object", "properties": {k: {"type": t} for k, t in self.fields},
                "required": [k for k, _ in self.fields], "additionalProperties": False}

    def accepts(self, values: dict[str, Scalar]) -> bool:
        types = {"string": str, "integer": int, "boolean": bool}
        return set(values) == set(dict(self.fields)) and all(type(values[k]) is types[t] for k, t in self.fields)


class Tool(ContractValue):
    name: Name
    description: Text
    arguments: ObjectShape


class ToolCall(ContractValue):
    id: CallID
    name: Name
    arguments: Annotated[dict[Name, Scalar], Field(max_length=32)]


class InlineImage(ContractValue):
    media_type: Literal["image/png", "image/jpeg"]
    data: Annotated[bytes, Field(min_length=1, max_length=256 * 1024, repr=False)]


class UserMessage(ContractValue):
    role: Literal["user"] = "user"
    text: Text
    image: InlineImage | None = None


class AssistantMessage(ContractValue):
    role: Literal["assistant"] = "assistant"
    text: Text | None = None
    calls: Annotated[tuple[ToolCall, ...], Field(max_length=16)] = ()

    @model_validator(mode="after")
    def content_required(self):
        if not self.text and not self.calls:
            raise ValueError("empty assistant message")
        return self


class ToolResult(ContractValue):
    role: Literal["tool"] = "tool"
    call_id: CallID
    text: Text


Message = Annotated[UserMessage | AssistantMessage | ToolResult, Field(discriminator="role")]


class ChatRequest(ContractValue):
    operation: Literal[Operation.CHAT] = Operation.CHAT
    model: Identity
    messages: Annotated[tuple[Message, ...], Field(min_length=1, max_length=64)]
    max_output_tokens: Annotated[int, Field(gt=0, le=32768)]
    system: Text | None = None
    tools: Annotated[tuple[Tool, ...], Field(max_length=16)] = ()
    structured: ObjectShape | None = None


class ChatResult(ContractValue):
    text: str
    calls: tuple[ToolCall, ...] = ()
    finish: Literal["stop", "length", "tool_calls", "filtered"]
    structured: dict[str, Scalar] | None = None


class TextDelta(ContractValue):
    type: Literal["text_delta"] = "text_delta"
    text: str


class ChatComplete(ContractValue):
    type: Literal["complete"] = "complete"
    result: ChatResult


class DenseSpaceSettings(ContractValue):
    preprocessing: Identity
    dimension: Annotated[int, Field(gt=0, le=8192)]
    metric: Literal["cosine", "dot", "euclidean"]
    normalization: Literal["none", "unit"]
    query_prefix: Annotated[str, Field(max_length=256)] = ""
    document_prefix: Annotated[str, Field(max_length=256)] = ""


class DenseSpace(DenseSpaceSettings):
    model_revision: Identity


InputKind = Literal["query", "document"]
TextBatch = Annotated[tuple[Text, ...], Field(min_length=1, max_length=32)]


class DenseRequest(ContractValue):
    operation: Literal[Operation.DENSE] = Operation.DENSE
    model: Identity
    space: DenseSpace
    input_kind: InputKind
    texts: TextBatch
    send_dimensions: bool = False  # Observed adapter/provider setting; never infer from model ID.


class DenseResult(ContractValue):
    space: DenseSpace
    vectors: tuple[tuple[float, ...], ...]


class SparseSpaceSettings(ContractValue):
    encoding: Identity  # Vocabulary/tokenizer and weight encoding identity.
    preprocessing: Identity
    vocabulary_size: Annotated[int, Field(gt=0, le=2**32)]
    query_prompt: Name | None = None
    document_prompt: Name | None = None


class SparseSpace(SparseSpaceSettings):
    model_revision: Identity


class SparseRequest(ContractValue):
    operation: Literal[Operation.SPARSE] = Operation.SPARSE
    # TEI binds a single served model to the endpoint; no wire model override.
    space: SparseSpace
    input_kind: InputKind
    texts: TextBatch


class SparseWeight(ContractValue):
    index: int
    value: float


class SparseResult(ContractValue):
    space: SparseSpace
    vectors: tuple[tuple[SparseWeight, ...], ...]


class Candidate(ContractValue):
    id: Identity
    text: Text


class RerankRequest(ContractValue):
    operation: Literal[Operation.RERANK] = Operation.RERANK
    model: Identity
    query: Text
    candidates: Annotated[tuple[Candidate, ...], Field(min_length=1, max_length=32)]
    top_n: PositiveInt
    max_tokens_per_doc: PositiveInt | None = None

    @model_validator(mode="after")
    def bounds_and_unique_ids(self):
        if self.top_n > len(self.candidates) or len({c.id for c in self.candidates}) != len(self.candidates):
            raise ValueError("invalid rerank bounds or duplicate candidate ID")
        return self


class RankedCandidate(ContractValue):
    id: Identity
    score: float


class RerankResult(ContractValue):
    # Don't assume calibrated probabilities or compare scores across bindings.
    score_semantics: Literal["provider_relevance_descending"] = "provider_relevance_descending"
    candidates: tuple[RankedCandidate, ...]
