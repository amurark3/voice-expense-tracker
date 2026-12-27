"""Makes the iPhone shortcut that hands a payment message to Bahi Khata. On a Mac:

python tools/make_shortcut.py unsigned.shortcut
shortcuts sign --mode anyone --input unsigned.shortcut --output app/static/bahi-khata-payments.shortcut
"""
import plistlib
import sys
import uuid

ADDRESS = "https://bahi-khata-voice.vercel.app/#pay="
CODE = r"\b(?:otps?|one[- ]?time[- ]?(?:password|passcode|pin)|verification code|passcode|code(?: is)?[ :]*\d{4,8})\b"
NUMBER = r"(?:(?!\b(?:call|dial|sms|report)\b)[^.!?\d]){0,40}\b\d{4,8}\b"
REST = r"[^.!?\d]*(?=[.!?\d]|\Z)"
NO = "na|naa|mat|nahin?|न|ना|मत|नहीं|नका|नये|না|নয়|ન|નહીં|નહિ|ਨਾ|ਨਹੀਂ|வேண்டாம்|கூடாது|பகிராதீர்கள்|వద్దు|చేయవద్దు|ಬೇಡಿ|ಬಾರದು|അരുത്|ନାହିଁ"
# "Never share your OTP" stands under many real payments. Only a code that is really there stops a message.
ADVICE = (rf"(?:\b(?:never|without|nobody|(?:do|does|should|must|is|are|will) ?n[o'’]t|don['’]?t|not to)\b"
          rf"(?=[^.!?\d]{{0,60}}{CODE})(?![^.!?\d]*{CODE}{NUMBER}){REST}"
          rf"|{CODE}(?!{NUMBER})(?=[^.!?\d]{{0,30}}\b(?:never|not)\b[^.!?\d]{{0,20}}\b(?:shared?|disclosed?|needed|required|asked)\b"
          rf"|[^.!?।\d]{{0,60}}\s(?:{NO})(?=[\s.!?।]|\Z)){REST})")
WORDS = (r"\b(?:debited|deducted|credited|spent|sent|received|paid|withdrawn|withdrawal|wdl|refund(?:ed)?|transferred|charged|purchase|successful(?:ly)?"
         r"|(?:debit|credit) (?:inr|rs)|[dc]r\.? (?:from|to))\b")
PAYMENT = rf"(?is)\A(?!(?:{ADVICE}|(?!{ADVICE}|{CODE}).)*(?!{ADVICE}){CODE}).*{WORDS}.*\Z"
ids = {n: str(uuid.uuid4()).upper() for n in ("text", "match", "encoded", "group")}
INPUT = {"Type": "ExtensionInput"}


def output(name, label):
    return {"OutputUUID": ids[name], "Type": "ActionOutput", "OutputName": label}


def attached(value):
    return {"Value": value, "WFSerializationType": "WFTextTokenAttachment"}


def string(value, before=""):
    return {"Value": {"string": before + "\ufffc", "attachmentsByRange": {f"{{{len(before)}, 1}}": value}},
            "WFSerializationType": "WFTextTokenString"}


def step(name, **values):
    return {"WFWorkflowActionIdentifier": "is.workflow.actions." + name, "WFWorkflowActionParameters": values}


text = output("text", "Text")
steps = [
    step("detect.text", UUID=ids["text"], WFInput=attached(INPUT)),
    step("text.match", UUID=ids["match"], text=string(text), WFMatchTextPattern=PAYMENT, WFMatchTextCaseSensitive=False),
    step("conditional", GroupingIdentifier=ids["group"], WFControlFlowMode=0, WFCondition=100,
         WFInput={"Type": "Variable", "Variable": attached(output("match", "Matches"))}),
    step("urlencode", UUID=ids["encoded"], WFEncodeMode="Encode", WFInput=string(text)),
    step("openurl", WFInput=string(output("encoded", "URL Encoded Text"), ADDRESS)),
    step("conditional", GroupingIdentifier=ids["group"], WFControlFlowMode=2)]
shortcut = {
    "WFWorkflowActions": steps, "WFWorkflowClientVersion": "2700.0.4", "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900", "WFWorkflowHasOutputFallback": False, "WFWorkflowImportQuestions": [],
    "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983, "WFWorkflowIconGlyphNumber": 59771},
    "WFWorkflowTypes": ["ActionExtension"], "WFWorkflowInputContentItemClasses": ["WFStringContentItem"],
    "WFWorkflowNoInputBehavior": {"Name": "WFWorkflowNoInputBehaviorGetClipboard", "Parameters": {}},
}

if __name__ == "__main__":
    with open(sys.argv[1], "wb") as file:
        plistlib.dump(shortcut, file, fmt=plistlib.FMT_BINARY)
