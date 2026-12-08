
import re
import time
import base64
import hashlib

from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError


# =========================================
# PARSE AUTHORIZATION HEADER
# =========================================

def parse_authorization_header(header):

    if not header or not header.startswith("Signature "):

        raise ValueError(
            "Invalid authorization header"
        )

    remaining = header[len("Signature "):]

    fields = {}

    pattern = re.compile(
        r'\s*(\w+)="([^"]*)"\s*(,|$)'
    )

    while remaining:

        match = pattern.match(remaining)

        if not match:
            raise ValueError("Malformed header")

        name, value, separator = match.groups()

        if name in fields:
            raise ValueError("Duplicate header field")

        fields[name] = value

        remaining = remaining[match.end():]

        if separator == "," and not remaining.strip():
            raise ValueError("Malformed header")

    required_fields = {
        "keyId",
        "algorithm",
        "created",
        "expires",
        "headers",
        "signature"
    }

    if not required_fields.issubset(fields):

        raise ValueError(
            "Missing authorization fields"
        )

    return fields


# =========================================
# GENERATE DIGEST
# =========================================

def generate_digest(body):

    digest = hashlib.blake2b(
        body,
        digest_size=64
    ).digest()

    return base64.b64encode(
        digest
    ).decode("utf-8")


# =========================================
# VERIFY INCOMING AUTHORIZATION
# =========================================

def verify_authorization(
    body,
    authorization_header,
    trusted_keys
):

    try:

        fields = parse_authorization_header(
            authorization_header
        )

        if fields["algorithm"] != "ed25519":

            return False, "Unsupported algorithm"

        if fields["headers"] != "(created) (expires) digest":

            return False, "Invalid signed headers"

        key_id = fields["keyId"]

        # Only accept previously trusted keys

        public_key = trusted_keys.get(key_id)

        if not public_key:

            return False, "Unknown sender"

        created = int(fields["created"])

        expires = int(fields["expires"])

        now = int(time.time())

        # Check signature validity period

        if not created <= now <= expires:

            return False, "Invalid signature timestamps"

        if expires - created > 300:

            return False, "Signature validity too long"

        digest = generate_digest(body)

        signing_string = (
            f"(created): {created}\n"
            f"(expires): {expires}\n"
            f"digest: BLAKE-512={digest}"
        )

        verify_key = VerifyKey(
            base64.b64decode(
                public_key,
                validate=True
            )
        )

        signature = base64.b64decode(
            fields["signature"],
            validate=True
        )

        verify_key.verify(
            signing_string.encode("utf-8"),
            signature
        )

        return True, "Signature verified"

    except BadSignatureError:

        return False, "Invalid signature"

    except (ValueError, TypeError, KeyError):

        return False, "Invalid authorization data"
