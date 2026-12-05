from django.contrib.auth.decorators import login_required
from django.urls import path

from . import views
from .controllers import AuthController
from .controllers import CourseController

authController = AuthController()

urlpatterns = [
    path('', views.home, name='home'),
    path('courses/<slug:courseSlug>/', views.course_page, name='course-page'),
    path('login/', views.login, name='login'),
    path('register/', views.register, name='register'),
    path('account/', views.account, name='account'),
    path('edit-account/', views.edit_account, name='edit-account'),
    path('api/account/register/', authController.register, name='api-register'),
    path('api/account/login/', authController.login, name='api-login'),
    path('api/account/logout/', authController.logout, name='api-logout'),
    path('api/account/edit/', login_required(authController.editAccount), name='api-edit-account'),
    path('api/account/delete/', login_required(authController.deleteAccount), name='api-delete-account'),
]

# Course pages (CourseController). These use "browse/", "course/", "review/" and "reply/"
# so they don't clash with the "courses/<slug>/" route above.
courseController = CourseController()

urlpatterns += [
    path('browse/', courseController.search, name='course-search'),
    path('browse/department/', courseController.filter, name='course-filter'),
    path('browse/top-rated/', courseController.sort, name='course-sort'),
    path('saved/', courseController.savedCourses, name='saved-courses'),
    path('course/new/', courseController.uploadCourse, name='course-upload'),
    path('course/<int:courseID>/', courseController.coursePage, name='course-detail'),
    path('course/<int:courseID>/save/', courseController.saveCourse, name='course-save'),
    path('course/<int:courseID>/edit/', courseController.editCourse, name='course-edit'),
    path('course/<int:courseID>/delete/', courseController.deleteCourse, name='course-delete'),
    path('course/<int:courseID>/links/add/', courseController.addMaterialLink, name='link-add'),
    path('course/<int:courseID>/reviews/add/', courseController.createReview, name='review-create'),
    path('review/<int:reviewID>/edit/', courseController.editReview, name='review-edit'),
    path('review/<int:reviewID>/delete/', courseController.deleteReview, name='review-delete'),
    path('review/<int:reviewID>/reply/', courseController.replyToReview, name='review-reply'),
    path('review/<int:reviewID>/vote/', courseController.voteOnReview, name='review-vote'),
    path('reply/<int:replyID>/delete/', courseController.deleteReply, name='reply-delete'),
]
