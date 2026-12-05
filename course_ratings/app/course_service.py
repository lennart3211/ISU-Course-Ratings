"""CourseService: the business rules for courses, reviews, replies and votes.

It does not check who is allowed to do something; CourseHandler does that first.
"""
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q

from .models import Course, CourseMaterialLink, Department, Reply, Review, ReviewVote


class CourseService:
    # --- finding courses ---
    def searchByName(self, name: str):
        """Courses whose title or catalog number (e.g. "IT 326") contains the text."""
        name = name.strip()
        courses = Course.objects.select_related("department")
        if not name:
            return list(courses.all())
        return list(courses.filter(Q(title__icontains=name) | Q(catalogNumber__icontains=name)))

    def filterByDepartment(self, department: Department):
        return list(Course.objects.select_related("department").filter(department=department))

    def sortByRating(self, ascending: bool):
        order = "averageRating" if ascending else "-averageRating"
        return list(Course.objects.select_related("department").order_by(order, "catalogNumber"))

    def getCourse(self, courseID: int) -> Course:
        try:
            return Course.objects.select_related("department").get(courseID=courseID)
        except ObjectDoesNotExist:
            raise ObjectDoesNotExist(f"Course {courseID} was not found.")

    # --- managing courses (admin) ---
    def createCourse(self, course: Course) -> None:
        course.full_clean(exclude=["courseID"])
        course.save()

    def updateCourse(self, course: Course) -> None:
        course._state.adding = False  # it replaces the existing row with the same courseID
        course.full_clean()
        course.save()

    def deleteCourse(self, course: Course) -> None:
        course.delete()  # its reviews, replies, votes and links are deleted with it

    def addMaterialLink(self, course: Course, link: CourseMaterialLink) -> None:
        course.addMaterialLink(link)

    # --- saved courses ---
    def saveCourseForUser(self, user, course: Course) -> None:
        course.savedBy.add(user)

    def getSavedCourses(self, user):
        return list(user.savedCourses.select_related("department").all())

    # --- reviews ---
    def addReview(self, user, course: Course, score: int, text: str) -> Review:
        if Review.objects.filter(course=course, user=user).exists():
            raise ValidationError("You have already reviewed this course. Edit your review instead.")
        review = Review(user=user, course=course, score=score, text=text.strip())
        review.full_clean(exclude=["course"])
        try:
            with transaction.atomic():
                course.addReview(review)
        except IntegrityError:
            raise ValidationError("You have already reviewed this course. Edit your review instead.")
        return review

    def updateReview(self, review: Review, score: int, text: str) -> None:
        review.course.editReview(review, score, text.strip())

    def deleteReview(self, review: Review) -> None:
        review.course.deleteReview(review)

    def getReviews(self, course: Course, sortByScore: bool):
        reviews = course.reviews.select_related("user").prefetch_related("replies__user", "votes")
        if sortByScore:
            return sorted(reviews, key=lambda r: (-r.getHelpfulnessScore(), -r.date.timestamp()))
        return list(reviews)  # newest first

    # --- replies ---
    def addReply(self, user, review: Review, text: str) -> Reply:
        reply = Reply(user=user, text=text.strip())
        review.addReply(reply)
        return reply

    def deleteReply(self, reply: Reply) -> None:
        reply.review.deleteReply(reply)

    # --- votes ---
    def recordVote(self, user, review: Review, isHelpful: bool) -> None:
        if review.user_id == user.pk:
            raise ValidationError("You can't vote on your own review.")
        if ReviewVote.objects.filter(user=user, review=review).exists():
            raise ValidationError("You have already voted on this review.")
        try:
            ReviewVote.objects.create(user=user, review=review, isHelpful=isHelpful)
        except IntegrityError:
            raise ValidationError("You have already voted on this review.")
