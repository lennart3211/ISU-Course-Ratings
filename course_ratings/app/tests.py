"""
Basis path tests for login and registration.
"""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .handlers import AuthHandler

STRONG_PASSWORD = "Tr0ub4dor&3xyz"


class ValidateDetailsBasisPathTests(TestCase):
    """
    AuthHandler._validateDetails
    Decisions:
      D1  not username
      D2  not email
      D3  user is not None
      D4  taken.exists()
      D5  except ValidationError (email invalid)
    V(G) = 5 + 1 = 6 paths
    """

    def setUp(self):
        self.handler = AuthHandler()
        self.existing = User.objects.create_user("alice", "alice@ilstu.edu", STRONG_PASSWORD)

    def test_path1_username_empty(self):
        """D1 true -> early return"""
        self.assertEqual(self.handler._validateDetails("", "bob@ilstu.edu"),
                         ["Username and email are required."])

    def test_path2_email_empty(self):
        """D1 false, D2 true -> early return"""
        self.assertEqual(self.handler._validateDetails("bob", ""),
                         ["Username and email are required."])

    def test_path3_all_valid_no_user(self):
        """D1 F, D2 F, D3 F, D4 F, D5 F -> no errors"""
        self.assertEqual(self.handler._validateDetails("bob", "bob@ilstu.edu"), [])

    def test_path4_existing_user_keeps_own_name(self):
        """D3 true (exclude self), D4 F, D5 F -> no errors"""
        self.assertEqual(
            self.handler._validateDetails("alice", "alice@ilstu.edu", user=self.existing), [])

    def test_path5_username_taken(self):
        """D3 F, D4 true -> 'taken' error (case-insensitive)"""
        self.assertEqual(self.handler._validateDetails("ALICE", "x@ilstu.edu"),
                         ["That username is already taken."])

    def test_path6_invalid_email(self):
        """D4 F, D5 true -> 'invalid email' error"""
        self.assertEqual(self.handler._validateDetails("bob", "not-an-email"),
                         ["Enter a valid email address."])


class ValidateNewPasswordBasisPathTests(TestCase):
    """
    AuthHandler._validateNewPassword
    Decisions: D1 except ValidationError
    V(G) = 1 + 1 = 2 paths
    """

    def setUp(self):
        self.handler = AuthHandler()
        self.user = User(username="bob", email="bob@ilstu.edu")

    def test_path1_strong_password(self):
        """D1 false -> []"""
        self.assertEqual(self.handler._validateNewPassword(STRONG_PASSWORD, self.user), [])

    def test_path2_weak_password(self):
        """D1 true -> list of validator messages"""
        errors = self.handler._validateNewPassword("123", self.user)
        self.assertTrue(errors)
        self.assertIn("This password is entirely numeric.", errors)


class RegisterUserBasisPathTests(TestCase):
    """
    AuthHandler.registerUser
    Decisions:
      D1  not password
      D2  if errors
      D3  except IntegrityError
    V(G) = 3 + 1 = 4 paths
    """

    def setUp(self):
        self.handler = AuthHandler()

    def test_path1_missing_password(self):
        """D1 true, D2 true -> ValidationError"""
        with self.assertRaises(ValidationError) as ctx:
            self.handler.registerUser("bob", "bob@ilstu.edu", "")
        self.assertIn("Password is required.", ctx.exception.messages)
        self.assertFalse(User.objects.filter(username="bob").exists())

    def test_path2_invalid_details(self):
        """D1 false, D2 true -> ValidationError"""
        with self.assertRaises(ValidationError):
            self.handler.registerUser("bob", "bad-email", "123")
        self.assertFalse(User.objects.filter(username="bob").exists())

    def test_path3_success(self):
        """D1 false, D2 false, D3 false -> returns saved User"""
        user = self.handler.registerUser("  bob ", "bob@ilstu.edu", STRONG_PASSWORD)
        self.assertEqual(user.username, "bob")
        self.assertTrue(user.check_password(STRONG_PASSWORD))
        self.assertNotEqual(user.password, STRONG_PASSWORD)

    def test_path4_integrity_error(self):
        """D1 F, D2 F, D3 true (race: name taken between check and save)"""
        with patch.object(User.objects, "create_user", side_effect=IntegrityError):
            with self.assertRaises(ValidationError) as ctx:
                self.handler.registerUser("bob", "bob@ilstu.edu", STRONG_PASSWORD)
        self.assertEqual(ctx.exception.messages, ["That username is already taken."])


class LoginControllerBasisPathTests(TestCase):
    """
    AuthController.login
    Decisions:
      D1  request.method != "POST"
      D2  user is None
    V(G) = 2 + 1 = 3 paths
    """

    def setUp(self):
        User.objects.create_user("alice", "alice@ilstu.edu", STRONG_PASSWORD)
        self.url = reverse("api-login")

    def test_path1_get_request(self):
        """D1 true -> redirect to login, nobody logged in"""
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_path2_wrong_password(self):
        """D1 false, D2 true -> redirect to login, nobody logged in"""
        response = self.client.post(self.url, {"username": "alice", "password": "wrong"})
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_path3_correct_credentials(self):
        """D1 false, D2 false -> logged in, redirect home"""
        response = self.client.post(self.url, {"username": "alice", "password": STRONG_PASSWORD})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)


class RegisterControllerBasisPathTests(TestCase):
    """
    AuthController.register
    Decisions:
      D1  request.method != "POST"
      D2  except ValidationError
    V(G) = 2 + 1 = 3 paths
    """

    def setUp(self):
        self.url = reverse("api-register")

    def test_path1_get_request(self):
        """D1 true -> redirect to register, no user created"""
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("register"), fetch_redirect_response=False)
        self.assertEqual(User.objects.count(), 0)

    def test_path2_invalid_input(self):
        """D1 false, D2 true -> back to register with error messages"""
        response = self.client.post(self.url, {"username": "bob", "email": "x", "password": "1"})
        self.assertRedirects(response, reverse("register"), fetch_redirect_response=False)
        self.assertEqual(User.objects.count(), 0)
        messages = [str(m) for m in response.wsgi_request._messages]
        self.assertIn("Enter a valid email address.", messages)

    def test_path3_valid_input(self):
        """D1 false, D2 false -> user created, redirect to login"""
        response = self.client.post(self.url, {"username": "bob", "email": "bob@ilstu.edu",
                                               "password": STRONG_PASSWORD})
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertTrue(User.objects.filter(username="bob").exists())