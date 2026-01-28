from pydantic import BaseModel, ConfigDict


class UserSchema(BaseModel):
    name: str
    admin: bool

    model_config = ConfigDict(from_attributes=True)


class RegisterSchema(BaseModel):
    name: str
    password: bytes

    model_config = ConfigDict(from_attributes=True)


class LoginSchema(BaseModel):
    name: str
    password: bytes

    model_config = ConfigDict(from_attributes=True)

