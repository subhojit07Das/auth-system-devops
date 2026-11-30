from app.core.security import create_verification_token

USER = {"full_name": "Test User", "email": "test@example.com", "password": "12345678"}
EMAIL = {"email": "test@example.com"}


def make_verified_user(client):
    client.post("/auth/signup", json=USER)
    client.get("/auth/verify", params={"token": create_verification_token("1")})


def login(client, password):
    return client.post(
        "/auth/login", json={"email": "test@example.com", "password": password}
    )


def ask_for_reset(client, sent_resets):
    client.post("/forgot-password", data=EMAIL)
    return sent_resets[-1]["token"]


def test_forgot_password_sends_email_to_registered_user(client, sent_resets):
    make_verified_user(client)

    response = client.post("/forgot-password", data=EMAIL)

    assert response.status_code == 200
    assert len(sent_resets) == 1
    assert sent_resets[0]["to"] == "test@example.com"


def test_forgot_password_for_unknown_email_sends_nothing_and_looks_the_same(
    client, sent_resets
):
    make_verified_user(client)

    known = client.post("/forgot-password", data=EMAIL)
    unknown = client.post("/forgot-password", data={"email": "nobody@example.com"})

    assert known.status_code == unknown.status_code == 200
    assert len(sent_resets) == 1


def test_reset_password_changes_the_password(client, sent_resets):
    make_verified_user(client)
    token = ask_for_reset(client, sent_resets)

    response = client.post(
        "/reset-password",
        data={"token": token, "password": "newpassword1", "confirm_password": "newpassword1"},
    )

    assert response.status_code == 200
    assert login(client, "newpassword1").status_code == 200
    assert login(client, "12345678").status_code == 401


def test_reset_link_works_only_once(client, sent_resets):
    make_verified_user(client)
    token = ask_for_reset(client, sent_resets)
    form = {"token": token, "password": "newpassword1", "confirm_password": "newpassword1"}

    first = client.post("/reset-password", data=form)
    second = client.post(
        "/reset-password",
        data={**form, "password": "hacker-pass1", "confirm_password": "hacker-pass1"},
    )

    assert first.status_code == 200
    assert second.status_code == 400
    assert login(client, "newpassword1").status_code == 200
    assert login(client, "hacker-pass1").status_code == 401


def test_reset_rejects_passwords_that_do_not_match(client, sent_resets):
    make_verified_user(client)
    token = ask_for_reset(client, sent_resets)

    response = client.post(
        "/reset-password",
        data={"token": token, "password": "newpassword1", "confirm_password": "different11"},
    )

    assert response.status_code == 400
    assert login(client, "12345678").status_code == 200


def test_reset_rejects_a_broken_token(client):
    response = client.get("/reset-password", params={"token": "abc"})

    assert response.status_code == 400


def test_login_token_cannot_be_used_as_reset_token(client):
    make_verified_user(client)
    access_token = login(client, "12345678").json()["access_token"]

    response = client.get("/reset-password", params={"token": access_token})

    assert response.status_code == 400