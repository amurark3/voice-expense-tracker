from tests.calls import code, join, usage, write
from tests.fakes import FakeSarvam, ask
from tests.test_chat import page


def test_each_answer_is_private_metered_and_cached_in_its_own_language(make, store):
    fake = FakeSarvam()
    client, other = make(fake, recordings_per_day=2), make()
    join(client, "en-IN")
    join(other)
    write(client, "thanks", "a")
    join(client, "ta-IN")
    write(client, "hello", "b")
    turns = page(client)["turns"]
    paths = [f"/api/chat/{t['id']}/speech" for t in turns]
    for path in paths:
        assert code(other.post(path), 404) == "not_found"
        assert client.post(path, json=dict(text="untrusted")).content == b"mp3"
    for path in paths:
        assert client.post(path).content == b"mp3"
    assert fake.spoken == [(t["answer"], t["language"]) for t in turns]
    assert [t["language"] for t in turns] == ["ta-IN", "en-IN"] and usage(client, "speech") == 2
    client.delete("/api/chat")
    assert code(client.post(paths[0]), 404) == "not_found"
    with store._db() as db:
        assert not db.execute("SELECT * FROM chat_audio").fetchall()


def test_clear_during_synthesis_cannot_resurrect_audio(make, store):
    class Slow(FakeSarvam):
        def speak(self, *args):
            store.erase_history(1)
            return super().speak(*args)

    c = make(Slow(replies=[ask("How much?")]))
    join(c, "en-IN")
    write(c, "tea")
    number = page(c)["turns"][0]["id"]
    assert code(c.post(f"/api/chat/{number}/speech"), 404) == "not_found"
    with store._db() as db:
        assert not db.execute("SELECT * FROM chat_audio").fetchall()


def test_old_turn_without_language_and_daily_limit(make, store):
    fake = FakeSarvam()
    c = make(fake, recordings_per_day=1)
    join(c, "hi-IN")
    for n in range(2):
        store.end_turn(1, str(n), n, dict(kind="answered", answer="Thanks!"), None, [])
    assert c.post("/api/chat/1/speech").content == b"mp3"
    assert fake.spoken == [("Thanks!", "en-IN")]
    assert code(c.post("/api/chat/2/speech"), 429) == "limit"
    assert c.post("/api/chat/1/speech").content == b"mp3"


def test_cards_get_a_voice_and_suggestions(make):
    from tests.fakes import CHAI, done
    fake = FakeSarvam(replies=[done(CHAI)])
    c = make(fake)
    join(c, "en-IN")
    write(c)
    turn, = page(c)["turns"]
    assert turn["suggestions"] == ["Where can I save?"]
    assert c.post(f"/api/chat/{turn['id']}/speech").content == b"mp3"
    assert "chai" in fake.spoken[0][0] and "40" in fake.spoken[0][0]
