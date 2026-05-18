from django.contrib import admin
from .models import Profile, Career, Suggestion


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "highest_education", "stream", "current_status", "preferred_work_style")
    search_fields = ("user__username", "skills", "interests")
    list_filter = ("highest_education", "stream", "current_status")


@admin.register(Career)
class CareerAdmin(admin.ModelAdmin):
    list_display = ("title", "domain")
    search_fields = ("title", "domain", "required_skills")
    list_filter = ("domain",)


@admin.register(Suggestion)
class SuggestionAdmin(admin.ModelAdmin):
    list_display = ("user", "career", "match_score", "created_at")
    search_fields = ("user__username", "career__title")
    list_filter = ("created_at", "match_score")