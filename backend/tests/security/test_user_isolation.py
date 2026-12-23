def test_genie_cookie_and_conversation_isolation(client):
    alice = client.post("/api/genie/auth/signup", json={"email": "security-alice@example.com", "password": "correct-horse-battery", "name": "Alice", "user_id": 999999})
    assert alice.status_code == 201
    conversation = client.post("/api/genie/conversations", json={}).json()
    client.post("/api/genie/auth/logout")
    bob = client.post("/api/genie/auth/signup", json={"email": "security-bob@example.com", "password": "correct-horse-battery", "name": "Bob"})
    assert bob.status_code == 201
    assert client.get(f"/api/genie/conversations/{conversation['id']}").status_code == 404
    assert "token" not in bob.json()
    assert "httponly" in bob.headers["set-cookie"].casefold()


def test_cookie_write_rejects_foreign_origin(client):
    response = client.post("/api/genie/auth/signup", headers={"Origin": "https://attacker.invalid"}, json={"email": "security-origin@example.com", "password": "correct-horse-battery", "name": "Origin"})
    assert response.status_code == 403
