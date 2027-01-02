"""Sending an email. The rest of the app only knows Mailer."""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol

import boto3

from questbank.settings import get_settings

log = logging.getLogger("questbank.mail")


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


class LogMailer:
    """For a laptop: read the link in the worker's log."""

    def send(self, email: Email) -> None:
        log.info("email to %s: %s\n%s", email.to, email.subject, email.body)


class SesMailer:
    def __init__(self, client: Any, sender: str) -> None:
        self._ses = client  # boto3.client("sesv2")
        self._sender = sender

    def send(self, email: Email) -> None:
        self._ses.send_email(
            FromEmailAddress=self._sender,
            Destination={"ToAddresses": [email.to]},
            Content={
                "Simple": {
                    "Subject": {"Data": email.subject},
                    "Body": {"Text": {"Data": email.body}},
                }
            },
        )


@lru_cache
def get_mailer() -> Mailer:
    """Amazon SES in production. No key: the server's own AWS role may send."""
    if sender := get_settings().mail_from:
        return SesMailer(boto3.client("sesv2"), sender)
    return LogMailer()
