"""Requests the API tests make."""

BASE = "https://testserver"


def join(client, language="hi-IN"):
    response = client.put("/api/settings", json={"language": language})
    assert response.status_code == 200
    return response


def record(client, request="r1", audio=b"sound", kind="audio/webm;codecs=opus"):
    return client.post("/api/recordings", files={"audio": ("a", audio, kind)}, data={"request_id": request})


def write(client, text="chai 40", request="t1"):
    return client.post("/api/sentences", json={"text": text, "request_id": request})


def code(response, status):
    body = response.json()
    assert (response.status_code, body["success"], body["data"]) == (status, False, None)
    return body["error"]["code"]
