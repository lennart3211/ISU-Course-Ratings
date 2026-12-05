"""Small helpers shared by the CourseController methods in controllers.py.

They keep each controller method short: check login, turn errors into messages,
read form fields, and render the course list page.
"""
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

from .course_handler import CourseHandler
from .models import Course, CourseLevel, Department, Reply, Review

courseHandler = CourseHandler()

COURSES_PER_PAGE = 50


def needsLogin(request):
    """Returns a redirect to the login page if nobody is logged in, otherwise None."""
    if not request.user.is_authenticated:
        messages.error(request, "Please log in or create an account to browse courses.")
        return redirect("login")
    return None


def showError(request, error: Exception) -> None:
    if isinstance(error, ValidationError):
        for message in error.messages:
            messages.error(request, message)
    else:
        messages.error(request, str(error) or "Something went wrong.")


def run(request, action, success: str, goTo):
    """Runs action(); on success shows the message, on failure shows the error.
    Either way the user is sent to goTo (a URL name plus kwargs, or a callable)."""
    if request.method != "POST":
        return redirect(*goTo) if isinstance(goTo, tuple) else redirect(goTo)
    try:
        action()
        if success:
            messages.success(request, success)
    except (PermissionDenied, ValidationError, ObjectDoesNotExist, ValueError) as error:
        showError(request, error)
    return redirect(*goTo) if isinstance(goTo, tuple) else redirect(goTo)


def toCoursePage(courseID):
    return ("course-detail", courseID)


def getReview(reviewID: int) -> Review:
    try:
        return Review.objects.select_related("course").get(reviewID=reviewID)
    except Review.DoesNotExist:
        raise ObjectDoesNotExist("That review no longer exists.")


def getReply(replyID: int) -> Reply:
    try:
        return Reply.objects.select_related("review__course").get(replyID=replyID)
    except Reply.DoesNotExist:
        raise ObjectDoesNotExist("That reply no longer exists.")


def readScore(request) -> int:
    try:
        score = int(request.POST.get("score", ""))
    except ValueError:
        raise ValidationError("Pick a score from 1 to 5.")
    if score not in range(1, 6):
        raise ValidationError("Pick a score from 1 to 5.")
    return score


def courseFromForm(request, courseID: int | None = None) -> Course:
    """Builds a Course from the upload/edit form. Raises ValidationError on bad input."""
    post = request.POST
    errors = []
    title = post.get("title", "").strip()
    catalogNumber = post.get("catalogNumber", "").strip().upper()
    if not title:
        errors.append("Course title is required.")
    if not catalogNumber:
        errors.append("Catalog number is required.")
    department = Department.objects.filter(pk=post.get("department") or None).first()
    if department is None:
        errors.append("Pick a department.")
    level = post.get("level", CourseLevel.UNDERGRADUATE)
    if level not in CourseLevel.values:
        errors.append("Pick a course level.")
    try:
        credits = int(post.get("credits", "") or 0)
        if credits < 0:
            raise ValueError
    except ValueError:
        errors.append("Credits must be a whole number.")
        credits = 0
    if errors:
        raise ValidationError(errors)
    course = Course(title=title, catalogNumber=catalogNumber, level=level,
                    description=post.get("description", "").strip(), credits=credits,
                    department=department)
    if courseID is not None:
        course.courseID = courseID
    return course


def courseListPage(request, courses, heading: str):
    page = Paginator(courses, COURSES_PER_PAGE).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "app/courses.html", {
        "page": page,
        "total": len(courses),
        "heading": heading,
        "departments": Department.objects.all(),
        "q": request.GET.get("q", ""),
        "selectedDepartment": request.GET.get("department", ""),
        "order": request.GET.get("order", ""),
        "query": query.urlencode(),
    })


def courseFormPage(request, course=None):
    return render(request, "app/course_form.html", {
        "course": course,
        "departments": Department.objects.all(),
        "levels": CourseLevel.choices,
    })
