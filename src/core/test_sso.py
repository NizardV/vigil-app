"""Serveur de connexion OpenID Connect (ADR 0008) : ce qui est ouvert, ce qui est refusé, qui peut se connecter."""

import base64
import hashlib
from datetime import timedelta
from io import StringIO
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlsplit

import jwt
from allauth.idp.oidc.models import Client, Token
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from config.oidc_key import read_private_key
from core import sso
from core.tasks import purge_sso_tokens
from core.testing import login_verified

PASSWORD = "mot-de-passe-solide-1"  # noqa: S105 - compte de test
CALLBACK = "https://cultrack.example.test/signin-oidc"
VERIFIER = "v" * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()
DISCOVERY = "/.well-known/openid-configuration"
JWKS = "/.well-known/jwks.json"
AUTHORIZE = "/identity/o/authorize"
TOKEN = "/identity/o/api/token"  # noqa: S105 - adresse, pas un secret
USERINFO = "/identity/o/api/userinfo"


def _pem(key) -> bytes:
    return key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())


KEY = _pem(rsa.generate_private_key(public_exponent=65537, key_size=2048)).decode()


@override_settings(IDP_OIDC_PRIVATE_KEY=KEY)
class SsoTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("root", "root@example.com", PASSWORD)
        self.app = Client(name="Cultrack", redirect_uris=CALLBACK)
        self.secret = sso.save_application(self.app)

    def params(self, **changes) -> dict:
        params = {
            "client_id": self.app.id,
            "redirect_uri": CALLBACK,
            "response_type": "code",
            "scope": "openid profile",
            "state": "etat",
            "nonce": "unique",
            "code_challenge": CHALLENGE,
            "code_challenge_method": "S256",
            **changes,
        }
        return {k: v for k, v in params.items() if v is not None}

    def authorize(self, **changes):
        return self.client.get(AUTHORIZE, self.params(**changes))

    def code(self) -> str:
        login_verified(self.client, self.user)
        return parse_qs(urlsplit(self.authorize()["Location"]).query)["code"][0]

    def exchange(self, code: str, **changes):
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": CALLBACK,
            "client_id": self.app.id,
            "client_secret": self.secret,
            "code_verifier": VERIFIER,
            **changes,
        }
        self.client.logout()  # l'application appelle depuis son serveur, sans la session du navigateur
        return self.client.post(TOKEN, {k: v for k, v in data.items() if v is not None})


class SignInTests(SsoTestCase):
    def test_parcours_complet(self):
        response = self.exchange(self.code())
        self.assertEqual(response.status_code, 200, response.content)
        tokens = response.json()
        self.assertNotIn("refresh_token", tokens)
        self.assertFalse(Token.objects.filter(type="rt").exists())
        self.assertFalse(Token.objects.filter(expires_at=None).exists())

        key = jwt.PyJWK(self.client.get(JWKS).json()["keys"][0])
        claims = jwt.decode(
            tokens["id_token"], key, algorithms=["RS256"], audience=self.app.id, issuer="http://testserver"
        )
        self.assertEqual(claims["sub"], str(self.user.pk))
        self.assertEqual(claims["nonce"], "unique")

        profile = self.client.get(USERINFO, headers={"authorization": f"Bearer {tokens['access_token']}"}).json()
        self.assertEqual(profile["sub"], str(self.user.pk))
        self.assertEqual(profile["preferred_username"], "root")
        self.assertNotIn("email", profile)

    def test_connexion_puis_second_facteur_ramenent_a_l_application(self):
        """La demande complète survit à l'écran de connexion puis à celui du code."""
        device = TOTPDevice.objects.create(user=self.user, confirmed=True)
        start = f"{AUTHORIZE}?{urlencode(self.params())}"

        to_login = self.client.get(start)
        self.assertTrue(to_login["Location"].startswith("/admin/login/?"))
        self.assertIn('name="username"', self.client.get(to_login["Location"]).content.decode())
        after_password = self.client.post(to_login["Location"], {"username": "root", "password": PASSWORD})
        self.assertEqual(after_password["Location"], start)

        to_verify = self.client.get(start)  # mot de passe seul : aucun code n'est délivré
        self.assertTrue(to_verify["Location"].startswith(reverse("two_factor_verify")))
        self.assertFalse(Token.objects.exists())
        token = f"{totp(device.bin_key, device.step, device.t0, device.digits, device.drift):06d}"
        next_url = parse_qs(urlsplit(to_verify["Location"]).query)["next"][0]
        after_code = self.client.post(to_verify["Location"], {"token": token, "next": next_url})
        self.assertEqual(after_code["Location"], start)

        back = urlsplit(self.client.get(start)["Location"])
        self.assertEqual(f"{back.scheme}://{back.netloc}{back.path}", CALLBACK)
        self.assertEqual(parse_qs(back.query)["state"], ["etat"])

    def test_sans_appareil_envoie_vers_l_enrolement(self):
        self.client.force_login(self.user)
        self.assertTrue(self.authorize()["Location"].startswith(reverse("two_factor_setup")))

    def test_prompt_none_sans_session_renvoie_une_erreur_a_l_application(self):
        response = self.authorize(prompt="none")
        self.assertTrue(response["Location"].startswith(CALLBACK))
        self.assertIn("error=login_required", response["Location"])


class RefusalTests(SsoTestCase):
    def assertRefused(self, response):
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("Location", response)
        self.assertContains(response, "Connexion refusée", status_code=400)
        self.assertFalse(Token.objects.exists())

    def test_demandes_non_conformes(self):
        login_verified(self.client, self.user)
        cases = {
            "application inconnue": {"client_id": "inconnue"},
            "sans application": {"client_id": None},
            "autre site": {"redirect_uri": "https://pirate.example.test/signin-oidc"},
            "paramètre ajouté à l'adresse": {"redirect_uri": f"{CALLBACK}?x=1"},
            "sans adresse de retour": {"redirect_uri": None},
            "sans PKCE": {"code_challenge": None, "code_challenge_method": None},
            "PKCE en clair": {"code_challenge_method": "plain"},
            "prompt=login": {"prompt": "login"},
        }
        for name, changes in cases.items():
            with self.subTest(name):
                self.assertRefused(self.authorize(**changes))

    def test_type_de_reponse_ou_droit_non_permis(self):
        login_verified(self.client, self.user)
        for changes in ({"response_type": "token"}, {"response_type": "id_token"}, {"scope": "openid email"}):
            with self.subTest(changes):
                location = self.authorize(**changes).get("Location", "")
                self.assertIn("error=", location)
                self.assertFalse(Token.objects.exists())

    def test_autorisation_en_get_seulement(self):
        login_verified(self.client, self.user)
        self.assertEqual(self.client.post(AUTHORIZE, self.params()).status_code, 405)

    def test_echange_refuse(self):
        for changes in (
            {"client_secret": "faux"},
            {"client_secret": None},
            {"code_verifier": "x" * 64},
            {"code_verifier": None},
            {"redirect_uri": "https://pirate.example.test/"},
        ):
            with self.subTest(changes):
                response = self.exchange(self.code(), **changes)
                self.assertIn(response.status_code, (400, 401))
                self.assertNotIn("id_token", response.json())
                TOTPDevice.objects.all().delete()

    def test_code_inconnu(self):
        self.assertIn(self.exchange("faux").status_code, (400, 401))

    def test_code_utilisable_une_seule_fois(self):
        code = self.code()
        self.assertEqual(self.exchange(code).status_code, 200)
        self.assertEqual(self.exchange(code).status_code, 400)

    def test_code_reserve_a_son_application(self):
        other = Client(name="Autre", redirect_uris=CALLBACK)
        secret = sso.save_application(other)
        response = self.exchange(self.code(), client_id=other.id, client_secret=secret)
        self.assertIn(response.status_code, (400, 401))

    def test_autres_modes_de_connexion_fermes(self):
        for grant in ("client_credentials", "refresh_token", "password", Client.GrantType.DEVICE_CODE.value, ""):
            with self.subTest(grant):
                response = self.exchange("x", grant_type=grant)
                self.assertEqual(response.json(), {"error": "unsupported_grant_type"})

    def test_profil_sans_jeton_valide(self):
        self.assertEqual(self.client.get(USERINFO).status_code, 401)
        self.assertEqual(self.client.get(USERINFO, headers={"authorization": "Bearer faux"}).status_code, 401)


class ExposureTests(SsoTestCase):
    def test_decouverte_n_annonce_que_ce_qui_est_ouvert(self):
        data = self.client.get(DISCOVERY).json()
        self.assertEqual(data["issuer"], "http://testserver")
        self.assertEqual(data["grant_types_supported"], ["authorization_code"])
        self.assertEqual(data["response_types_supported"], ["code"])
        self.assertEqual(data["scopes_supported"], ["openid", "profile"])
        self.assertEqual(data["token_endpoint_auth_methods_supported"], ["client_secret_basic", "client_secret_post"])
        for name in ("device_authorization_endpoint", "end_session_endpoint", "registration_endpoint"):
            self.assertNotIn(name, data)

    @override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_adresses_en_https_derriere_nginx(self):
        data = self.client.get(DISCOVERY, headers={"x-forwarded-proto": "https"}).json()
        for name in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri", "userinfo_endpoint"):
            self.assertTrue(data[name].startswith("https://testserver"), name)

    def test_seule_la_partie_publique_de_la_cle_est_publiee(self):
        (key,) = self.client.get(JWKS).json()["keys"]
        self.assertFalse({"d", "p", "q", "dp", "dq", "qi"} & key.keys())

    def test_adresses_machines_ignorent_la_session(self):
        """Exemptées du second facteur : elles ne doivent rien révéler à une session non validée."""
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(DISCOVERY).status_code, 200)
        self.assertEqual(self.client.get(USERINFO).status_code, 401)

    def test_fonctions_fermees_et_pages_d_allauth_absentes(self):
        paths = (
            "/identity/o/device",
            "/identity/o/logout",
            "/identity/o/api/device/code",
            "/identity/o/api/clients",
            "/identity/o/api/introspect",
            "/accounts/login/",
            "/accounts/signup/",
            "/accounts/password/reset/",
        )
        for path in paths:
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.post(path).status_code, 404)

    @override_settings(IDP_OIDC_PRIVATE_KEY="")
    def test_sans_cle_tout_est_eteint(self):
        for path in (DISCOVERY, JWKS, AUTHORIZE, USERINFO):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(TOKEN).status_code, 404)


class ApplicationTests(SsoTestCase):
    def setUp(self):
        super().setUp()
        login_verified(self.client, self.user)

    @mock.patch("core.sso.alert")
    def test_creation_dans_l_admin(self, alert):
        response = self.client.post(
            reverse("admin:allauth_idp_oidc_client_add"),
            {"name": "MasterPiano", "redirect_uris": "https://piano.example.test/signin-oidc"},
            follow=True,
        )
        self.assertContains(response, "affiché une seule fois")
        app = Client.objects.get(name="MasterPiano")
        self.assertEqual(app.type, Client.Type.CONFIDENTIAL)
        self.assertEqual(app.get_grant_types(), ["authorization_code"])
        self.assertEqual(app.get_response_types(), ["code"])
        self.assertFalse(app.allow_uri_wildcards)
        alert.assert_called_once()

        url = reverse("admin:allauth_idp_oidc_client_change", args=[app.id])
        secret = app.secret
        self.assertNotContains(self.client.get(url), secret)
        self.client.post(url, {"name": "Piano", "redirect_uris": "https://piano.example.test/signin-oidc"})
        app.refresh_from_db()
        self.assertEqual((app.name, app.secret), ("Piano", secret))  # modifier ne change pas le secret
        alert.assert_called_once()

    def test_identifiant_montre_seulement_apres_creation(self):
        self.assertNotContains(self.client.get(reverse("admin:allauth_idp_oidc_client_add")), "Client ID")
        url = reverse("admin:allauth_idp_oidc_client_change", args=[self.app.id])
        self.assertContains(self.client.get(url), self.app.id)

    def test_adresse_refusee_dans_l_admin(self):
        response = self.client.post(
            reverse("admin:allauth_idp_oidc_client_add"), {"name": "X", "redirect_uris": "http://x.example.test/"}
        )
        self.assertContains(response, "HTTPS obligatoire")
        self.assertFalse(Client.objects.filter(name="X").exists())

    def test_renouveler_le_secret(self):
        response = self.client.post(
            reverse("admin:allauth_idp_oidc_client_changelist"),
            {"action": "renew_secret", "_selected_action": [self.app.id]},
            follow=True,
        )
        self.assertContains(response, "affiché une seule fois")
        self.app.refresh_from_db()
        self.assertFalse(self.app.check_secret(self.secret))
        self.assertRegex(self.secret, r"^[A-Za-z0-9_-]{64}$")  # recopiable tel quel dans un fichier .env

    def test_liste_affichee(self):
        self.assertContains(self.client.get(reverse("admin:allauth_idp_oidc_client_changelist")), "Cultrack")

    def test_adresses_de_retour(self):
        self.assertEqual(
            sso.clean_redirect_uris(" https://a.test/x \r\n\r\nhttp://localhost:5000/x"),
            "https://a.test/x\nhttp://localhost:5000/x",
        )
        for bad in ("", "a.test", "https://*.a.test/", "https://a.test/#x", "https://u:p@a.test/", "http://a.test/",
                    "javascript:alert(1)", "https://[x/"):  # fmt: skip
            with self.subTest(bad), self.assertRaises(ValidationError):
                sso.clean_redirect_uris(bad)

    def test_purge_des_jetons_expires(self):
        now = timezone.now()
        Token.objects.create(type="at", hash="vieux", client=self.app, expires_at=now - timedelta(minutes=1))
        Token.objects.create(type="at", hash="valide", client=self.app, expires_at=now + timedelta(minutes=1))
        self.assertEqual(purge_sso_tokens(0), {"deleted": 1})
        self.assertEqual(Token.objects.get().hash, "valide")


class KeyTests(SimpleTestCase):
    def test_cle_generee_puis_relue(self):
        out = StringIO()
        call_command("generate_oidc_key", stdout=out)
        name, value = out.getvalue().strip().split("=", 1)
        self.assertEqual(name, "VIGIL_OIDC_PRIVATE_KEY")
        self.assertIn("BEGIN PRIVATE KEY", read_private_key(value))

    def test_absente(self):
        self.assertEqual(read_private_key(""), "")

    def test_illisible_ou_inadaptee_empeche_le_demarrage(self):
        def b64(data: bytes) -> str:
            return base64.b64encode(data).decode()

        small = _pem(rsa.generate_private_key(public_exponent=65537, key_size=1024))  # noqa: S505 - doit être refusée
        curve = _pem(ec.generate_private_key(ec.SECP256R1()))
        for value in ("pas du base64 !", b64(b"rien"), b64(KEY.encode()[:-200]), b64(small), b64(curve)):
            with self.subTest(value[:12]), self.assertRaises(RuntimeError) as caught:
                read_private_key(value)
            self.assertNotIn(value, str(caught.exception))
