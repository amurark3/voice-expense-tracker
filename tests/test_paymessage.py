"""Invented notifications. Only the cleaned draft leaves the message reader."""
import json

from tests.test_page_parts import run

SPENT = [
    ("HDFC Bank: Rs.250.00 debited from A/c XX0234 to Chaayos on 24-12-26. UPI Ref No 611112223333. Avl Bal Rs.8,145", 25000, "Chaayos"),
    ("Dear UPI user A/C X8332 debited by 150.50 on 24Dec26 transfer to RANI TEA Ref No 621111222233 -SBI", 15050, "Rani Tea"),
    ("ICICI Bank Acct XX1750 debited for Rs 32.75 on 24-Dec-26; chaayos.pay@icici credited. UPI:621111222234", 3275, "Chaayos Pay"),
    ("Axis Bank A/c **9988 debited INR 1,23,450.09 towards New Stores via UPI. Bal INR 200", 12345009, "New Stores"),
    ("Kotak Bank: Sent Rs. 1,010 to VPA chai.house@okaxis from a/c XX8800", 101000, "Chai House"),
    ("PNB: Your account XX2234 has been debited with INR 67 to Ravi. Available balance INR 900", 6700, "Ravi"),
    ("BoB: Rs. 8 debited to TEA SHOP on 24/12/2026. UTR:ABC123456", 800, "Tea Shop"),
    ("Canara Bank: Your a/c **9021 is debited by Rs. 40.00 for UPI to Meena; Ref: 1234567", 4000, "Meena"),
    ("IDFC FIRST Bank: INR 399 spent on your debit card ending 4444 at METRO on 24.12.26", 39900, "Metro"),
    ("YES Bank: INR 18.90 debited from A/C xx4811 to VPA fresh-milk@ybl. UPI Ref: 123456", 1890, "Fresh Milk"),
    ("Paytm: Paid ₹50 to Raju via UPI", 5000, "Raju"),
    ("PhonePe • You paid ₹310.10 to Mira & Sons. Transaction ID T2612247777", 31010, "Mira & Sons"),
    ("Google Pay: You sent ₹20 to Rina", 2000, "Rina"),
    ("BHIM: Payment of Rs.65 to Maya successful. UTR 512345678901", 6500, "Maya"),
    ("Rs 255.50 spent on HDFC Bank Credit Card xx0099 at Cafe Rose. Avl limit Rs 8000", 25550, "Cafe Rose"),
    ("Your SBI Debit Card XX9012 was used for a purchase of INR 999 at GREEN MART on 24 Dec 2026", 99900, "Green Mart"),
    ("₹72 paid to चाय घर UPI Ref 625555667777", 7200, "चाय घर"),
    ("सूचना: A/c XX0034 debited ₹२५० to पूजा भंडार on 24/12/26", 25000, "पूजा भंडार"),
    ("আপনার অ্যাকাউন্ট থেকে ₹৮০ debited to চা ঘর", 8000, "চা ঘর"),
    ("வணக்கம்! Paid ₹45 to உணவகம்", 4500, "உணவகம்"),
    ("Sent INR100.5 to tea_shop27@ybl on 2026-12-24", 10050, "Tea Shop"),
    ("Paid Rs 53 to 9898989898@upi", 5300, ""),
    ("INR 10 debited from A/C XX1133 via UPI. Call 9898989898 if not you", 1000, ""),
    ("₹20 debited to account 999123456789. Not you? Call 180010000", 2000, ""),
    ("Paid Rs.70 to Anu 9876543210 (UPI Ref No. 456456456456)", 7000, "Anu"),
    ("A/c debited by INR 17 to Jaya. If not done by you, call 1800000000", 1700, "Jaya"),
    ("Avl Bal: ₹9,000. You paid ₹95 to Kiran", 9500, "Kiran"),
    ("UPI AutoPay: Rs 99 debited for Netflix as per mandate", 9900, "Netflix"),
    ("₹399 debited towards UPI/632222222222/Chai Point/axis", 39900, "Chai Point"),
    ("You have successfully paid ₹1.05 to Rohan using PhonePe", 105, "Rohan"),
    ("INR 16.00 has been debited from account xx123. VPA: zomato@upi", 1600, "Zomato"),
    ("Money sent! ₹60 to Fresh Fruit, UPI transaction ID 421122334455", 6000, "Fresh Fruit"),
    ("SBI: Rs.150 debited from a/c xx0288 and credited to Tea Corner on 24 Dec 26", 15000, "Tea Corner"),
    ("UPI payment successful: ₹60 to Mini Market", 6000, "Mini Market"),
    ("Paid ₹400 to Devi. Bank Ref #444444555555", 40000, "Devi"),
    ("Your account was debited INR 220.00 for UPI txn. Payee: Leela", 22000, "Leela"),
    ("₹300 spent at City Bus using card **8765", 30000, "City Bus"),
    ("A/C debited for Rs. 2,500.00 by UPI to Ajay (ajay@ybl)", 250000, "Ajay"),
    ("Rs. 15 transferred to Mohan via BHIM", 1500, "Mohan"),
    ("Your card XX1111 was charged ₹120 at Cinema", 12000, "Cinema"),
]

IGNORE = [
    "OTP 123123 for ₹10 paid to Tea", "Your one time password for INR 500 debited is 123456",
    "One-time passcode to pay Rs 100", "Enter PIN to get ₹25 debited", "Never share OTP. Paid ₹50 to Nita",
    "Collect request from Arun to pay ₹100", "Request to pay Rs.8 sent to Asha",
    "Payment request sent for ₹30", "Raja requested ₹900. Accept to pay",
    "UPI: ₹60 debited, but transaction failed", "Failed to pay ₹70", "₹40 paid to Maya. Status: Declined",
    "Payment unsuccessful. If Rs 100 debited it will be returned", "₹10 debited. Payment pending",
    "Sent ₹22 to Rani. Processing", "Transaction initiated for INR 600", "₹3 paid to Shop. Status unknown",
    "₹50 debited but not successful", "Payment of ₹70 to Ravi rejected", "₹80 debited, transfer cancelled",
    "Your payment failed. No money debited ₹70", "₹55 debited then reversed", "Reversal of ₹16 paid yesterday",
    "INR 190 debited. Refund in 2 days", "Refunded ₹95 paid to Mohan", "Cashback ₹15 for ₹80 paid to Usha",
    "Balance INR 500", "Available balance Rs.1200 after last debit", "Available credit limit INR 7000",
    "Your minimum ₹150 is due", "Reminder: ₹500 to be paid today", "₹10 will be debited tomorrow",
    "Rs 555 is scheduled to be debited", "Your A/c may be debited by Rs.20", "₹50 not debited",
    "Mandate created for ₹100", "UPI mandate set up! ₹499 will be debited monthly",
    "AutoPay registered. Rs.500 to be debited", "Mandate approved for ₹19", "₹99 blocked on your card",
    "Get 10% off on ₹250 paid using UPI", "Offer! You paid ₹1 to unlock ₹500", "Earn rewards when ₹250 is spent",
    "You could have saved ₹100 when you paid", "Paid ₹0 to Shop", "You paid Rs.1,00 to Mall",
    "You paid ₹1.005 to Shop", "INR 10,00,001 debited", "₹1e4 paid to Store", "Sent ₹1000000000 to Store",
    "₹80 at X", "Your last payment was ₹20", "Debit card limit ₹5000", "₹150 debited असफल",
    "₹70 debited नहीं हुआ", "₹60 debited वापस", "₹10 paid to Raju विफल", "₹20 debited தோல்வி",
    "Ram sent you ₹50", "₹40 sent to you by Maya", "You received ₹300 from Noor",
    "Your account has been credited INR 80", "Received Rs 5 from Kiran. Avl Bal Rs 40",
    "₹144 paid to you by Sam", "Payment received! ₹80", "Your account credited ₹500 from Raj",
    "SBI: ₹20 debited from sender and credited to your account", "Amit paid you ₹80 via UPI",
    "Rs 50 paid to your credit card", "Credit card bill payment of ₹350 successful",
    "₹40 debited. Available balance ₹90. " + "x"*5000,
]


def read(folder, texts):
    return run(folder, "paymessage.js", {}, f"report({json.dumps(texts)}.map(s => part.readPayment(s)));")


def test_payments(tmp_path):
    drafts = read(tmp_path, [row[0] for row in SPENT])
    assert len(SPENT) >= 35
    for (text, amount, name), draft in zip(SPENT, drafts):
        assert draft and draft["flow"] == "expense", text
        assert (draft["amount"], draft["item"]) == (amount, name), text
        assert set(draft) == {"amount", "item", "date", "reference", "flow"}
    assert drafts[0]["reference"] == "611112223333"
    assert drafts[2]["reference"] == "621111222234"
    assert drafts[6]["reference"] == "ABC123456"
    assert drafts[11]["reference"] == "T2612247777"
    for index in (0, 1, 2, 6, 8, 15, 17, 20, 32):
        assert drafts[index]["date"] == "2026-12-24"


def test_no_spending(tmp_path):
    assert len(IGNORE) >= 45
    for text, draft in zip(IGNORE, read(tmp_path, IGNORE)):
        assert not draft or draft["flow"] == "income", text


def test_income_and_doubt(tmp_path):
    incoming, second, uncertain, invalid, missing, unsafe = read(tmp_path, [
        "Google Pay: You received ₹250 from Chandra", "Account credited Rs 10 by Raj",
        "₹20 and ₹30 debited to Cafe", "₹20 paid to Cafe on 31-02-26",
        "Amount debited. Balance Rs 900", "Paid ₹30 to <img src=x>"])
    assert incoming["flow"] == second["flow"] == "income"
    assert incoming["item"] == "Chandra" and second["amount"] == 1000
    assert uncertain["amount"] is None and invalid["date"] == ""
    assert missing is None and unsafe["item"] == ""


def test_bank_variants_and_untrusted_text(tmp_path):
    texts = [
        "Dear UPI user, A/C X2112 debited by 50.00 on date 24Dec26 trf to TEA TIME Refno 633333333333. If not u call 1800-SBI",
        "ICICI Bank Acct XX901 debited for Rs 90.00 on 24-Dec-26; Maya Stores credited. UPI:633333333334",
        "Sent Rs. 52.00 From HDFC Bank A/C *1111 To Tea Hut On 24/12/26 Ref 633333333335 Not You?",
        "Axis Bank: INR 100.00 debited from a/c XX3421 on 24-12-26. Info: UPI/P2M/633333333336/CAFE ROSE. Avl Bal: INR 8,008.01",
        "INR 68 debited to Asha. Available balance is Rs 1,230", "Paid ₹35 to +91 9999999999",
        "Sent ₹90 to you", "Asha sent INR 90 to your account", "₹30 debited. भुगतान लंबित है",
        "UPI: If debited ₹20, the bank will reverse it", "Alert sent for balance ₹900", "Rs 20 debited? Report fraud",
        "Your bank sent a notification for ₹90", "Rs 20 paid? Tap to verify", "Sent ₹70 to Maya. Status: in progress",
        "Your account will shortly be debited by ₹40", "UPI mandate of ₹50 successfully set up", "₹90 paid to Raju was not completed",
    ]
    drafts = read(tmp_path, texts)
    assert [d["item"] for d in drafts[:6]] == ["Tea Time", "Maya Stores", "Tea Hut", "Cafe Rose", "Asha", ""]
    assert [d["reference"] for d in drafts[:4]] == [str(633333333333+i) for i in range(4)]
    assert all(d is None or d["flow"] == "income" for d in drafts[6:])
