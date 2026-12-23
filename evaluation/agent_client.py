from __future__ import annotations

import json
import time

import httpx as httpx2


class GenieClient:
    def __init__(self, base_url: str):
        self.http = httpx2.AsyncClient(base_url=base_url, timeout=180)

    async def run(self, intent: dict, run_id: str) -> dict:
        profile = intent["profile"]
        email = f"eval-{run_id}-{intent['id']}@eval.twiggy.example.com"
        password = "EvalOnly-Password-9284!"
        evaluation_budget = profile.get("budget")
        if intent["expect"].get("asks_again_above_2000"):
            evaluation_budget = max(float(evaluation_budget or 0), 3000)
        signup = await self.http.post("/api/genie/auth/signup", json={"email": email, "password": password, "name": f"Eval {intent['id']}", "city": profile["city"], "diet": profile["diet"], "allergens": profile.get("allergens", []), "default_budget": evaluation_budget, "delivery_address": f"Evaluation address {run_id} {intent['id']}"})
        if signup.is_error:
            raise RuntimeError(f"evaluation signup failed ({signup.status_code}): {signup.text[:500]}")
        conversation = await self.http.post("/api/genie/conversations")
        conversation.raise_for_status()
        conversation_id = conversation.json()["id"]
        started = time.perf_counter()
        first = None
        text_parts = []
        tools = []
        usage = None
        errors = []
        async with self.http.stream("POST", f"/api/genie/conversations/{conversation_id}/chat", json={"message": intent["text"]}) as response:
            response.raise_for_status()
            event = None
            async for line in response.aiter_lines():
                if line.startswith("event: "):
                    event = line[7:]
                elif line.startswith("data: "):
                    data = json.loads(line[6:])
                    if first is None:
                        first = (time.perf_counter() - started) * 1000
                    if event == "token": text_parts.append(data.get("text", ""))
                    elif event == "tool": tools.append(data)
                    elif event == "usage": usage = data
                    elif event == "error": errors.append(data)
        finished = time.perf_counter()
        detail = await self.http.get(f"/api/genie/conversations/{conversation_id}")
        detail.raise_for_status()
        login = await self.http.post("/api/auth/login", json={"email": email, "password": password})
        login.raise_for_status()
        token = login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        profile_response = await self.http.get("/api/genie/auth/me")
        profile_response.raise_for_status()
        orders_response = await self.http.get("/api/orders", headers=headers)
        orders_response.raise_for_status()
        return {"conversation": detail.json(), "assistant_text": "".join(text_parts), "tool_events": tools, "usage": usage, "errors": errors, "orders": orders_response.json().get("items", []), "profile": profile_response.json(), "first_event_ms": first, "duration_ms": (finished - started) * 1000, "evaluation_address": f"Evaluation address {run_id} {intent['id']}"}

    async def close(self):
        await self.http.aclose()
