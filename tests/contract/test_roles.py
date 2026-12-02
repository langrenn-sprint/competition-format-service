"""Contract test cases for the role model (event-service-gui#215).

Users with each role are created in user-service and log in, so the tests use
real tokens with the role names user-service hands out. The tests check the
whole role model against the running service, and that only admin may change
a real competition format.
"""

import json
import os
import re
from collections.abc import AsyncGenerator
from http import HTTPStatus
from typing import Any
from urllib.parse import urlparse

import pytest
from httpx import AsyncClient, Response
from pymongo import AsyncMongoClient

from tests.role_model import (
    ADMIN,
    ROLES,
    access_cases,
)

DB_NAME = os.environ["DB_NAME"]
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
# user-service requires passwords of at least 10 characters:
USER_PASSWORD = "secret-password"  # noqa: S105


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _check(response: Response, expected: HTTPStatus, action: str) -> Response:
    assert response.status_code == expected, (
        f"{action}: got {response.status_code}, {response.text[:500]}"
    )
    return response


def _url(http_service: str, response: Response) -> str:
    # Location is an absolute URL with the service's own host name:
    return http_service + urlparse(response.headers["Location"]).path


async def _login(
    client: AsyncClient, users_url: str, username: str, password: str
) -> str:
    response = await client.post(
        f"{users_url}/login", json={"username": username, "password": password}
    )
    return _check(response, HTTPStatus.OK, f"login {username}").json()["token"]


@pytest.fixture(scope="module", autouse=True)
async def clear_db(db_address: dict[str, Any]) -> AsyncGenerator:
    """Clear db before and after tests."""
    mongo = AsyncMongoClient(**db_address, username=DB_USER, password=DB_PASSWORD)
    await mongo.drop_database(DB_NAME)
    yield
    await mongo.drop_database(DB_NAME)
    await mongo.close()


@pytest.fixture(scope="module")
async def tokens(http_service: Any, users_url: str, clear_db: Any) -> dict[str, str]:
    """Log in as admin, create a user for each other role, and log in as them."""
    _ = http_service, clear_db  # the service is up, and the db is cleared first
    async with AsyncClient() as client:
        admin_token = await _login(
            client,
            users_url,
            os.environ["ADMIN_USERNAME"],
            os.environ["ADMIN_PASSWORD"],
        )
        tokens = {ADMIN: admin_token}
        for role in ROLES:
            if role == ADMIN:
                continue
            username = f"{role}@example.com"
            response = await client.post(
                f"{users_url}/users",
                headers=_auth(admin_token),
                json={"username": username, "password": USER_PASSWORD, "role": role},
            )
            _check(response, HTTPStatus.CREATED, f"create user with role {role}")
            tokens[role] = await _login(client, users_url, username, USER_PASSWORD)
    return tokens


# --- The role model, with real tokens -------------------------------------------


@pytest.mark.contract
@pytest.mark.asyncio(scope="module")
@pytest.mark.parametrize(("method", "path", "role", "allowed"), access_cases(ROLES))
async def test_write_access(  # noqa: PLR0913
    http_service: str,
    tokens: dict[str, str],
    method: str,
    path: str,
    role: str,
    *,
    allowed: bool,
) -> None:
    """Allowed roles pass the role check, the others get 403.

    The role check runs before validation, so with an invalid id and an empty
    body an allowed role gets 422 and nothing is changed.
    """
    url = http_service + re.sub(r"\{\w+\}", "not-a-uuid", path)
    async with AsyncClient() as client:
        response = await client.request(
            method,
            url,
            headers=_auth(tokens[role]),
            json=None if method == "DELETE" else {},
        )
    expected = HTTPStatus.UNPROCESSABLE_ENTITY if allowed else HTTPStatus.FORBIDDEN
    _check(response, expected, f"{method} {path} as {role}")


# --- Scenario ---------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.asyncio(scope="module")
async def test_only_admin_changes_a_competition_format(
    http_service: str, tokens: dict[str, str]
) -> None:
    """Only admin may update and delete a competition format."""
    with open("tests/files/competition_format_interval_start.json") as file:
        competition_format = json.load(file)
    competition_format["name"] = "Rolletest"
    async with AsyncClient() as client:
        for role in ROLES:
            if role == ADMIN:
                continue
            response = await client.post(
                f"{http_service}/competition-formats",
                headers=_auth(tokens[role]),
                json=competition_format,
            )
            _check(response, HTTPStatus.FORBIDDEN, f"create as {role}")

        response = await client.post(
            f"{http_service}/competition-formats",
            headers=_auth(tokens[ADMIN]),
            json=competition_format,
        )
        url = _url(http_service, _check(response, HTTPStatus.CREATED, "create"))
        competition_format = _check(await client.get(url), HTTPStatus.OK, "get").json()

        for role in ROLES:
            if role == ADMIN:
                continue
            changed = {**competition_format, "max_no_of_contestants_in_raceclass": 1}
            response = await client.put(url, headers=_auth(tokens[role]), json=changed)
            _check(response, HTTPStatus.FORBIDDEN, f"update as {role}")
            response = await client.delete(url, headers=_auth(tokens[role]))
            _check(response, HTTPStatus.FORBIDDEN, f"delete as {role}")

        assert _check(await client.get(url), HTTPStatus.OK, "get").json() == (
            competition_format
        )
        response = await client.delete(url, headers=_auth(tokens[ADMIN]))
        _check(response, HTTPStatus.NO_CONTENT, "delete as admin")
