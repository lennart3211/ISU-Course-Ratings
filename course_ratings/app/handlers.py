from django.contrib.auth import authenticate
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError


class UserHandler:
    def login(self, username: str, password: str) -> User | None:
        """Returns the user if the credentials are correct, otherwise None."""
        return authenticate(username=username, password=password)

    def registerUser(self, username: str, email: str, password: str) -> User:
        username, email = username.strip(), email.strip()
        errors = self._validateDetails(username, email)
        if not password:
            errors.append("Password is required.")
        else:
            errors += self._validateNewPassword(password, User(username=username, email=email))
        if errors:
            raise ValidationError(errors)
        try:
            return User.objects.create_user(username=username, email=email, password=password)
        except IntegrityError:
            raise ValidationError("That username is already taken.")

    def editAccount(self, user: User, username: str, email: str) -> None:
        username, email = username.strip(), email.strip()
        errors = self._validateDetails(username, email, user)
        if errors:
            raise ValidationError(errors)
        user.username = username
        user.email = email
        try:
            user.save()
        except IntegrityError:
            raise ValidationError("That username is already taken.")

    def deleteAccount(self, user: User) -> None:
        user.delete()

    def changePassword(self, user: User, password: str) -> None:
        errors = self._validateNewPassword(password, user)
        if errors:
            raise ValidationError(errors)
        user.set_password(password)
        user.save()

    def _validateDetails(self, username: str, email: str, user: User | None = None) -> list[str]:
        errors = []
        if not username or not email:
            return ["Username and email are required."]
        taken = User.objects.filter(username__iexact=username)
        if user is not None:
            taken = taken.exclude(pk=user.pk)
        if taken.exists():
            errors.append("That username is already taken.")
        try:
            validate_email(email)
        except ValidationError:
            errors.append("Enter a valid email address.")
        return errors

    def _validateNewPassword(self, password: str, user: User) -> list[str]:
        try:
            validate_password(password, user=user)
            return []
        except ValidationError as e:
            return list(e.messages)
AuthHandler = UserHandler