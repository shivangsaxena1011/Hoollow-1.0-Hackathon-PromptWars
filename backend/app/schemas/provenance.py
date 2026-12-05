from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AudioSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["audio"]
    start_seconds: float = Field(ge=0.0)
    end_seconds: float = Field(gt=0.0)

    @model_validator(mode="after")
    def validate_order(self) -> "AudioSpan":
        if self.start_seconds >= self.end_seconds:
            raise ValueError("audio start_seconds must be strictly less than end_seconds")
        return self


class ImageSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["image"]
    bbox: tuple[int, int, int, int]
    coordinate_space: Literal["pixels", "normalized_1000"] = "pixels"

    @model_validator(mode="after")
    def validate_bbox(self) -> "ImageSpan":
        x1, y1, x2, y2 = self.bbox
        if x1 < 0 or y1 < 0 or x2 <= x1 or y2 <= y1:
            raise ValueError("image bbox must satisfy 0 <= x1 < x2 and 0 <= y1 < y2")
        if self.coordinate_space == "normalized_1000" and (x2 > 1000 or y2 > 1000):
            raise ValueError("normalized_1000 bbox coordinates cannot exceed 1000")
        return self


class PdfSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["pdf"]
    page: int = Field(ge=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_offsets(self) -> "PdfSpan":
        if self.char_start >= self.char_end:
            raise ValueError("pdf char_start must be strictly less than char_end")
        return self


class TextSpan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["text"]
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_offsets(self) -> "TextSpan":
        if self.char_start >= self.char_end:
            raise ValueError("text char_start must be strictly less than char_end")
        return self


SourceLocation = Annotated[
    Union[AudioSpan, ImageSpan, PdfSpan, TextSpan],
    Field(discriminator="type"),
]
