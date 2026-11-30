import json

from trenitmix.core.turns import numbered, turns_json

# Shapes seen in teacher output (as in tests/transcript/test_transcript_ms3.py): a strict tag,
# markdown around a tag, a space inside a tag, a chorus line, a stage direction, an empty turn.
TRANSCRIPT = (
    "[Ali-Tech Lead]: Deploy'u yarın yapalım.\n"
    "**[Ayşe-Senior Backend Dev]:** Pipeline hazır, test ettim.\n"
    "[Elif- Customer Success]: Müşteriye haber veririm.\n"
    "[Hepsi]: Tamam!\n"
    "(gülüşmeler)\n"
    "[Can-CS]:\n"
    "\n"
    "[Ali-Tech Lead]: O zaman toplantıyı bitirelim.\n"
)
ROLES = ["Backend Dev", "Customer Success", "Tech Lead"]


def test_numbered_turns_carry_their_tag_kind():
    nt = numbered(TRANSCRIPT, ROLES)
    assert [(t["turn"], t["name"], t["role"], t["tag"]) for t in nt["turns"]] == [
        (1, "Ali", "Tech Lead", "strict"),
        (2, "Ayşe", "Senior Backend Dev", "loose"),
        (3, "Elif", "Customer Success", "loose"),
        (4, None, "Hepsi", "chorus"),
        (5, "Ali", "Tech Lead", "strict"),
    ]
    assert nt["turns"][0]["text"] == "Deploy'u yarın yapalım."
    assert nt["flags"] == {"reversed": False, "untagged": 1, "nameless": 0, "chorus": 1}


def test_a_nameless_tag_of_a_declared_role():
    nt = numbered("[CTO]: Tamam.\n[Ali-PM]: Peki.\n", ["CTO", "PM"])
    assert [(t["name"], t["role"], t["tag"]) for t in nt["turns"]] == [
        (None, "CTO", "nameless"),
        ("Ali", "PM", "strict"),
    ]


def test_a_reversed_transcript_puts_the_name_first():
    nt = numbered("[PM-Melis]: Başlayalım.\n[CTO-Can]: Olur.\n", ["PM", "CTO"])
    assert [(t["name"], t["role"]) for t in nt["turns"]] == [("Melis", "PM"), ("Can", "CTO")]
    assert nt["flags"]["reversed"] is True


def test_turns_json_is_what_the_model_sees():
    nt = numbered("[Ali-PM]: Peki.\n[CTO]: Tamam.\n", ["CTO", "PM"])
    s = turns_json(nt["turns"])
    assert json.loads(s) == [
        {"turn": 1, "name": "Ali", "role": "PM", "text": "Peki."},
        {"turn": 2, "name": None, "role": "CTO", "text": "Tamam."},
    ]
    assert s.count("\n") == 3  # "[", one line per turn, "]"
