"""Downloads for the scripts beside this one: tried again when it's the
server or the network that failed. Stdlib only."""

from __future__ import annotations

import http.client
import os
import sys
import time
import urllib.error
import urllib.request
from typing import NoReturn

# Seconds to wait before each new try.
WAITS = (2, 5, 10)

# Besides every 5xx: request timeout, too many requests.
TRY_AGAIN = {408, 429}


def fetch(url: str, timeout: float = 30) -> bytes:
    """What `url` holds. The last error is raised when every try failed, and
    any other answer, such as a 404, at once."""
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if wait is None or not (error.code >= 500 or error.code in TRY_AGAIN):
                raise
            why = reason(error)
        except (OSError, http.client.HTTPException) as error:
            if wait is None:
                raise
            why = reason(error)
        print(f"fetching {url} failed ({why}), trying again in {wait} s", file=sys.stderr)
        time.sleep(wait)
    raise AssertionError("unreachable")


def fetch_or_exit(url: str) -> bytes:
    """`fetch`, but a failure ends the script."""
    try:
        return fetch(url)
    except (OSError, http.client.HTTPException) as error:
        give_up(url, error)


def give_up(url: str, error: Exception) -> NoReturn:
    """Ends the script, saying that nothing was compared: a check that couldn't
    download isn't one that found drift. On stdout, which the workflows copy to
    their summary."""
    message = f"Not checked: fetching {url} failed ({reason(error)}). This isn't drift."
    print(message)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::error title=Not checked::{message}", file=sys.stderr)
    sys.exit(2)


def reason(error: Exception) -> str:
    if isinstance(error, urllib.error.HTTPError):
        return f"{error.code} {error.reason}"
    if isinstance(error, urllib.error.URLError):
        return str(error.reason)
    return str(error) or type(error).__name__
