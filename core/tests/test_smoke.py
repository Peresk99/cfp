# ABOUTME: Exercises the application's public root URL.
# ABOUTME: Verifies that the home page responds successfully.

import pytest
from django.test import Client


@pytest.mark.django_db
def test_home_page(client: Client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert b"PyTexas Call for Proposals" in response.content
