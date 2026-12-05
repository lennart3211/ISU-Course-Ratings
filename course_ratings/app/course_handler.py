"""CourseHandler: checks who is allowed to do what, then hands the work to CourseService.

- Browsing, saving, reviewing, replying and voting need a logged-in user.
- Uploading, editing and deleting courses and adding material links need an admin
  (a User with is_staff set).
- A user may edit or delete only their own review or reply; an admin may delete anyone's
  (adminDeleteReview / adminDeleteReply).
"""
from django.core.exceptions import PermissionDenied

from .course_service import CourseService
from .models import Course, CourseMaterialLink, Department, Reply, Review


class CourseHandler:
    def __init__(self, courseService: CourseService | None = None):
        self.courseService = courseService or CourseService()

    # --- permission checks ---
    @staticmethod
    def _requireLogin(user) -> None:
        if user is None or not user.is_authenticated:
            raise PermissionDenied("Please log in first.")

    @classmethod
    def _requireAdmin(cls, user) -> None:
        cls._requireLogin(user)
        if not user.is_staff:
            raise PermissionDenied("Only admins can do this.")

    @classmethod
    def _requireOwner(cls, user, item) -> None:
        cls._requireLogin(user)
        if item.user_id != user.pk:
            raise PermissionDenied("You can only change your own posts.")

    # --- finding courses ---
    def searchByName(self, name: str):
        return self.courseService.searchByName(name)

    def filterByDepartment(self, department: Department):
        return self.courseService.filterByDepartment(department)

    def sortByRating(self, ascending: bool):
        return self.courseService.sortByRating(ascending)

    def getCoursePage(self, courseID: int) -> Course:
        return self.courseService.getCourse(courseID)

    # --- saved courses ---
    def saveCourse(self, user, course: Course) -> None:
        self._requireLogin(user)
        self.courseService.saveCourseForUser(user, course)

    def getSavedCourses(self, user):
        self._requireLogin(user)
        return self.courseService.getSavedCourses(user)

    # --- managing courses (admin only) ---
    def uploadCourse(self, user, course: Course) -> None:
        self._requireAdmin(user)
        self.courseService.createCourse(course)

    def editCourse(self, user, course: Course) -> None:
        self._requireAdmin(user)
        existingCourse = self.courseService.getCourse(course.courseID)
        course.averageRating = existingCourse.averageRating  # the rating comes from reviews
        self.courseService.updateCourse(course)

    def deleteCourse(self, user, course: Course) -> None:
        self._requireAdmin(user)
        self.courseService.deleteCourse(course)

    def addMaterialLink(self, user, course: Course, link: CourseMaterialLink) -> None:
        self._requireAdmin(user)
        self.courseService.addMaterialLink(course, link)

    # --- reviews ---
    def createReview(self, user, course: Course, score: int, text: str) -> Review:
        self._requireLogin(user)
        return self.courseService.addReview(user, course, score, text)

    def editReview(self, user, review: Review, score: int, text: str) -> None:
        self._requireOwner(user, review)
        self.courseService.updateReview(review, score, text)

    def deleteReview(self, user, review: Review) -> None:
        self._requireOwner(user, review)
        self.courseService.deleteReview(review)

    def adminDeleteReview(self, user, review: Review) -> None:
        self._requireAdmin(user)
        self.courseService.deleteReview(review)

    def getReviews(self, course: Course, sortByScore: bool):
        return self.courseService.getReviews(course, sortByScore)

    # --- replies ---
    def replyToReview(self, user, review: Review, text: str) -> Reply:
        self._requireLogin(user)
        return self.courseService.addReply(user, review, text)

    def deleteReply(self, user, reply: Reply) -> None:
        self._requireOwner(user, reply)
        self.courseService.deleteReply(reply)

    def adminDeleteReply(self, user, reply: Reply) -> None:
        self._requireAdmin(user)
        self.courseService.deleteReply(reply)

    # --- votes ---
    def voteOnReview(self, user, review: Review, isHelpful: bool) -> None:
        self._requireLogin(user)
        self.courseService.recordVote(user, review, isHelpful)
