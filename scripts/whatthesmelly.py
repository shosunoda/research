from anthropic import Anthropic
import os

client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

try:
    models = client.models.list()
    for m in models.data:
        print(m.id)
except Exception as e:
    print("Failed to list models:", e)
client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
resp = client.messages.create(
    model="claude-3-7-sonnet-20250219",
    max_tokens=20,
    messages=[{"role": "user", "content": "Say hi in one word"}]
)
print(resp)