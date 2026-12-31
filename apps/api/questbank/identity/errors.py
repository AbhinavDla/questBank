# questbank/identity/errors.py
from questbank.errors import AppError, Conflict


class EmailTaken(Conflict):
    code = "email_taken"
    message = "Couldn't create an account with those details"


class BadCredentials(AppError):
    status_code = 401
    code = "bad_credentials"
    message = "Email or password is incorrect"
