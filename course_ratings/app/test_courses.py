"""Tests for the course features: CourseService rules, CourseHandler permissions and the
CourseController pages.

Run with:  cd course_ratings && python manage.py test app
"""
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from .course_handler import CourseHandler
from .models import Course, CourseMaterialLink, Department, Reply, Review

PASSWORD = "Tr0ub4dor&3xyz"


class CourseTestData(TestCase):
    def setUp(self):
        Course.objects.all().delete()  # start from an empty catalog
        Department.objects.all().delete()
        self.handler = CourseHandler()
        self.dept = Department.objects.create(departmentCode="IT", name="Information Technology")
        self.other = Department.objects.create(departmentCode="MAT", name="Mathematics")
        self.course = Course.objects.create(title="Software Engineering", catalogNumber="IT 326",
                                            credits=3, department=self.dept)
        self.math = Course.objects.create(title="Calculus I", catalogNumber="MAT 145",
                                          credits=4, department=self.other)
        self.alice = User.objects.create_user("alice", "alice@ilstu.edu", PASSWORD)
        self.bob = User.objects.create_user("bob", "bob@ilstu.edu", PASSWORD)
        self.admin = User.objects.create_user("boss", "boss@ilstu.edu", PASSWORD, is_staff=True)


class CourseCatalogTests(TestCase):
    def test_catalog_loaded_from_csv(self):
        """The data migration loads course_data.csv, e.g. IT 326."""
        self.assertGreater(Course.objects.count(), 4000)
        self.assertTrue(Course.objects.filter(catalogNumber="IT 326").exists())


class CourseServiceAndHandlerTests(CourseTestData):
    def test_search_by_name_or_number(self):
        self.assertEqual(self.handler.searchByName("software"), [self.course])
        self.assertEqual(self.handler.searchByName("it 326"), [self.course])

    def test_filter_by_department(self):
        self.assertEqual(self.handler.filterByDepartment(self.other), [self.math])

    def test_sort_by_rating(self):
        self.handler.createReview(self.alice, self.course, 5, "")
        self.handler.createReview(self.alice, self.math, 2, "")
        self.assertEqual(self.handler.sortByRating(ascending=False)[0], self.course)
        self.assertEqual(self.handler.sortByRating(ascending=True)[0], self.math)

    def test_review_updates_average(self):
        self.handler.createReview(self.alice, self.course, 5, "Great")
        self.handler.createReview(self.bob, self.course, 2, "")
        self.course.refresh_from_db()
        self.assertEqual(self.course.getAverageRating(), 3.5)

    def test_one_review_per_course(self):
        self.handler.createReview(self.alice, self.course, 4, "")
        with self.assertRaises(ValidationError):
            self.handler.createReview(self.alice, self.course, 5, "again")

    def test_score_must_be_1_to_5(self):
        with self.assertRaises(ValidationError):
            self.handler.createReview(self.alice, self.course, 6, "")

    def test_only_owner_edits_review(self):
        review = self.handler.createReview(self.alice, self.course, 4, "ok")
        with self.assertRaises(PermissionDenied):
            self.handler.editReview(self.bob, review, 1, "hacked")
        self.handler.editReview(self.alice, review, 2, "changed my mind")
        review.refresh_from_db()
        self.assertEqual((review.score, review.text), (2, "changed my mind"))
        self.assertIsNotNone(review.editedAt)

    def test_admin_can_delete_any_review(self):
        review = self.handler.createReview(self.alice, self.course, 4, "")
        with self.assertRaises(PermissionDenied):
            self.handler.adminDeleteReview(self.bob, review)
        self.handler.adminDeleteReview(self.admin, review)
        self.assertFalse(Review.objects.exists())
        self.course.refresh_from_db()
        self.assertEqual(self.course.averageRating, 0.0)

    def test_reply_and_delete_reply(self):
        review = self.handler.createReview(self.alice, self.course, 4, "")
        reply = self.handler.replyToReview(self.bob, review, "Agreed!")
        self.assertEqual(review.getReplies(), [reply])
        with self.assertRaises(PermissionDenied):
            self.handler.deleteReply(self.alice, reply)
        self.handler.deleteReply(self.bob, reply)
        self.assertFalse(Reply.objects.exists())

    def test_vote_once_and_not_on_own_review(self):
        review = self.handler.createReview(self.alice, self.course, 4, "")
        with self.assertRaises(ValidationError):
            self.handler.voteOnReview(self.alice, review, True)
        self.handler.voteOnReview(self.bob, review, True)
        with self.assertRaises(ValidationError):
            self.handler.voteOnReview(self.bob, review, False)
        self.assertEqual(review.getHelpfulnessScore(), 1)

    def test_save_course(self):
        self.handler.saveCourse(self.alice, self.course)
        self.assertEqual(self.handler.getSavedCourses(self.alice), [self.course])

    def test_only_admin_manages_courses(self):
        new = Course(title="Databases", catalogNumber="IT 168", department=self.dept)
        with self.assertRaises(PermissionDenied):
            self.handler.uploadCourse(self.alice, new)
        self.handler.uploadCourse(self.admin, new)
        self.assertTrue(Course.objects.filter(catalogNumber="IT 168").exists())

    def test_material_link_must_be_valid_url(self):
        bad = CourseMaterialLink(url="not a link", title="Book")
        with self.assertRaises(ValidationError):
            self.handler.addMaterialLink(self.admin, self.course, bad)
        good = CourseMaterialLink(url="https://example.com/book", title="Book")
        self.handler.addMaterialLink(self.admin, self.course, good)
        self.assertEqual(self.course.getMaterialLinks(), [good])


class CourseControllerTests(CourseTestData):
    def test_browsing_needs_login(self):
        response = self.client.get(reverse("course-search"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)

    def test_search_page(self):
        self.client.login(username="alice", password=PASSWORD)
        response = self.client.get(reverse("course-search"), {"q": "326"})
        self.assertContains(response, "Software Engineering")
        self.assertNotContains(response, "Calculus I")

    def test_post_review_from_course_page(self):
        self.client.login(username="alice", password=PASSWORD)
        url = reverse("review-create", args=[self.course.courseID])
        response = self.client.post(url, {"score": "4", "text": "Lots of group work"})
        self.assertRedirects(response, reverse("course-detail", args=[self.course.courseID]))
        page = self.client.get(reverse("course-detail", args=[self.course.courseID]))
        self.assertContains(page, "Lots of group work")

    def test_student_cannot_edit_course(self):
        self.client.login(username="alice", password=PASSWORD)
        self.client.post(reverse("course-edit", args=[self.course.courseID]),
                         {"title": "Hacked", "catalogNumber": "IT 326", "department": self.dept.pk})
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Software Engineering")

    def test_admin_edits_course(self):
        """Matches the Edit Course sequence diagram."""
        self.handler.createReview(self.alice, self.course, 5, "")
        self.client.login(username="boss", password=PASSWORD)
        url = reverse("course-edit", args=[self.course.courseID])
        # invalid input -> redirect back to the form
        response = self.client.post(url, {"title": "", "catalogNumber": "IT 326"})
        self.assertRedirects(response, url, fetch_redirect_response=False)
        # valid input -> saved, redirect to the course page, rating kept
        response = self.client.post(url, {"title": "Intro to Software Engineering",
                                          "catalogNumber": "IT 326", "department": self.dept.pk,
                                          "level": "UNDERGRADUATE", "credits": "3"})
        self.assertRedirects(response, reverse("course-detail", args=[self.course.courseID]),
                             fetch_redirect_response=False)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Intro to Software Engineering")
        self.assertEqual(self.course.averageRating, 5.0)
