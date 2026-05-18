from __future__ import annotations

import re
from typing import Set, Tuple

from django.contrib.auth import authenticate, get_user_model, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import Career, Profile, Suggestion


User = get_user_model()


_KEYWORD_SPLIT_RE = re.compile(r"[\s,;]+")


def _normalize_keywords(text: str) -> Set[str]:
    if not text:
        return set()
    parts = _KEYWORD_SPLIT_RE.split(text.lower().strip())
    return {p.strip() for p in parts if p and p.strip()}


def _compute_match_score(profile_keywords: Set[str], interest_keywords: Set[str], required_skills: Set[str]) -> int:
    if not required_skills:
        return 0

    matched_skills = profile_keywords.intersection(required_skills)
    matched_interests = interest_keywords.intersection(required_skills)

    raw = (len(matched_skills) * 10) + (len(matched_interests) * 5)

    max_profile_skills = len(profile_keywords)
    max_profile_interests = len(interest_keywords)
    max_score = (max_profile_skills * 10) + (max_profile_interests * 5)

    if max_score <= 0:
        return 0

    normalized = int(round((raw / max_score) * 100))
    return max(0, min(100, normalized))


@transaction.atomic
def recommend_for_user(user_id: int) -> Tuple[str, list[dict]]:
    profile = get_object_or_404(Profile, user__id=user_id)

    user_obj = profile.user

    profile_skill_keywords = _normalize_keywords(profile.skills)
    profile_interest_keywords = _normalize_keywords(profile.interests)

    careers = Career.objects.all().only("id", "title", "required_skills")

    recommendations: list[dict] = []

    for career in careers:
        required_skill_keywords = _normalize_keywords(career.required_skills)
        score = _compute_match_score(
            profile_keywords=profile_skill_keywords,
            interest_keywords=profile_interest_keywords,
            required_skills=required_skill_keywords,
        )

        Suggestion.objects.update_or_create(
            user=user_obj,
            career=career,
            defaults={"match_score": score},
        )

        recommendations.append({"career": career.title, "score": score})

    recommendations.sort(key=lambda x: x["score"], reverse=True)
    return str(user_obj.username), recommendations


def home(request: HttpRequest) -> HttpResponse:
    return render(request, "core/home.html")


def register_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        confirm_password = request.POST.get("confirm_password") or ""

        if not username or not password or not confirm_password:
            return render(request, "core/register.html", {"error": "All fields are required."})

        if password != confirm_password:
            return render(request, "core/register.html", {"error": "Passwords do not match.", "username": username})

        if User.objects.filter(username=username).exists():
            return render(request, "core/register.html", {"error": "Username already exists.", "username": username})

        user_obj = User.objects.create_user(username=username, password=password)
        Profile.objects.create(
            user=user_obj,
            highest_education="",
            stream="",
            current_status="",
            skills="",
            interests="",
            preferred_work_style="",
            salary_expectation=None,
        )
        return redirect("login")

    return render(request, "core/register.html")


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user_obj = authenticate(request, username=username, password=password)

        if user_obj is None:
            return render(request, "core/login.html", {"error": "Invalid username or password.", "username": username})

        auth_login(request, user_obj)
        return redirect("dashboard")

    return render(request, "core/login.html")


def logout_view(request: HttpRequest) -> HttpResponse:
    auth_logout(request)
    return redirect("login")


@login_required(login_url="login")
def profile(request: HttpRequest) -> HttpResponse:
    user_obj = request.user

    if request.method == "POST":
        highest_education = (request.POST.get("highest_education") or "").strip()
        stream = (request.POST.get("stream") or "").strip()
        current_status = (request.POST.get("current_status") or "").strip()
        skills = (request.POST.get("skills") or "").strip()
        interests = (request.POST.get("interests") or "").strip()
        preferred_work_style = (request.POST.get("preferred_work_style") or "").strip()
        salary_expectation_raw = (request.POST.get("salary_expectation") or "").strip()

        salary_expectation = None
        if salary_expectation_raw != "":
            try:
                salary_expectation = int(salary_expectation_raw)
            except ValueError:
                salary_expectation = None

        profile_obj, _ = Profile.objects.update_or_create(
            user=user_obj,
            defaults={
                "highest_education": highest_education,
                "stream": stream,
                "current_status": current_status,
                "skills": skills,
                "interests": interests,
                "preferred_work_style": preferred_work_style,
                "salary_expectation": salary_expectation,
            },
        )

        Suggestion.objects.filter(user=user_obj).delete()
        recommend_for_user(user_id=user_obj.id)

        return redirect("dashboard")

    return render(
        request,
        "core/profile.html",
        {
            "profile": Profile.objects.filter(user=user_obj).first(),
        },
    )


@login_required(login_url="login")
def dashboard(request: HttpRequest) -> HttpResponse:
    suggestions = Suggestion.objects.filter(user=request.user).select_related("career").order_by("-match_score")

    return render(
        request,
        "core/dashboard.html",
        {
            "username": request.user.username,
            "suggestions": suggestions,
        },
    )


def recommend(request: HttpRequest, user_id: int) -> HttpResponse:

    try:
        username, recommendations = recommend_for_user(user_id=user_id)
    except Exception as exc:
        return JsonResponse(
            {
                "user": "",
                "recommendations": [],
                "error": str(exc),
            },
            status=400,
        )

    return JsonResponse(
        {
            "user": username,
            "recommendations": recommendations,
        },
        status=200,
        json_dumps_params={"ensure_ascii": False},
    )


