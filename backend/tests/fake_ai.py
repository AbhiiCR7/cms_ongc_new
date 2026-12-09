"""A predictable stand-in for Ollama, used by every test except the real-model ones
(and by the browser-test server). It never opens a network connection.

Meaning: each text is turned into a vector of the TOPICS it mentions, so
"paper stuck in the printing machine" and "Printer paper jam" have the same meaning
(similarity 1.0) and a text about leave has nothing in common with them (0.0).

Replies: by default it answers from source [1] and cites it. A test can change
`reply` (text or a function of the prompt) or set `down = True`.
"""

import hashlib
import math
import re

from app.ai import ai_client
from app.models import EMBED_DIMENSIONS

TOPICS = {
    "printer": 0, "printing": 0, "paper": 0, "jam": 0, "toner": 0, "प्रिंटर": 0, "कागज": 0,
    "outlook": 1, "mail": 1, "email": 1, "emails": 1, "mailbox": 1,
    "vpn": 2, "network": 2, "wifi": 2, "internet": 2,
    "password": 3, "login": 3, "locked": 3,
    "omega": 4, "licence": 4, "license": 4,
    "monitor": 5, "screen": 5, "display": 5,
    "keyboard": 6, "keys": 6,  # used only by frontend/e2e/acceptance.spec.ts (Day 10)
}


class FakeAi:
    def __init__(self) -> None:
        self.down = False
        self.reply = None  # None: answer from source [1]; str; or function(prompt) -> str
        self.embedded: list[str] = []
        self.prompts: list[list[dict]] = []

    def vector(self, text: str) -> list[float]:
        v = [0.0] * EMBED_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            if word in TOPICS:
                v[TOPICS[word]] += 1
        if not any(v):  # no known topic: a direction of its own, unrelated to the rest
            v[100 + int(hashlib.sha256(text.encode()).hexdigest(), 16) % 900] = 1
        size = math.sqrt(sum(x * x for x in v))
        return [x / size for x in v]

    def embed(self, texts, config, **_):
        if self.down:
            raise ai_client.AiUnavailable("fake: down")
        self.embedded += texts
        return [self.vector(t) for t in texts]

    def chat(self, system, messages, config, **_):
        if self.down:
            raise ai_client.AiUnavailable("fake: down")
        self.prompts.append([{"role": "system", "content": system}, *messages])
        prompt = messages[-1]["content"]
        if callable(self.reply):
            return self.reply(prompt)
        if self.reply is not None:
            return self.reply
        title = re.search(r"\[1\] (.+)", prompt)
        return f"Please follow these steps from \"{title.group(1) if title else '?'}\".\n1. Do the steps [1]."

    def install_for_good(self) -> "FakeAi":
        """For the browser-test server, which runs until it is stopped."""
        ai_client.embed, ai_client.chat = self.embed, self.chat
        ai_client.is_up = lambda config: not self.down
        return self

    def install(self, monkeypatch) -> "FakeAi":
        monkeypatch.setattr(ai_client, "embed", self.embed)
        monkeypatch.setattr(ai_client, "chat", self.chat)
        monkeypatch.setattr(ai_client, "is_up", lambda config: not self.down)
        return self
