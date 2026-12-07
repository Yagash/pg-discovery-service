"""Create the RSA key that signs access tokens. Development only.

    python scripts/generate_signing_key.py        # writes .dev-keys/signing-key.pem

Then set AUTH_SIGNING_KEY_FILE=.dev-keys/signing-key.pem in .env. In
production, generate the key once, keep it in a secret manager and inject it
as AUTH_SIGNING_KEY. Replacing the key logs everyone out.
"""

import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

KEY_FILE = Path(__file__).resolve().parents[1] / ".dev-keys" / "signing-key.pem"


def main() -> None:
    if KEY_FILE.exists():
        sys.exit(f"{KEY_FILE} already exists; delete it first to replace it.")
    KEY_FILE.parent.mkdir(exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    KEY_FILE.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    KEY_FILE.chmod(0o600)
    print(f"Wrote {KEY_FILE}")
    print(f"Add to .env: AUTH_SIGNING_KEY_FILE={KEY_FILE.relative_to(Path.cwd(), walk_up=True)}")


if __name__ == "__main__":
    main()
