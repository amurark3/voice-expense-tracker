"""What the models are told about the savings goal, and the words by which code notices that one may be meant."""
import re

from app.wording import plain

GOAL_FIRST = """- Wanting to save money, asking how that goal is going, or asking whether they can afford or should buy something:
  status "done", actions empty, goal filled. Never an "add": nothing has been paid yet."""
GOAL_RULES = """The goal, which is null or left out for everything else:
- kind "set": they want to save an amount this month, change that amount, or say how much money they have until the
  month ends. saving is the amount they want to keep, money is all they have. "is mahine 2000 bachane hain" has saving
  2000 and no money.
- kind "remove": they no longer want the goal or the gullak (the piggy bank).
- kind "status": they ask how the gullak or the goal is going, or how much they can still spend.
- kind "afford": they ask whether they can or should spend on something. Give price, item, and category as for an expense.
- Give only amounts they said. When one is missing, leave it out and never ask for it: the status stays "done".
- Money already put into gold, a deposit, SIP or chit fund is an "add" under savings_gold and no goal.
  Buying a gullak or piggy bank ("gullak kharida 150") is an "add" like any other purchase.
"""

# Beginnings of words in Latin letters, and parts of words in the Indian scripts, where endings are joined on.
_LATIN = ("sav(?:e|ing)|afford|budget|goal|piggy|gull?ak|bacha(?:ne|na|o|u|ya|ye|kar|t|v)|bachat|(?:can|could|may|should) (?:i|we)|"
          "sak(?:ta|te|ti|enge|unga|ungi)|kharid ?(?:u|lu|le|na chah)|le l(?:u|oo)n|lena chah|undiyal|hundi|kudukka|golak|galla")
_INDIAN = (
    "बचा|बचत|वाचव|साठव|गुल्लक|गल्ल|सकता|सकते|सकती|सकूँ|सकूं|लूँ|लूं|खरीदूँ|खरीदूं|लेना चाहिए|शकत|शकेन|परवड|घेऊ का|"
    "জমাব|জমাতে|জমানো|বাঁচা|সঞ্চয়|ভাঁড়|পারি|পারব|কিনব|নেব|যাবে কি|"
    "சேமி|சேர்த்து வ|மிச்சம்|உண்டியல|முடியுமா|லாமா|"
    "ఆదా|పొదుపు|దాచ|డిబ్బీ|కిడ్డీ|చ్చా|గలనా|గలమా|"
    "બચાવ|બચત|ગલ્લ|શકું|શકાય|શકીએ|પોસાય|લઉં|"
    "ಉಳಿಸ|ಉಳಿತಾಯ|ಹುಂಡಿ|ಬಹುದಾ|ಬಹುದೇ|ಬೋದಾ|"
    "ലാഭി|മിച്ചം|മാറ്റിവ|സമ്പാദ|കുടുക്ക|ാമോ|പറ്റുമോ|കഴിയുമോ|"
    "ਬਚਾ|ਬੱਚਤ|ਗੋਲਕ|ਬੁਗਨੀ|ਸਕਦ|ਸਕਾਂ|ਲਵਾਂ|ਖਰੀਦਾਂ|"
    "ସଞ୍ଚୟ|ବଞ୍ଚା|ଡବା|ପାରିବି|ପାରିବୁ|ପାରେ କି|କିଣିବି")
_PLAN = re.compile(rf"(?<!\w)(?:{_LATIN})|{plain(_INDIAN)}")

# How likely a yes must be before the app acts on it, and how unlikely for a clear no.
PAID_FOR = 0.5
NOT_PLANNED = 0.2
SAID = 0.7
PAID = {"paid": "Does the person tell of money that they have already spent, paid, lent or put away, and not ask whether they "
                "can or should buy something, nor say how much they want to save or how much money they have?"}
PLANNED = {"planned": "Does the person want to save money from now on, or say how much money they have to spend, and not tell "
                      "of money that they have already put into gold, a deposit or other savings?"}
SAYS = "Does the person say the amount of {amount} rupees, in digits or in words of any language?"

ONLY_PLANNED = ("They seem to ask whether they can buy something, or to speak of money they want to save or still have, and not "
                "to tell of money they have spent. Then nothing may be added: fill goal instead. For anything they did pay "
                "for, repeat its action.")
PUT_AWAY = ("They seem to tell of money that they have already paid, and not of a goal: money put into savings is an expense "
            "under savings_gold, and a gullak they bought is a purchase. Then add it and leave goal out. If they have not "
            "paid anything yet, repeat your reply.")
ABOUT_GOAL = ("They seem to speak of saving money, or of whether they can afford something. If so, the status is "
              '"done" with goal filled, even when an amount is missing. If not, repeat your reply.')
NOT_CLEAR = "It is not clear whether they already paid for this, or only ask whether they can or want to."


def may_plan(text: str) -> bool:
    """Whether words for saving or for "can I" are in it. Many expenses have none, so they need no check."""
    return bool(_PLAN.search(plain(text)))
