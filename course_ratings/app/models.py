"""Course side of the class diagram: Department, Course, CourseMaterialLink, Review, Reply.

Accounts use Django's built-in User (see handlers.UserHandler); an admin is a User with
is_staff set. Following the diagram, each owner holds the CRUD operations for the parts it
is composed of: Course for its reviews and material links, Review for its replies.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Avg
from django.utils import timezone


class CourseLevel(models.TextChoices):
    UNDERGRADUATE = "UNDERGRADUATE", "Undergraduate"
    GRADUATE = "GRADUATE", "Graduate"


class MaterialType(models.TextChoices):
    TEXTBOOK = "TEXTBOOK", "Textbook"
    OTHER = "OTHER", "Other"


class Department(models.Model):
    departmentCode = models.CharField(max_length=20)
    name = models.CharField(max_length=200, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Course(models.Model):
    courseID = models.AutoField(primary_key=True)
    title = models.CharField(max_length=300)
    catalogNumber = models.CharField(max_length=30)
    level = models.CharField(max_length=20, choices=CourseLevel.choices,
                             default=CourseLevel.UNDERGRADUATE)
    description = models.TextField(blank=True)
    credits = models.PositiveIntegerField(default=3)
    averageRating = models.FloatField(default=0.0)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="courses")
    # User "saves" Course (0..* to 0..*)
    savedBy = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="savedCourses",
                                     blank=True)

    class Meta:
        ordering = ["catalogNumber"]

    def __str__(self):
        return f"{self.catalogNumber}: {self.title}"

    # --- reviews (composition: Course 1 *-- 0..* Review) ---
    def addReview(self, review: "Review") -> None:
        review.course = self
        review.save()
        self.recalculateAverage()

    def editReview(self, review: "Review", score: int, text: str) -> None:
        review.score = score
        review.text = text
        review.editedAt = timezone.now()
        review.full_clean()
        review.save()
        self.recalculateAverage()

    def deleteReview(self, review: "Review") -> None:
        review.delete()
        self.recalculateAverage()

    def getReviews(self):
        return list(self.reviews.all())

    # --- material links (composition: Course 1 *-- 0..* CourseMaterialLink) ---
    def addMaterialLink(self, link: "CourseMaterialLink") -> None:
        link.course = self
        if not link.validateURL():
            raise ValidationError("Enter a valid link starting with http:// or https://.")
        link.save()

    def editMaterialLink(self, link: "CourseMaterialLink", url: str, title: str,
                         type: str) -> None:
        link.url, link.title, link.type = url, title, type
        if not link.validateURL():
            raise ValidationError("Enter a valid link starting with http:// or https://.")
        link.save()

    def deleteMaterialLink(self, link: "CourseMaterialLink") -> None:
        link.delete()

    def getMaterialLinks(self):
        return list(self.materialLinks.all())

    # --- rating ---
    def getAverageRating(self) -> float:
        return self.averageRating

    def recalculateAverage(self) -> None:
        average = self.reviews.aggregate(avg=Avg("score"))["avg"]
        self.averageRating = round(average, 2) if average is not None else 0.0
        self.save(update_fields=["averageRating"])


class CourseMaterialLink(models.Model):
    linkID = models.AutoField(primary_key=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="materialLinks")
    url = models.CharField(max_length=500)
    title = models.CharField(max_length=200)
    type = models.CharField(max_length=20, choices=MaterialType.choices,
                            default=MaterialType.OTHER)

    def __str__(self):
        return self.title

    def validateURL(self) -> bool:
        try:
            URLValidator(schemes=["http", "https"])(self.url)
            return True
        except ValidationError:
            return False


class Review(models.Model):
    reviewID = models.AutoField(primary_key=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="reviews")
    # User "writes" Review
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="reviews")
    score = models.PositiveSmallIntegerField()  # {1..5}
    text = models.TextField(blank=True)  # the comment is optional
    date = models.DateTimeField(default=timezone.now)
    editedAt = models.DateTimeField(null=True, blank=True)  # [0..1]

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["course", "user"],
                                               name="one_review_per_user_per_course")]

    def __str__(self):
        return f"{self.user} on {self.course.catalogNumber}: {self.score}/5"

    def clean(self):
        if self.score not in range(1, 6):
            raise ValidationError("The score must be from 1 to 5.")

    # --- replies (composition: Review 1 *-- 0..* Reply) ---
    def addReply(self, reply: "Reply") -> None:
        reply.review = self
        reply.full_clean(exclude=["review", "user"])
        reply.save()

    def editReply(self, reply: "Reply", text: str) -> None:
        reply.text = text
        reply.full_clean(exclude=["review", "user"])
        reply.save()

    def deleteReply(self, reply: "Reply") -> None:
        reply.delete()

    def getReplies(self):
        return list(self.replies.all())

    def getHelpfulnessScore(self) -> int:
        """Helpful votes minus not-helpful votes."""
        helpful = self.votes.filter(isHelpful=True).count()
        return helpful - (self.votes.count() - helpful)


class ReviewVote(models.Model):
    """User "votes on" Review: one vote per user per review."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="reviewVotes")
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="votes")
    isHelpful = models.BooleanField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "review"],
                                               name="one_vote_per_user_per_review")]


class Reply(models.Model):
    replyID = models.AutoField(primary_key=True)
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="replies")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="replies")
    text = models.TextField()
    date = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return self.text[:40]
