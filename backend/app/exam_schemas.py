from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.models import ExamMode, Grade, ProctorEventType

ExamText = Annotated[str, StringConstraints(min_length=1, max_length=200)]
QuestionText = Annotated[str, StringConstraints(min_length=1, max_length=10000)]


class QuestionTextEdition(BaseModel):
    model_config = {"str_strip_whitespace": True}
    prompt: QuestionText
    options: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=1000)]], Field(min_length=4, max_length=4)]
    explanation: str = Field(default="", max_length=5000)

    @field_validator("options")
    @classmethod
    def distinct_options(cls, options: list[str]) -> list[str]:
        if len(set(options)) != 4:
            raise ValueError("Provide four distinct choices")
        return options


class QuestionCreate(QuestionTextEdition):
    section: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    source: str = Field(default="", max_length=200)
    correct_index: int = Field(ge=0, le=3)
    marks: float = Field(gt=0, allow_inf_nan=False)
    translations: dict[Literal["mr", "hi"], QuestionTextEdition] = Field(default_factory=dict)


class ExamCreate(BaseModel):
    model_config = {"str_strip_whitespace": True}
    title: ExamText
    subject: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    grade: Grade
    mode: ExamMode
    duration_mins: int = Field(ge=1, le=720)
    total_marks: float = Field(gt=0, allow_inf_nan=False)
    negative_marking: float = Field(default=0.0, ge=0, allow_inf_nan=False)
    proctoring_enabled: bool = False
    schedule: str = Field(default="", max_length=160)
    show_solutions: bool = False
    is_published: bool = False
    questions: list[QuestionCreate] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def question_marks_match_total(self):
        if self.mode == ExamMode.OFFLINE and not self.questions:
            return self
        if not self.questions:
            raise ValueError("Online exams must include questions")
        if abs(sum(question.marks for question in self.questions) - self.total_marks) > 0.001:
            raise ValueError("Question marks must add up to total_marks")
        return self


class AnswerUpdate(BaseModel):
    question_id: int = Field(gt=0)
    selected_index: int | None = Field(default=None, ge=0, le=3)
    marked_for_review: bool = False


class AutosaveRequest(BaseModel):
    answers: list[AnswerUpdate] = Field(default_factory=list)

    @field_validator("answers")
    @classmethod
    def unique_questions(cls, answers: list[AnswerUpdate]) -> list[AnswerUpdate]:
        ids = [answer.question_id for answer in answers]
        if len(ids) != len(set(ids)):
            raise ValueError("Each question may appear only once")
        return answers


class ProctorEventRequest(BaseModel):
    event_type: ProctorEventType


class AttemptStartResponse(BaseModel):
    id: int
    exam_id: int
    title: str
    server_expires_at: datetime
    server_now: datetime
    proctoring_enabled: bool


class OfflineMarksImport(BaseModel):
    imported: int
    updated: int
