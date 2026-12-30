"""Clé de signature du serveur de connexion (ADR 0008), lue depuis une variable d'environnement."""

import base64
import binascii

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key


def read_private_key(value: str) -> str:
    """Clé PEM à partir de sa forme en base64 (un fichier .env n'accepte pas une valeur sur plusieurs lignes).

    Vide : le serveur de connexion est éteint. Illisible : le démarrage échoue, et le déploiement revient seul à la
    version précédente, plutôt que de découvrir le problème à la première connexion.
    """
    if not value.strip():
        return ""
    try:
        pem = base64.b64decode(value.strip(), validate=True)
        key = load_pem_private_key(pem, password=None)
    except (binascii.Error, ValueError, TypeError) as exc:
        # Pas de détail dans le message : il finirait dans les journaux.
        raise RuntimeError("VIGIL_OIDC_PRIVATE_KEY est illisible (attendu : generate_oidc_key).") from exc
    if not isinstance(key, RSAPrivateKey) or key.key_size < 2048:
        raise RuntimeError("VIGIL_OIDC_PRIVATE_KEY doit être une clé RSA d'au moins 2048 bits.")
    return pem.decode("ascii")
