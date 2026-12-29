"""Turn an AI chat's answer into the kit's labels. No network access.

The campaign form copies the prompt and reads the pasted answer with chat_labels.js.
This module supplies the questions and binds what the form saved.
"""

import re

from .contracts import ROOT, arr, enum, nullable, obj, vocab

# The questions in examples/vision/prompt.txt, in order.
FIELDS = (
    ("axes", "intended_audience"),
    ("axes", "need"),
    ("axes", "messaging_theme"),
    ("axes", "angle"),
    ("axes", "hook_tactic"),
    ("axes", "headline_tactic"),
    ("axes", "offer_type"),
    ("frames", "subject"),
    ("frames", "layout"),
    ("frames", "text_density"),
    ("frames", "brand_mark"),
    ("frames", "visible_cta"),
    ("frames", "role"),
)
CHATS = {
    "chat-chatgpt": "ChatGPT",
    "chat-claude": "Claude",
    "chat-gemini": "Gemini",
    "chat-copilot": "Copilot",
    "chat-other": "Another AI chat",
}
_NOTE = 220
PICKED = "-picked"  # Ends the ID of evidence for a person's answer. No chat writes it.


def _public():
    return (ROOT / "examples/vision/prompt.txt").read_text(encoding="utf8")


def unclear(fields):
    return {k: dict(value="unclear", confidence=None, evidence_ids=[]) for k in fields}


def questions(brand, tax):
    """The prompt's questions, each with this workspace's own choices and their names."""
    fields = vocab(brand, tax)
    asks = dict(re.findall(r"^(\d+)\. (.*?\?)", _public(), re.M))
    names = {
        "need": brand["needs"],
        "intended_audience": brand.get("audience_labels", {}),
        "messaging_theme": brand.get("theme_labels", {}),
    }
    return [
        dict(
            n=n,
            group=group,
            field=field,
            ask=asks[str(n)],
            options=[
                [key, names.get(field, {}).get(key) or key.replace("_", " ")]
                # The last two are the kit's own ways to say nothing.
                for key in fields[group][field][:-2]
            ],
        )
        for n, (group, field) in enumerate(FIELDS, 1)
        if field in fields[group]
    ]


def prompt(brand, tax):
    """The public prompt with this workspace's lists.

    The form puts the ad's name in place of {ad}, and the ad's words at the end.
    """
    asked = {q["n"]: q for q in questions(brand, tax)}

    def choice(field, key, name):
        # A short name alone says little about a need, so give the question too.
        return f"{key.replace('_', ' ')} ({name})" if field == "need" else name

    def line(match):
        q = asked.get(int(match[1]))
        if not q:
            return ""
        start = re.sub(r" (?:A few words|Pick one: .*)\.$", "", match[0].rstrip("\n"))
        choices = ", ".join(choice(q["field"], *option) for option in q["options"])
        return f"{start} Pick one: {choices}.\n"

    text = re.sub(r"^(\d+)\. .*\n", line, _public(), flags=re.M)
    text = re.sub(r"these \d+ questions", f"these {len(asked)} questions", text)
    for old, new in (
        ("If you can't tell,", "If you can't tell, or nothing on the list fits,"),
        # With two ads in the form, an answer has to say which one it is for.
        ("(0 to 100%).", '(0 to 100%). Write "{ad}" in the top left cell.'),
        ("\nMy ad\n", "\n{ad}\n"),
        # Quotes that say where they come from can be checked. Many pictures have a
        # headline and a button of their own.
        ("headline do?", "headline do? Use the Headline I typed below."),
        (
            "quote the exact words.",
            "quote the exact words. Start with Picture for anything in the picture,"
            " even its own headline or button. Start with Text, Headline or Button"
            " only for the words I typed below.",
        ),
    ):
        text = text.replace(old, new)
    floor = 100 * brand["policy"]["minimum_confidence"]
    text = re.sub(r"under \d+% sure", f"under {floor:g}% sure", text)
    return text.removesuffix("Text:\nHeadline:\nButton:\n")


def contract(brand, tax):
    """What the form may save for one ad."""
    text = {"type": "string", "maxLength": 400}
    label = {
        "said": text,
        "sure": nullable({"type": "number", "minimum": 0, "maximum": 100}),
        "where": text,
        "from": arr(enum("headline primary platform_cta ocr pixels"), 1, 5, True),
        "picked": {"type": "boolean"},
    }
    return obj(
        model=enum(CHATS),
        checked={"type": "boolean"},
        labels={
            "type": "object",
            "properties": {
                q["field"]: obj(value=enum(key for key, _ in q["options"]), **label)
                for q in questions(brand, tax)
            },
            "additionalProperties": False,
        },
    )


def _note(label):
    parts = []
    if label["picked"]:
        parts.append("A person picked this.")
        if label["said"]:
            sure = "" if label["sure"] is None else f", {label['sure']:g}% sure"
            parts.append(f'The chat said "{label["said"][:80]}"{sure}.')
        else:
            parts.append("The chat gave no answer.")
    if label["where"]:
        parts.append(label["where"])
    return " ".join(parts)[:_NOTE]


def observation(tax, chat, stamp, locale):
    """Bind the saved labels as a model's answer. Whatever was left out stays unclear."""
    groups = {group: unclear(tax[group]) for group in ("axes", "frames")}
    evidence = []
    for group, field in FIELDS:
        label = chat["labels"].get(field)
        if not label:
            continue
        by = PICKED if label["picked"] else ""
        ids = {source: f"{field}-{source}{by}" for source in label["from"]}
        evidence += [
            dict(
                id=key,
                source=source,
                note=_note(label),
                box=None,
                part=1 if source in ("ocr", "pixels") else None,
                start_ms=None,
                end_ms=None,
            )
            for source, key in ids.items()
        ]
        sure = label["sure"]
        groups[group][field] = dict(
            value=label["value"],
            confidence=1 if label["picked"] else None if sure is None else sure / 100,
            evidence_ids=list(ids.values()),
        )
    return dict(
        source="model",
        model_ref=chat["model"],
        # Keep answers a person changed apart from the chat's own.
        prompt_version="chat-v1-checked" if chat["checked"] else "chat-v1",
        taxonomy_version=tax["version"],
        observed_at=stamp,
        locale=locale,
        evidence=evidence,
        axes=groups["axes"],
        segments=[dict(part=1, start_ms=None, end_ms=None, tags=groups["frames"])],
    )
