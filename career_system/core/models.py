from django.contrib.auth import get_user_model
from django.db import models

User = get_user_model()


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    highest_education = models.CharField(max_length=255)
    stream = models.CharField(max_length=255)
    current_status = models.CharField(max_length=255)
    skills = models.TextField()
    interests = models.TextField()
    preferred_work_style = models.CharField(max_length=255)
    salary_expectation = models.IntegerField(null=True, blank=True)

    def __str__(self) -> str:
        return f"Profile({self.user.username})"


class Career(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    required_skills = models.TextField()
    domain = models.CharField(max_length=255)

    def __str__(self) -> str:
        return self.title


class Suggestion(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    career = models.ForeignKey(Career, on_delete=models.CASCADE)
    match_score = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Suggestion({self.user.username} -> {self.career.title}: {self.match_score})"

