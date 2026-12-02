from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .handlers import AuthHandler


class CourseController:
    def search(self, request):
        pass

    def filter(self, request):
        pass

    def sort(self, request):
        pass

    def coursePage(self, request, courseID):
        pass

    def saveCourse(self, request, courseID):
        pass    

    def savedCourses(self, request):
        pass
    
    def uploadCourse(self, request):
        pass

    def editCourse(self, request, courseID):
        pass    

    def deleteCourse(self, request, courseID):
        pass

    def addMaterialLink(self, request, courseID):
        pass

    def editReview(self, request, reviewID):
        pass

    def createReview(self, request, courseID):
        pass

    def deleteReview(self, request, reviewID):
        pass

    def replyToReview(self, request, reviewID):
        pass

    def deleteReply(self, request, replyID):
        pass

    def voteOnReview(self, request, reviewID):
        pass


class UserController:
    def __init__(self):
        self.authHandler = AuthHandler()

    def _showErrors(self, request, error: ValidationError):
        for message in error.messages:
            messages.error(request, message)

    def login(self, request):
        if request.method != "POST":
            return redirect("login")
        user = self.authHandler.login(request.POST.get("username", ""),
                                      request.POST.get("password", ""))
        if user is None:
            messages.error(request, "Invalid username or password.")
            return redirect("login")
        auth_login(request, user)
        messages.success(request, "Logged in.")
        return redirect("home")

    def logout(self, request):
        if request.method != "POST":
            return redirect("home")
        # self.authHandler.logout(request.user)
        auth_logout(request)
        messages.info(request, "Logged out.")
        return redirect("home")

    def register(self, request):
        if request.method != "POST":
            return redirect("register")
        try:
            self.authHandler.registerUser(request.POST.get("username", ""),
                                          request.POST.get("email", ""),
                                          request.POST.get("password", ""))
        except ValidationError as e:
            self._showErrors(request, e)
            return redirect("register")
        messages.success(request, "Registered. You can log in now.")
        return redirect("login")

    def editAccount(self, request):
        if request.method != "POST":
            return redirect("edit-account")
        password = request.POST.get("password", "")
        try:
            with transaction.atomic():  # both changes save, or neither does
                self.authHandler.editAccount(request.user,
                                             request.POST.get("username", ""),
                                             request.POST.get("email", ""))
                if password:
                    self.authHandler.changePassword(request.user, password)
        except ValidationError as e:
            request.user.refresh_from_db()  # undo in-memory changes
            self._showErrors(request, e)
            return redirect("edit-account")
        if password:
            update_session_auth_hash(request, request.user)
        messages.success(request, "Account updated.")
        return redirect("account")

    def deleteAccount(self, request):
        if request.method != "POST":
            return redirect("account")
        self.authHandler.deleteAccount(request.user)
        auth_logout(request)
        messages.info(request, "Account deleted.")
        return redirect("home")