import base64

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Génère la ligne VIGIL_OIDC_PRIVATE_KEY (SECRET) : à ajouter à vigil.env avec >>, sans l'afficher."

    def handle(self, *args, **options):
        key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
        # Saut de ligne devant : le fichier peut ne pas se terminer par un retour à la ligne.
        self.stdout.write(f"\nVIGIL_OIDC_PRIVATE_KEY={base64.b64encode(pem).decode('ascii')}")
