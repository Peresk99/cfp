# ABOUTME: Serves the private withdrawal form and confirmation.
# ABOUTME: Limits requested changes and displayed targets to the token's proposal.

from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .models import Submission, SubmissionStatus
from .withdrawal import get_withdrawal_context, withdraw_from_meetups, withdrawal_targets


def target_ids(values: list[str]) -> set[int]:
    return {
        int(value)
        for value in values
        if value.isascii() and value.isdecimal() and len(value) <= 19 and int(value) <= 2**63 - 1
    }


def private(response: HttpResponse) -> HttpResponse:
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def withdrawal(request: HttpRequest, token: UUID) -> HttpResponse:
    proposal = get_object_or_404(Submission, withdrawal_token=token)
    error = ""
    status = 200
    if request.method == "POST":
        selected = target_ids(request.POST.getlist("target_ids"))
        status = 400
        if not selected:
            error = "Select at least one destination to withdraw from."
        else:
            try:
                changes = withdraw_from_meetups(proposal, selected)
            except ValueError:
                error = "A status changed. Review the current statuses and try again."
                status = 409
            else:
                confirmed = [change.submission_meetup_id for change in changes]
                if not confirmed:
                    confirmed = list(
                        withdrawal_targets(proposal)
                        .filter(pk__in=selected, status=SubmissionStatus.WITHDRAWN)
                        .values_list("pk", flat=True)
                    )
                if confirmed:
                    url = reverse(
                        "withdrawal-confirmation",
                        kwargs={"token": token},
                        query=[("target", pk) for pk in confirmed],
                    )
                    return private(redirect(url))
                error = "None of the selected destinations can be withdrawn."

    return private(
        render(
            request,
            "submissions/withdrawal.html",
            {"proposal": proposal, "targets": get_withdrawal_context(proposal), "error": error},
            status=status,
        )
    )


@never_cache
@require_safe
def withdrawal_confirmation(request: HttpRequest, token: UUID) -> HttpResponse:
    proposal = get_object_or_404(Submission, withdrawal_token=token)
    targets = withdrawal_targets(proposal)
    confirmed = targets.filter(pk__in=target_ids(request.GET.getlist("target")), status=SubmissionStatus.WITHDRAWN)
    if not confirmed:
        return private(redirect("withdrawal", token=token))
    return private(
        render(
            request,
            "submissions/withdrawal_confirmation.html",
            {
                "proposal": proposal,
                "targets": confirmed,
                "all_withdrawn": not targets.exclude(status=SubmissionStatus.WITHDRAWN).exists(),
            },
        )
    )
