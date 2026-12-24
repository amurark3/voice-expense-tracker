import os

from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

response = client.chat.completions(
    model="sarvam-105b",
    messages=[{"role": "user", "content": "Say hello in Hindi, Tamil and Bengali."}],
    max_tokens=2000,
)

print(response.choices[0].message.content)
