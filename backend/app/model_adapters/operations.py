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
