from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.calls import code, join, usage

SAVE = "/api/bills/save"
ORDER = dict(request_id="order1", shop="Asha", total=120000, date="2025-01-01", items=[30000, 90000])


def save(client, **fields):
    response = client.post(SAVE, json={**ORDER, **fields})
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.mark.parametrize("fields,amount", [
    ({}, 1200), (dict(mode="equal", people=4), 300), (dict(mode="mine", share=21725), 217.25),
    (dict(mode="equal", people=3, total=10001, items=[]), 33.34)])
def test_one_expense_retry_and_undo(make, fields, amount):
    client = make()
    join(client)
    result = save(client, **fields)
    [change] = result["changes"]
    assert change["after"]["amount"] == amount and change["after"]["item"] == "Asha"
    assert save(client, **fields) == result
    assert usage(client, "by_hand") == 1 and not usage(client, "sarvam")
    assert client.post(f"/api/batches/{result['batch_id']}/undo").json()["success"]
    assert code(client.post(SAVE, json={**ORDER, **fields}), 404) == "not_found"
    assert save(client, **fields, request_id="fresh")["changes"]


def test_warning_uses_full_total_even_after_a_split(make):
    client, other = make(), make()
    join(client)
    join(other)
    save(client, mode="equal", people=4)
    draft = dict(request_id="new", shop="  ASHA  ", items=[20000, 10000])
    assert save(client, **draft) == {"duplicate": True, "mismatch": True}
    assert usage(client, "by_hand") == 1
    assert save(client, **draft, confirmed=True)["changes"]
    assert save(other, **draft) == {"duplicate": False, "mismatch": True}
    assert save(other, **{**draft, "items": []})["changes"]


def test_checks_manual_entries_for_corrected_shop_date_and_total(make):
    client = make()
    join(client)
    client.post("/api/entries", json=dict(request_id="x", item="Asha", date=ORDER["date"], amount=1200))
    assert save(client) == {"duplicate": True, "mismatch": False}
    assert save(client, date="2024-12-01")["changes"]
    assert save(client, request_id="2", total=120001, items=[])["changes"]
    assert save(client, request_id="3", shop="Other")["changes"]


@pytest.mark.parametrize("fields", [
    dict(shop=" "), dict(shop="x"*61), dict(total=True), dict(total=0), dict(total=100000001), dict(total=1.25),
    dict(date="2999-01-01"), dict(date="2025-02-29"), dict(request_id=""), dict(mode="equal", people=1),
    dict(mode="equal", people=2.5), dict(mode="equal", people=5, total=1), dict(mode="mine", share=120001),
    dict(mode="mine", share=0), dict(mode="mine"), dict(items=[1]*51), dict(items=[-1]), dict(mode="bad")])
def test_invalid_drafts_cannot_be_confirmed(make, fields):
    client = make()
    join(client)
    assert code(client.post(SAVE, json={**ORDER, **fields, "confirmed": True}), 422) == "invalid"
    assert not usage(client, "by_hand")


def test_manual_limit(make):
    client = make(by_hand_per_day=0)
    join(client)
    assert code(client.post(SAVE, json=ORDER), 429) == "limit"


def test_simultaneous_taps(make):
    client = make()
    join(client)
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(save, [client, client])
    assert first == second and len(first["changes"]) == 1
    assert usage(client, "by_hand") == 1


@pytest.mark.parametrize("fields", [
    dict(items=[15238, 20000, 7619, 2381, 4762], extras=2500),
    dict(items=[52400], extras=3000), dict(items=[55000], extras=-2400),
    dict(items=[50000, None]), dict(items=[50000], incomplete=True)])
def test_match_either_sum_within_one_rupee_or_skip_unreadable(make, fields):
    client = make()
    join(client)
    assert save(client, total=52500, **fields)["changes"]


def test_over_one_rupee_off_both_ways(make):
    client = make()
    join(client)
    assert save(client, total=52500, items=[50000], extras=2399) == dict(duplicate=False, mismatch=True)


def test_suggestion_choice_and_learned_category(make):
    from tests.test_bill_reader import Documents, begin, upload, PATH
    client = make(Documents(category="eating_out"))
    assert client.post(begin(client)).json()["data"]["category"] == "eating_out"

    def category(i, **fields):
        result = save(client, request_id=str(i), date=f"2025-01-0{i}", **fields)
        return result["changes"][0]["after"]["category"]

    assert category(1, suggested="fuel") == "fuel"
    assert category(2, suggested="groceries") == "groceries"
    assert category(3, suggested="typo") == "other"
    assert category(4, category="chai_snacks", suggested="fuel") == "chai_snacks"
    handle = upload(client).json()["data"]["job"]
    assert client.post(PATH + "/" + handle).json()["data"]["category"] == "chai_snacks"
    assert category(5, shop="ASHA", suggested="fuel") == "chai_snacks"
    assert category(6, category="other") == "other"
    assert category(7, suggested="fuel") == "other"


def test_remembered_custom_category_on_bill(make):
    from tests.test_bill_reader import Documents, begin
    client = make(Documents(category="fuel"))
    path = begin(client)
    client.post("/api/entries", json=dict(request_id="x", item="Asha", amount=10, category="School rides"))
    data = client.post(path).json()["data"]
    assert data["category"] == "School rides" and data["category"] in data["customs"]
    assert save(client, suggested="fuel")["changes"][0]["after"]["category"] == "School rides"
