from app.core.security import create_verification_token

USER = {"full_name": "Test User", "email": "test@example.com", "password": "12345678"}
LOGIN = {"email": "test@example.com", "password": "12345678"}


def test_signup_creates_user_and_sends_email(client, sent_emails):
    response = client.post("/auth/signup", json=USER)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "test@example.com"
    assert body["is_verified"] is False
    assert "password" not in body
    assert "hashed_password" not in body
    assert len(sent_emails) == 1
    assert sent_emails[0]["to"] == "test@example.com"


def test_signup_with_same_email_gives_409(client):
    client.post("/auth/signup", json=USER)
    response = client.post("/auth/signup", json=USER)

    assert response.status_code == 409


def test_login_is_blocked_until_email_is_verified(client):
    client.post("/auth/signup", json=USER)
    response = client.post("/auth/login", json=LOGIN)

    assert response.status_code == 403


def test_verify_then_login_then_me(client):
    client.post("/auth/signup", json=USER)

    token = create_verification_token("1")
    verify = client.get("/auth/verify", params={"token": token})
    assert verify.status_code == 200

    login = client.post("/auth/login", json=LOGIN)
    assert login.status_code == 200
    access_token = login.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "test@example.com"

def test_wrong_password_and_unknown_email_give_the_same_answer(client):
    client.post("/auth/signup", json=USER)

    token = create_verification_token("1")
    verify = client.get("/auth/verify", params={"token": token})
    assert verify.status_code == 200

    wrong_password = client.post(
        "/auth/login",
        json={"email": "test@example.com", "password": "wrongpassword"},
    )

    wrong_email = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "12345678"},
    )

    assert wrong_password.status_code == 401
    assert wrong_email.status_code == 401
    assert wrong_password.json()["detail"] == wrong_email.json()["detail"]

def test_login_token_cannot_be_used_as_verification_link(client):
    client.post("/auth/signup", json=USER)

    token = create_verification_token("1")
    verify = client.get("/auth/verify", params={"token": token})
    assert verify.status_code == 200

    login = client.post("/auth/login", json=LOGIN)
    assert login.status_code == 200
    access_token = login.json()["access_token"]

    response = client.get(
        "/auth/verify",
        params={"token": access_token}
    )

    assert response.status_code == 400

def test_verification_token_cannot_be_used_as_login_token(client):
    client.post("/auth/signup", json=USER)

    token = create_verification_token("1")
    reponse = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert reponse.status_code == 401