"""Presentation only: no authority, username alias, email verification or recovery."""

import re
import unicodedata
from dataclasses import dataclass, field

from sqlalchemy import text

from . import crypto

ICONS = ("initials", "person", "star", "book", "leaf")
COLORS = ("blue", "teal", "violet", "amber")
FIELDS = {"display_name", "contact_email", "avatar_icon", "avatar_color"}
# Ordinary contact addresses, not mailbox verification. No uniqueness check.
LOCAL = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}")
LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
BIDI_CONTROLS = frozenset("\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


class InvalidProfile(crypto.Invalid):
    def __init__(self, field_name):
        self.field_name = field_name


@dataclass(frozen=True)
class Profile:
    display_name: str = field(default="", repr=False)
    contact_email: str | None = field(default=None, repr=False)
    avatar_icon: str = "initials"
    avatar_color: str = "blue"

    @classmethod
    def parse(cls, values):
        name = values["display_name"]
        if any(unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} or char in BIDI_CONTROLS for char in name):
            raise InvalidProfile("display_name")
        name = unicodedata.normalize("NFC", name.strip())
        if len(name) > 80:
            raise InvalidProfile("display_name")
        email = values["contact_email"]
        if email is not None:
            local, at, domain = email.partition("@")
            if (not at or len(email) > 254 or not LOCAL.fullmatch(local)
                    or local.startswith(".") or local.endswith(".") or ".." in local
                    or not all(LABEL.fullmatch(label) for label in domain.split("."))):
                raise InvalidProfile("contact_email")
        icon, color = values["avatar_icon"], values["avatar_color"]
        if icon not in ICONS or color not in COLORS:
            raise InvalidProfile("avatar")
        return cls(name, email, icon, color)

    @classmethod
    def from_row(cls, row):
        return cls() if row is None or row.display_name is None else cls(
            row.display_name, row.contact_email, row.avatar_icon, row.avatar_color,
        )

    async def store(self, connection, actor):
        await connection.execute(text("""
            INSERT INTO identity_profile(account_id, display_name, contact_email, avatar_icon, avatar_color)
            VALUES (:actor, :display_name, :contact_email, :avatar_icon, :avatar_color)
            ON CONFLICT(account_id) DO UPDATE SET display_name = excluded.display_name,
                contact_email = excluded.contact_email, avatar_icon = excluded.avatar_icon, avatar_color = excluded.avatar_color
        """), {"actor": actor, **vars(self)})
