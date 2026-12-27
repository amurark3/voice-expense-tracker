"""What the models are told about the savings goal."""
GOAL_FIRST = """- Wanting to save money, asking how that goal is going, or asking whether they can afford or should buy something:
  status "done", actions empty, goal filled. Never an "add": nothing has been paid yet."""
GOAL_RULES = """The goal, which is null or left out for everything else:
- kind "set": they want to save money but name nothing that it is for, or say how much money they have to last them.
  It sets nothing: the app shows where they could save and asks what it is for. saving is the amount they want to keep,
  money is all they have. "is mahine 2000 bachane hain" has saving
  2000 and no money. "Of the 12600 I have left, put aside 3400" has money 12600 and saving 3400.
- kind "remove": they no longer want to save, or do not want to answer your question about it, such as "never mind" or
  "rehne do". Deleting a named goal is pot remove.
- kind "status": they ask how their saving is going without naming a goal, or how much they can still spend.
  Asking where, on what or how they could save, cut down or spend less, or what their habits are, is no "status" here:
  the outer status is then "chat", without goal.
- kind "afford": they ask whether they can or should spend on something. Give price, item, and category as for an expense.
  "Should I get a kettle for 925?" has price 925, item "kettle" and category "home_items".
- Always give every goal amount they said. Leave out only amounts they did not say. Never guess or ask for them.
  The status stays "done".
- Money already put into gold, a deposit, SIP or chit fund is an "add" under savings_gold and no goal.
  Buying a gullak or piggy bank ("gullak kharida 150") is an "add" like any other purchase.
"""

# How likely a yes must be before the app acts on it, and how unlikely for a clear no.
PAID_FOR = 0.5
NOT_PLANNED = 0.2
SAID = 0.7
SAID_IN_ANSWER = 0.3
PAID = {"paid": "Does the person tell of money that they have already spent, paid, lent or put away, and not ask whether they "
                "can or should buy something, nor say how much they want to save or how much money they have?"}
PLANNED = {"planned": "Does the person want to save money from now on, or say how much money they have to spend, and not tell "
                      "of money that they have already put into gold, a deposit or other savings?"}
SAYS = "Does the person say the amount of {amount} rupees, in digits or in words of any language?"
COUNT_ONLY = {"money": "Count only the total they have available.",
              "price": "Count only the price of the purchase they are considering.",
              "saving": "Count only what they want to save."}

ONLY_PLANNED = ("They seem to ask whether they can buy something, or to speak of money they want to save or still have, and not "
                "to tell of money they have spent. Then nothing may be added: fill goal instead. For anything they did pay "
                "for, repeat its action.")
PUT_AWAY = ("They seem to tell of money that they have already paid, and not of a goal: money put into savings is an expense "
            "under savings_gold, and a gullak they bought is a purchase. Then add it and leave goal out. If they have not "
            "paid anything yet, repeat your reply.")
ABOUT_GOAL = ("They seem to speak of saving money, or of whether they can afford something. If so, the status is "
              '"done" with goal filled, even when an amount is missing. If not, repeat your reply.')
NOT_CLEAR = "It is not clear whether they already paid for this, or only ask whether they can or want to."

