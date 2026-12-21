"""Set a local staff password interactively without putting it in shell history."""

from getpass import getpass

from argon2 import PasswordHasher
from dotenv import set_key

from src.config import ROOT


def main():
    password = getpass("New staff password (at least 6 characters): ")
    if len(password) < 6 or password != getpass("Confirm password: "):
        raise SystemExit(
            "Password too short or confirmation did not match. No change made."
        )
    set_key(str(ROOT / ".env"), "STAFF_PASSWORD_HASH", PasswordHasher().hash(password))
    print("Staff password saved as an Argon2 hash. Refresh the Staff login page.")


if __name__ == "__main__":
    main()
