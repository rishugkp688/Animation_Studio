# Biggest Liar — director's notes

## Read-through (story method checklist)

- **World rule, first line:** "Where I live, your number counts every lie you've ever told." Visible
  at 0:01: Jay nods to his mom and his 56 ticks to 57.
- **The exception:** Maya's 0. She is proud of it (smirk in sh03); it is her whole identity.
- **The person who seems wrong:** Dad, 4011, "the biggest liar in town."
- **Mute test:** works without sound. The counters carry it: 4011 → 4012 as he nods ("I already ate"),
  4013 as he smiles at her, then he slumps with his hands over his face. A stranger reads "every
  tick is a kind lie" from the pictures; narration only names the number. The choice is visual: her
  0 becomes 1 with a sparkle in front of the nurse; the nurse's 880 becomes 881.
- **Hook test (0:02):** a kid nods at his mom and the number over his head goes up with a chime.
- **Why now?** "One night, there was no one to watch me": the first time she sees where he goes.
- **Who changes?** Maya: lying = shame → lying = love (she tells her first lie for him). The nurse
  (strict) lies too: "Then I didn't see a thing."
- **Is the last line earned?** "Your dad's the biggest liar in town" is said twice, word for word, in
  the same framing (sh05 / sh24). The answer reframes it: "I know. I want to be just like him."
- **Would I send this to a friend?** Yes, for the button and the nurse's counter.
- **Want / need / lie:** want = a perfect 0; need = to see what love costs him; lie = "lying is what bad
  people do." Broken on screen when her own counter becomes 1 and she looks up at it, determined.

## What is new for the engine (generalisation)

Three counters in one frame (sh23), the hero's counter changing because of something she says
(not a hug), an actor walking to and sitting on a chair on camera, a hand-hold ending, a
work-uniform wardrobe change, morning and afternoon at the same gate, five speaking parts.

## Engine changes this film needed (both found by layout QC, both general)

1. `sit` from standing swept straight legs through the seat: the hips reached the seat before the
   knees bent (`acting.py`, hips now follow the bend). No earlier film sat down on camera.
2. The seat approach point (0.45 m) put an adult's shins inside the chair; now 0.55 m (`layout.py`).
3. `hold_hand` allowed 0.08 m contact, less than two clasped hands overlap; now 0.15 m like
   `hold_shoulders`. Hand-hold had never been used in a film.

## Staging lessons

- A close shot on someone who turns their head to look at another actor shows a profile unless
  the camera is `"relative": "face"`. Five shots needed it (sh05, sh07, sh14, sh15, sh17, sh24).
- Side-by-side R6 adults touch arms at 0.9 m apart; a child holding an adult's hand works at 1.3 m
  with only the child reaching (both reaching crosses the arms).
- Kokoro reads "Every one" as "everyone" and ASR writes "ma'am" as "ma 'am"; "4,000" in the text
  matches what ASR hears. Qwen3 "ryan" ran away (15 s) with an emotional instruct; a calm instruct
  and a new seed fixed it.

## Length

68 s against a 45-65 s target (limit 78). Speech is 39 s; the rest is the wordless reaction beats
(sh06 walk-past, sh16 slump, sh18 asleep, sh21 looking up at her 1, sh23 three counters, sh26
hand-hold). Pads were trimmed once; cutting further would remove a beat, not air.
