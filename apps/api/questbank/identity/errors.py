# questbank/identity/errors.py
from questbank.errors import AppError, Conflict, Forbidden


class EmailTaken(Conflict):
    code = "email_taken"
    message = "Couldn't create an account with those details"


class BadCredentials(AppError):
    status_code = 401
    code = "bad_credentials"
    message = "Email or password is incorrect"


class WrongPassword(Forbidden):
    """Not a 401: the person is logged in, and stays logged in."""

    code = "wrong_password"
    message = "That password isn't right"
