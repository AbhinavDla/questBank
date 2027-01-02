# questbank/identity/errors.py
from questbank.errors import AppError, Conflict, Forbidden


class EmailTaken(Conflict):
    code = "email_taken"
    message = "Couldn't create an account with those details"


class BadCredentials(AppError):
    status_code = 401
    code = "bad_credentials"
    message = "Email or password is incorrect"


class LinkExpired(AppError):
    status_code = 410
    code = "link_expired"
    message = "This link has expired. Ask for a new one"


class WrongPassword(Forbidden):
    """Not a 401: the person is logged in, and stays logged in."""

    code = "wrong_password"
    message = "That password isn't right"
