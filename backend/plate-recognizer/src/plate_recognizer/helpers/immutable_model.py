from pydantic import BaseModel, ConfigDict


class ImmutableModel(BaseModel):
    """
    Base class for all models. Configures `pydantic` to make the model immutable
    (generally a good pattern to write clean code) and strict for serialization.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
