"""HTTP request DTOs; validation errors stay in the HTTP adapter."""
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, Field, FiniteFloat, model_validator


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RelayBody(Body):
    state: StrictBool


class ModeBody(Body):
    armed: StrictBool


class SafetyBody(Body):
    revision: StrictInt = Field(ge=0, lt=2**32)
    temperature_on: FiniteFloat = Field(ge=20, le=50)
    temperature_off: FiniteFloat = Field(ge=10, le=49)
    humidity_on: FiniteFloat = Field(ge=40, le=95)
    humidity_off: FiniteFloat = Field(ge=20, le=94)

    @model_validator(mode="after")
    def hysteresis(self):
        if self.temperature_on-self.temperature_off < 1 or self.humidity_on-self.humidity_off < 2:
            raise ValueError("Minimum hysteresis: temperature 1 C, humidity 2 %")
        return self

