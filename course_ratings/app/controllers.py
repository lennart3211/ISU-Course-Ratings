from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .handlers import AuthHandler
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.shortcuts import render

from .course_helpers import (courseFormPage, courseFromForm, courseHandler, courseListPage,
                             getReply, getReview, needsLogin, readScore, run, showError,
                             toCoursePage)
from .models import CourseMaterialLink, Department, MaterialType, Reply, Review


class CourseController:
    def search(self, request):
        """Search courses by title or catalog number, e.g. "IT 326"."""
        loginPage = needsLogin(request)
        if loginPage:
            return loginPage
        name = request.GET.get("q", "")
        courses = courseHandler.searchByName(name)
        heading = f'Results for "{name}"' if name.strip() else "All courses"
        return courseListPage(request, courses, heading)

    def filter(self, request):
        """Show only the courses in one department."""
        loginPage = needsLogin(request)
        if loginPage:
            return loginPage
        department = Department.objects.filter(pk=request.GET.get("department") or None).first()
        if department is None:
            return redirect("course-search")
        courses = courseHandler.filterByDepartment(department)
        return courseListPage(request, courses, department.name)

    def sort(self, request):
        """List courses by average rating, highest first unless order=asc."""
        loginPage = needsLogin(request)
        if loginPage:
            return loginPage
        ascending = request.GET.get("order") == "asc"
        courses = courseHandler.sortByRating(ascending)
        heading = "Lowest rated first" if ascending else "Highest rated first"
        return courseListPage(request, courses, heading)

    def coursePage(self, request, courseID):
        loginPage = needsLogin(request)
        if loginPage:
            return loginPage
        try:
            course = courseHandler.getCoursePage(courseID)
        except ObjectDoesNotExist as error:
            showError(request, error)
            return redirect("course-search")
        sortByScore = request.GET.get("sort") == "helpful"
        reviews = courseHandler.getReviews(course, sortByScore)
        return render(request, "app/course_detail.html", {
            "course": course,
            "reviews": reviews,
            "links": course.getMaterialLinks(),
            "myReview": next((r for r in reviews if r.user_id == request.user.pk), None),
            "votedOn": set(request.user.reviewVotes.values_list("review_id", flat=True)),
            "isSaved": course.savedBy.filter(pk=request.user.pk).exists(),
            "sortByScore": sortByScore,
            "materialTypes": MaterialType.choices,
        })

    def saveCourse(self, request, courseID):
        return run(request,
                   lambda: courseHandler.saveCourse(request.user, courseHandler.getCoursePage(courseID)),
                   "Course saved.", toCoursePage(courseID))

    def savedCourses(self, request):
        loginPage = needsLogin(request)
        if loginPage:
            return loginPage
        return render(request, "app/saved_courses.html",
                      {"courses": courseHandler.getSavedCourses(request.user)})
    
    def uploadCourse(self, request):
        """Admin: GET shows the empty course form, POST adds the course."""
        if not request.user.is_staff:
            messages.error(request, "Only admins can add courses.")
            return redirect("course-search")
        if request.method != "POST":
            return courseFormPage(request)
        try:
            course = courseFromForm(request)
            courseHandler.uploadCourse(request.user, course)
        except (PermissionDenied, ValidationError) as error:
            showError(request, error)
            return redirect("course-upload")
        messages.success(request, "Course added.")
        return redirect("course-detail", course.courseID)

    def editCourse(self, request, courseID):
        """Admin: GET shows the course form filled in, POST saves the changes."""
        if not request.user.is_staff:
            messages.error(request, "Only admins can edit courses.")
            return redirect("course-search")
        if request.method != "POST":
            try:
                return courseFormPage(request, courseHandler.getCoursePage(courseID))
            except ObjectDoesNotExist as error:
                showError(request, error)
                return redirect("course-search")
        try:
            course = courseFromForm(request, courseID)
        except ValidationError as error:  # invalid input
            showError(request, error)
            return redirect("course-edit", courseID)
        return run(request, lambda: courseHandler.editCourse(request.user, course),
                   "Course updated.", toCoursePage(courseID))

    def deleteCourse(self, request, courseID):
        if request.method != "POST":
            return redirect("course-detail", courseID)
        try:
            courseHandler.deleteCourse(request.user, courseHandler.getCoursePage(courseID))
        except (PermissionDenied, ObjectDoesNotExist) as error:
            showError(request, error)
            return redirect("course-search")
        messages.success(request, "Course deleted, along with its reviews.")
        return redirect("course-search")

    def addMaterialLink(self, request, courseID):
        def action():
            course = courseHandler.getCoursePage(courseID)
            link = CourseMaterialLink(url=request.POST.get("url", "").strip(),
                                      title=request.POST.get("title", "").strip() or "Course material",
                                      type=request.POST.get("type", MaterialType.OTHER))
            courseHandler.addMaterialLink(request.user, course, link)
        return run(request, action, "Link added.", toCoursePage(courseID))

    def editReview(self, request, reviewID):
        review = Review.objects.filter(reviewID=reviewID).first()
        goTo = toCoursePage(review.course_id) if review else "course-search"
        def action():
            courseHandler.editReview(request.user, getReview(reviewID), readScore(request),
                                     request.POST.get("text", ""))
        return run(request, action, "Review updated.", goTo)

    def createReview(self, request, courseID):
        def action():
            course = courseHandler.getCoursePage(courseID)
            courseHandler.createReview(request.user, course, readScore(request),
                                       request.POST.get("text", ""))
        return run(request, action, "Thanks! Your review was posted.", toCoursePage(courseID))

    def deleteReview(self, request, reviewID):
        review = Review.objects.filter(reviewID=reviewID).first()
        goTo = toCoursePage(review.course_id) if review else "course-search"
        def action():
            review = getReview(reviewID)
            if review.user_id == request.user.pk:
                courseHandler.deleteReview(request.user, review)
            else:
                courseHandler.adminDeleteReview(request.user, review)
        return run(request, action, "Review deleted.", goTo)

    def replyToReview(self, request, reviewID):
        review = Review.objects.filter(reviewID=reviewID).first()
        goTo = toCoursePage(review.course_id) if review else "course-search"
        def action():
            courseHandler.replyToReview(request.user, getReview(reviewID),
                                        request.POST.get("text", ""))
        return run(request, action, "Reply posted.", goTo)

    def deleteReply(self, request, replyID):
        reply = Reply.objects.select_related("review").filter(replyID=replyID).first()
        goTo = toCoursePage(reply.review.course_id) if reply else "course-search"
        def action():
            reply = getReply(replyID)
            if reply.user_id == request.user.pk:
                courseHandler.deleteReply(request.user, reply)
            else:
                courseHandler.adminDeleteReply(request.user, reply)
        return run(request, action, "Reply deleted.", goTo)

    def voteOnReview(self, request, reviewID):
        review = Review.objects.filter(reviewID=reviewID).first()
        goTo = toCoursePage(review.course_id) if review else "course-search"
        def action():
            isHelpful = request.POST.get("isHelpful") == "yes"
            courseHandler.voteOnReview(request.user, getReview(reviewID), isHelpful)
        return run(request, action, "Thanks for voting.", goTo)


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
AuthController = UserController