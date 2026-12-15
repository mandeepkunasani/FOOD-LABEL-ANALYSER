from tests.conftest import BISCUITS, png_bytes, register, scan_text


def test_text_scan_full_result(client, user):
    d = scan_text(client, user)
    assert d["product_name"] == "Cream biscuits" and d["source"] == "text"
    assert 0 <= d["score"] <= 100 and d["band"] in ("Poor", "Very Poor")
    assert d["score"] == max(0, 100 + sum(b["points"] for b in d["score_breakdown"]))
    assert {g["key"]: g["light"] for g in d["traffic_lights"]} == {"fat_g": "red", "saturated_fat_g": "red", "sugars_g": "red", "salt_g": "amber"}
    assert {"gluten", "milk", "soy"} <= set(d["allergens"]) and "tree_nut" in d["may_contain"]
    assert any(a["e_number"] == "E621" for a in d["additives"])
    assert d["personal_alerts"] == [] and d["profile_set"] is False


def test_alerts_follow_profile_changes(client, user):
    d = scan_text(client, user)
    client.put("/api/me/health", headers=user["headers"], json={"allergies": ["milk", "tree_nut"], "diet": "vegan", "conditions": ["diabetes"]})
    again = client.get(f"/api/scans/{d['id']}", headers=user["headers"]).json()
    titles = [a["title"] for a in again["personal_alerts"]]
    assert "Contains Milk / dairy" in titles and "Not vegan" in titles and "May contain traces of Tree nuts" in titles
    assert client.get("/api/scans", headers=user["headers"]).json()["items"][0]["alert_count"] >= 2


def test_image_scan_stores_compressed_private_image(client, user):
    r = client.post("/api/scans", headers=user["headers"], files={"image": ("label.png", png_bytes(), "image/png")})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["source"] == "image" and d["has_image"]
    img = client.get(f"/api/scans/{d['id']}/image", headers=user["headers"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and img.content[:3] == b"\xff\xd8\xff"
    assert client.get(f"/api/scans/{d['id']}/image").status_code == 401


def test_rejects_bad_input(client, user):
    h = user["headers"]
    assert client.post("/api/scans", headers=h, data={"text": ""}).status_code == 400
    fake = client.post("/api/scans", headers=h, files={"image": ("x.png", b"<html><script>alert(1)</script>", "image/png")})
    assert fake.status_code == 400 and "isn't a supported image" in fake.json()["error"]["message"]
    tiny = client.post("/api/scans", headers=h, files={"image": ("t.png", png_bytes(50, 50), "image/png")})
    assert tiny.status_code == 400
    notlabel = client.post("/api/scans", headers=h, data={"text": "lorem ipsum dolor sit amet"})
    assert notlabel.status_code == 422 and "doesn't look like a food label" in notlabel.json()["error"]["message"]


def test_ai_errors_are_mapped(client, user):
    r = client.post("/api/scans", headers=user["headers"], data={"text": "Ingredients: sugar. trigger AI error"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "AI_RATE_LIMITED"


def test_users_cannot_access_each_others_scans(client, user, other):
    d = scan_text(client, user)
    sid = d["id"]
    h = other["headers"]
    assert client.get(f"/api/scans/{sid}", headers=h).status_code == 404
    assert client.get(f"/api/scans/{sid}/image", headers=h).status_code == 404
    assert client.patch(f"/api/scans/{sid}", headers=h, json={"saved": True}).status_code == 404
    assert client.delete(f"/api/scans/{sid}", headers=h).status_code == 404
    assert client.get(f"/api/scans/{sid}/chat", headers=h).status_code == 404
    assert client.post(f"/api/scans/{sid}/chat", headers=h, json={"message": "hi"}).status_code == 404
    assert client.get("/api/scans", headers=h).json()["total"] == 0
    assert client.get(f"/api/scans/{sid}", headers=user["headers"]).status_code == 200


def test_history_search_filter_sort_update_delete(client, user):
    a = scan_text(client, user, name="Cream biscuits")
    b = scan_text(client, user, text="Ingredients: rolled oats, almonds, raisins", name="Muesli")
    h = user["headers"]
    assert client.get("/api/scans?q=muesli", headers=h).json()["items"][0]["id"] == b["id"]
    assert client.get("/api/scans?q=palm", headers=h).json()["items"][0]["id"] == a["id"]  # searches ingredients too
    ordered = [i["id"] for i in client.get("/api/scans?sort=score_desc", headers=h).json()["items"]]
    assert ordered == [b["id"], a["id"]]
    client.patch(f"/api/scans/{b['id']}", headers=h, json={"saved": True, "product_name": "Breakfast muesli"})
    saved = client.get("/api/scans?saved=true", headers=h).json()
    assert saved["total"] == 1 and saved["items"][0]["product_name"] == "Breakfast muesli"
    assert client.delete(f"/api/scans/{a['id']}", headers=h).status_code == 204
    assert client.get("/api/scans", headers=h).json()["total"] == 1


def test_daily_quota(client, user, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "scan_daily_limit", 2)
    scan_text(client, user)
    scan_text(client, user)
    r = client.post("/api/scans", headers=user["headers"], data={"text": BISCUITS})
    assert r.status_code == 429 and "Daily limit" in r.json()["error"]["message"]


def test_stats(client, user):
    assert client.get("/api/stats", headers=user["headers"]).json()["total"] == 0
    scan_text(client, user)
    scan_text(client, user, text="Ingredients: rolled oats, almonds", name="Oats")
    s = client.get("/api/stats", headers=user["headers"]).json()
    assert s["total"] == 2 and s["best"]["name"] == "Oats" and s["worst"]["name"] == "Cream biscuits"
    assert any(f["name"] for f in s["top_flagged"]) and len(s["trend"]) == 2


def test_chat_streams_and_persists(client, user):
    d = scan_text(client, user)
    with client.stream("POST", f"/api/scans/{d['id']}/chat", headers=user["headers"], json={"message": "Is this OK for kids?"}) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        body = "".join(r.iter_text())
    assert "event: start" in body and "event: delta" in body and "event: done" in body
    hist = client.get(f"/api/scans/{d['id']}/chat", headers=user["headers"]).json()
    assert [m["role"] for m in hist] == ["user", "assistant"]
    assert "Is this OK for kids?" in hist[1]["content"]
    assert client.delete(f"/api/scans/{d['id']}/chat", headers=user["headers"]).status_code == 204
    assert client.get(f"/api/scans/{d['id']}/chat", headers=user["headers"]).json() == []


def test_meta_and_health(client):
    m = client.get("/api/meta").json()
    assert {"milk", "gluten"} <= {a["code"] for a in m["allergens"]} and "jain" in {d["code"] for d in m["diets"]}
    assert client.get("/api/health").json()["database"] is True


def test_deleting_account_removes_scans(client):
    u = register(client)
    scan_text(client, u)
    client.request("DELETE", "/api/me", headers=u["headers"], json={"password": "Passw0rd1"})
    from sqlalchemy import text

    from app.database import engine
    with engine.connect() as c:
        assert c.execute(text("select count(*) from scans")).scalar() == 0
