import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator, model_validator

from app.models import Grade, UserRole

Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Name = Annotated[str, StringConstraints(min_length=2, max_length=160)]
STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
    "Chandigarh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka",
    "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]


def normalize_mobile(value: str) -> str:
    compact = re.sub(r"[\s()-]", "", value)
    if re.fullmatch(r"[6-9]\d{9}", compact):
        return f"+91{compact}"
    if re.fullmatch(r"\+91[6-9]\d{9}", compact):
        return compact
    raise ValueError("Enter a valid 10-digit Indian mobile number")


class RegistrationBase(BaseModel):
    email: EmailStr
    mobile: str
    full_name: Name
    password: Password

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: str) -> str:
        return normalize_mobile(value)

    @field_validator("full_name", mode="before")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class LearnerRegistration(RegistrationBase):
    grade: Grade
    state: str | None = None
    date_of_birth: date
    guardian_consent: bool = False
    guardian_email: EmailStr | None = None
    guardian_code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")

    @property
    def minor(self) -> bool:
        today = date.today()
        dob = self.date_of_birth
        return (today.year - dob.year, today.month, today.day) < (18, dob.month, dob.day)

    @model_validator(mode="after")
    def check_consent(self):
        if self.state is not None and self.state not in STATES:
            raise ValueError("Select a state or union territory")
        if self.date_of_birth >= date.today():
            raise ValueError("Enter a past date of birth")
        if self.minor and not self.guardian_consent:
            raise ValueError("A parent or guardian must consent for students under 18")
        if self.minor and (not self.guardian_email or self.guardian_email.lower() == self.email):
            raise ValueError("Enter a separate parent or guardian email")
        return self


class StudentRegistration(LearnerRegistration):
    interest_category: Annotated[str, StringConstraints(min_length=2, max_length=100)]

    @field_validator("interest_category", mode="before")
    @classmethod
    def clean_interest_category(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class StaffRegistration(RegistrationBase):
    organization_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    role: Literal["COORDINATOR", "COACH_ACADEMY"]
    adult: Literal[True]


class SchoolRegistration(RegistrationBase):
    organization_name: Annotated[str, StringConstraints(min_length=2, max_length=200)]
    contact_email: EmailStr
    contact_mobile: str
    grade_scope: Annotated[list[Grade], Field(min_length=1)]

    @field_validator("email", "contact_email")
    @classmethod
    def normalize_emails(cls, value: str) -> str:
        return value.lower()

    @field_validator("mobile", "contact_mobile")
    @classmethod
    def validate_mobiles(cls, value: str) -> str:
        return normalize_mobile(value)

    @field_validator("organization_name", mode="before")
    @classmethod
    def clean_organization_name(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class SportsRegistration(LearnerRegistration):
    sport_category: Annotated[str, StringConstraints(min_length=2, max_length=100)]

    @field_validator("sport_category", mode="before")
    @classmethod
    def clean_sport_category(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class ResetRequest(BaseModel):
    email: EmailStr


class NewPassword(ResetRequest):
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: Password


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    mobile: str
    full_name: str
    role: UserRole

    model_config = {"from_attributes": True}
