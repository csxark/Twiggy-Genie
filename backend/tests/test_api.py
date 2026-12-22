def test_eval_token_and_profile(client):
    response = client.post("/api/eval/token", json={"diet": "jain", "allergens": ["Peanut"], "city": "Pune", "budget": 500})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['token']}"}
    profile = client.get("/api/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["diet"] == "jain"
    assert profile.json()["allergens"] == ["peanut"]
    assert profile.json()["city"] == "Pune"


def test_signup_login_and_duplicate(client):
    body = {"email": "user@example.com", "password": "safe-pass-123", "name": "A", "city": "Delhi"}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    assert client.post("/api/auth/signup", json=body).status_code == 409
    response = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert response.status_code == 200
    assert client.post("/api/auth/login", json={"email": body["email"], "password": "wrong-pass"}).status_code == 401


def test_diet_allergen_and_cart(client, auth_headers):
    reject = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    assert reject.status_code == 422
    assert reject.json()["error"]["code"] == "ALLERGEN_CONFLICT"
    client.patch("/api/users/profile", headers=auth_headers, json={"diet": "veg", "allergens": []})
    assert client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0002", "quantity": 1}).status_code == 422
    accepted = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 2})
    assert accepted.status_code == 200
    assert accepted.json()["item_subtotal"] == 200.0


def test_restaurant_menu_and_orders_are_user_scoped(client, auth_headers):
    client.patch("/api/users/profile", headers=auth_headers, json={"allergens": []})
    assert client.get("/api/restaurants/R001/menu", headers=auth_headers).json()["dishes"][0]["id"] == "D0001"
    client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    order = client.post("/api/orders", headers=auth_headers)
    assert order.status_code == 201
    assert order.json()["items"][0]["name"] == "Rice Bowl"
    other = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    other_headers = {"Authorization": f"Bearer {other.json()['token']}"}
    assert client.get(f"/api/orders/{order.json()['id']}", headers=other_headers).status_code == 404


def test_cart_item_ownership(client, auth_headers):
    client.patch("/api/users/profile", headers=auth_headers, json={"allergens": []})
    item_response = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    item_id = item_response.json()["items"][0]["id"]
    other = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    other_headers = {"Authorization": f"Bearer {other.json()['token']}"}
    assert client.get("/api/cart", headers=other_headers).json()["items"] == []
    assert client.patch(f"/api/cart/items/{item_id}", headers=other_headers, json={"quantity": 2}).status_code == 404


def test_auth_required_and_invalid_eval_city(client):
    assert client.get("/api/cart").status_code == 401
    assert client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Unknown", "budget": 5}).status_code == 422


def test_one_restaurant_per_cart_and_quantity_cap(client, auth_headers):
    client.patch("/api/users/profile", headers=auth_headers, json={"allergens": [], "diet": "nonveg"})
    assert client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 99}).status_code == 200
    overflow = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    assert overflow.status_code == 422
    assert overflow.json()["error"]["code"] == "INVALID_QUANTITY"
    mixed = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0005", "quantity": 1})
    assert mixed.status_code == 409
    assert mixed.json()["error"]["code"] == "MIXED_RESTAURANTS"
    closed = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0004", "quantity": 1})
    assert closed.status_code == 409
    assert closed.json()["error"]["code"] == "RESTAURANT_CLOSED"
    current = client.get("/api/cart", headers=auth_headers).json()
    assert len(current["items"]) == 1


def test_profile_update_and_eval_users_are_distinct(client):
    body = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 100}
    first = client.post("/api/eval/token", json=body).json()["token"]
    second = client.post("/api/eval/token", json=body).json()["token"]
    a = {"Authorization": f"Bearer {first}"}
    b = {"Authorization": f"Bearer {second}"}
    assert client.get("/api/auth/me", headers=a).json()["user_id"] != client.get("/api/auth/me", headers=b).json()["user_id"]
    updated = client.patch("/api/users/profile", headers=a, json={"delivery_lat": 12.9, "delivery_lng": 77.6, "delivery_address": "Somewhere"})
    assert updated.status_code == 200
    assert updated.json()["delivery_address"] == "Somewhere"


def test_restaurant_filters_and_order_cancellation(client, auth_headers):
    result = client.get("/api/restaurants?city=Bengaluru&cuisine=Indian&min_rating=4.4&is_open=true&sort=rating", headers=auth_headers)
    assert result.status_code == 200
    assert [item["id"] for item in result.json()["items"]] == ["R001"]
    client.patch("/api/users/profile", headers=auth_headers, json={"allergens": []})
    client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    order = client.post("/api/orders", headers=auth_headers).json()
    cancelled = client.post(f"/api/orders/{order['id']}/cancel", headers=auth_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert client.get(f"/api/orders/{order['id']}", headers=auth_headers).json()["status"] == "CANCELLED"
