import json

from email.utils import parseaddr
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from django.core.mail.backends.base import BaseEmailBackend


# =========================================
# BREVO EMAIL API BACKEND
# =========================================

class BrevoEmailBackend(BaseEmailBackend):

    # Initialize the backend with secure credentials
    def __init__(
        self,
        api_key=None,
        timeout=20,
        fail_silently=False,
        **kwargs
    ):

        super().__init__(**kwargs)

        self.api_key = api_key
        self.timeout = timeout
        self.fail_silently = fail_silently

    # Send emails through the Brevo HTTPS API
    def send_messages(self, email_messages):

        if not email_messages:
            return 0

        sent_count = 0

        for message in email_messages:

            try:

                if not self.api_key:
                    raise OSError("Brevo API key is missing.")

                # Skip messages without recipients
                if not message.recipients():
                    continue

                # Validate email headers
                message.message()

                # This initial backend supports plain-text emails
                # without attachments or additional recipients
                if (
                    message.attachments
                    or message.cc
                    or message.bcc
                    or getattr(message, "alternatives", [])
                    or message.content_subtype != "plain"
                    or len(message.to) != 1
                ):
                    raise OSError(
                        "Unsupported email format."
                    )

                # Extract sender name and email address
                sender_name, sender_email = parseaddr(
                    str(message.from_email)
                )

                # Prepare the email data for Brevo
                payload = {
                    "sender": {
                        "name": sender_name or "PharmaRevision",
                        "email": sender_email,
                    },
                    "to": [
                        {
                            "email": parseaddr(
                                str(message.to[0])
                            )[1]
                        }
                    ],
                    "subject": message.subject,
                    "textContent": message.body,
                }

                # Prepare a secure HTTPS request
                request = Request(
                    url="https://api.brevo.com/v3/smtp/email",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "api-key": self.api_key,
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    method="POST"
                )

                # Submit the email to Brevo
                with urlopen(
                    request,
                    timeout=self.timeout
                ) as response:

                    if response.status == 201:
                        sent_count += 1
                    else:
                        raise OSError(
                            "Unexpected Brevo response."
                        )

            # Handle API errors
            except HTTPError as error:

                if not self.fail_silently:

                    raise OSError(
                        f"Brevo API error: HTTP {error.code}"
                    ) from error

            # Handle network connection errors
            except URLError as error:

                if not self.fail_silently:

                    raise OSError(
                        f"Brevo connection error: {error.reason}"
                    ) from error

            # Handle other sending errors
            except OSError:

                if not self.fail_silently:
                    raise

        # Return the number of accepted emails
        return sent_count