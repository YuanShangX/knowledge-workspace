import pytest


@pytest.mark.asyncio
async def test_login_profile_password_and_signout(client):
    assert (await client.get("/health")).json()["status"] == "ok"
    assert (await client.get("/auth/me")).status_code == 401
    credentials = {"username": "甲同学", "password": "test-pass-changed"}
    first = await client.post("/auth/register", json={**credentials, "email": "abc@example.org"})
    assert first.status_code == 201 and first.json()["profile"]["target_subjects"] == []
    assert "httponly" in first.headers["set-cookie"].lower()
    assert "password" not in first.text
    assert (await client.post("/auth/register", json=credentials)).status_code == 409
    invalid = await client.post("/auth/login", json={**credentials, "password": "invalid-pwd"})
    assert invalid.status_code == 401 and "invalid-pwd" not in invalid.text
    profile = {
        "target_exam_type": "考研",
        "target_subjects": ["数学", "英语", "数学"],
        "daily_study_minutes": 135,
        "target_exam_date": "2027-12-25",
        "preferred_style": "通俗举例",
    }
    data = (await client.put("/auth/profile", json=profile)).json()
    assert data["profile"]["target_subjects"] == ["数学", "英语"]
    assert (
        await client.put("/auth/profile", json={"daily_study_minutes": 1600})
    ).status_code == 422
    assert (await client.get("/auth/me")).json()["profile"]["daily_study_minutes"] == 135
    new = "changed-password-2"
    assert (
        await client.put(
            "/auth/password", json={"current_password": "wrong-pwd", "new_password": new}
        )
    ).status_code == 400
    assert (
        await client.put(
            "/auth/password",
            json={"current_password": credentials["password"], "new_password": new},
        )
    ).status_code == 204
    assert (await client.get("/auth/me")).status_code == 200
    assert (await client.post("/auth/logout")).status_code == 204
    assert (await client.get("/auth/me")).status_code == 401
    assert (await client.post("/auth/login", json=credentials)).status_code == 401
    assert (
        await client.post("/auth/login", json={**credentials, "password": new})
    ).status_code == 200
    assert (await client.get("/auth/me")).json()["profile"]["preferred_style"] == "通俗举例"


@pytest.mark.asyncio
async def test_invalid_signup_and_origin(client):
    for name, password in [
        ("a", "test-password"),
        ("abc", "x"),
        ("abc", "中" * 25),
        ("hello space", "test-password"),
    ]:
        response = await client.post(
            "/auth/register", json={"username": name, "password": password}
        )
        assert response.status_code == 422 and "password_hash" not in response.text
    assert (
        await client.post("/auth/register", json={}, headers={"sec-fetch-site": "cross-site"})
    ).status_code == 403
    assert (await client.get("/auth/me")).status_code == 401
