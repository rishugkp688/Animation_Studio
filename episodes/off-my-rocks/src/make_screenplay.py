"""Source for screenplay.json (kept as Python for comments). python3 make_screenplay.py > ../screenplay.json

Off My Rocks: a stormy coast, courage and a mentor. Written against the lessons in
studio/departments/01-story.md (headline first line, a rule with a price, a funny example,
"here's the weird part", a twist that re-reads "Off my rocks!", a legacy line).
"""
import json


def look(skin, hair, hcol, top, tcol, trim, pants, shoes, **kw):
    d = {"skin": skin, "hair": {"style": hair, "color": hcol},
         "outfits": {"default": {"top": {"style": top, "color": tcol, "trim": trim}, "pants": pants, "shoes": shoes}}}
    d.update(kw)
    return d


ada_look = look("#E9BE95", "pigtails", "#6B3A1E", "hoodie", "#E0B83A", "#F4EEE4", "#2C3E50", "#C23B30", freckles=True)
# years later she wears the keeper's navy coat
ada_look["outfits"]["keeper"] = {"top": {"style": "cardigan", "color": "#2A3A4A", "trim": "#C9C3B6"}, "pants": "#2C3E50", "shoes": "#2A2A2A"}


def V(i, text):
    return {"id": i, "who": "ada", "kind": "vo", "text": text}


def cam(size, on, side=0, height="eye", move="static", **kw):
    return dict(size=size, on=on, side=side, height=height, move=move, **kw)


def insert(at, yaw=0, dist=0.8, height="slight_high", **kw):
    return dict(size="insert", at=at, yaw=yaw, dist=dist, height=height, **kw)


def shot(i, beat, lines, c, act, **kw):
    d = {"id": i, "beat": beat, "lines": lines, "pad": kw.pop("pad", 0.05), "cam": c, "act": act}
    d.update(kw)
    return d


sp = {
 "title": "Off My Rocks",
 "look": "cinematic",
 "logline": "In a village where the lighthouse holds back a fog that keeps whatever it touches, a girl who is scared of the dark keeps bringing soup to the keeper who yells at every kid, until the night he goes blind and she climbs the 112 stairs in pitch black.",
 "theme": "Who keeps coming back is who you trust with the light.",
 "audience": "Instagram Reels / TikTok, phone in hand.",
 "style": "roblox-r6",
 "fps": 24,
 "narrator": "ada",
 "cast": {
  "ada": {"name": "Ada", "role": "lead, age 10, narrator, scared of the dark", "scale": 0.76, "look": ada_look, "badge": False},
  "brand": {"name": "Mr. Brand", "role": "the lighthouse keeper, ninety, grumpy, going blind", "scale": 1.0, "build": 1.05,
            "look": look("#E0B08A", "bald_sides", "#D4D4D2", "cardigan", "#2A3A4A", "#C9C3B6", "#3A3F4A", "#2A2A2A",
                         beard="#D4D4D2", wrinkles=True), "badge": False},
  "mom": {"name": "Mom", "role": "Ada's mother, lives nearest the water", "scale": 0.97,
          "look": look("#E9BE95", "bob", "#6B3A1E", "sweater", "#5A7FB0", "#F4EEE4", "#3A3F4A", "#E8D8C8"), "badge": False},
  "pell": {"name": "Mrs. Pell", "role": "neighbour whose shed the fog kept", "scale": 0.95,
           "look": look("#F0C8A8", "bun", "#E8E4E0", "cardigan", "#B5553F", "#F2E6C9", "#4A4F5E", "#6B4E3D", wrinkles=True, glasses="#3A2A20"), "badge": False},
  "kid1": {"name": "Tom", "role": "a village kid", "scale": 0.74,
           "look": look("#C98E68", "messy", "#1F1A18", "tee", "#3E7A4A", "#E9EEF7", "#2C3E50", "#F1F1F1"), "badge": False},
  "kid2": {"name": "Rosa", "role": "a village kid", "scale": 0.72,
           "look": look("#8D5A3B", "bob", "#1B1412", "hoodie", "#C94A6A", "#F4EEE4", "#3A3F4A", "#F1F1F1"), "badge": False},
  "kid3": {"name": "Finn", "role": "a kid, years later", "scale": 0.72,
           "look": look("#F0C8A8", "spiky", "#C9883E", "hoodie", "#3D72D9", "#E9EEF7", "#24272E", "#F1F1F1", freckles=True), "badge": False},
 },
 "voices": {
  "ada": {"engine": "qwen3", "speaker": "serena", "seed": 41, "tempo": 1.17,
          "instruct": "A young woman remembering her childhood by the sea, telling it close to the microphone: warm, quiet, a little haunted, every word clear."},
  "ada_keeper": {"engine": "qwen3", "speaker": "serena", "seed": 53,
                 "instruct": "A young woman shouting at a child from a rock by the sea, gruff on purpose but smiling underneath."},
  "brand": {"engine": "qwen3", "speaker": "ryan", "seed": 77,
            "instruct": "A gruff ninety-year-old lighthouse keeper with a rasping, weathered voice, shouting at a child to get away."},
  "brand_weak": {"engine": "qwen3", "speaker": "ryan", "seed": 91,
                 "instruct": "A ninety-year-old man lying hurt in the dark, weak and quiet, admitting something he has hidden for months."},
 },
 "lines": [
  V("n01", "The night the lighthouse went dark, only I knew the way up."),
  V("n02", "Our lighthouse doesn't guide ships. It holds back the fog."),
  V("n03", "If it goes out, the fog rolls in."),
  V("n04", "Whatever it touches, it keeps."),
  V("n05", "It kept a fishing boat once. Two goats. Mrs. Pell's shed."),
  V("n06", "She still waves at it."),
  V("n07", "One man keeps the light. Old Mr. Brand."),
  V("n08", "He's ninety. He says one thing."),
  {"id": "b01", "who": "brand", "kind": "dialogue", "text": "Off my rocks!"},
  dict(V("n09", "I'm Ada. I'm scared of the dark."), say="I'm Aida. I'm scared of the dark."),
  V("n10", "Every day, Mom sends me up with soup."),
  {"id": "b02", "who": "brand", "kind": "dialogue", "text": "Off my rocks!"},
  V("n11", "And every day, I come back."),
  V("n12", "He climbs one hundred and twelve stairs every night."),
  V("n13", "The light comes after the dark, he says."),
  V("n14", "Here's the weird part. He asked me to light his stove."),
  V("n15", "Then he poured tea onto the table, and didn't notice."),
  V("n16", "Friday, the storm came. The light stayed dark."),
  V("n17", "I found him alone, in the dark."),
  {"id": "b03", "who": "brand", "voice": "brand_weak", "kind": "dialogue", "text": "Can't see the stairs anymore, Ada."},
  V("n18", "The fog was coming. Straight for Mom's house."),
  V("n19", "Inside, the tower was pitch black."),
  V("n20", "I grabbed the rail, and I counted."),
  V("n21", "One. Two. Forty. I kept climbing."),
  V("n22", "One hundred and twelve."),
  V("n23", "I pulled the handle, like he did."),
  V("n24", "The light came after the dark."),
  V("n25", "The fog stopped at the wall, and rolled back out."),
  V("n26", "Every kid in this village has climbed his rocks."),
  V("n27", "He yelled. They all ran. Except one."),
  V("n28", "He wasn't chasing me off. He was counting who came back."),
  V("n29", "Now I keep the light."),
  {"id": "a01", "who": "ada", "voice": "ada_keeper", "kind": "dialogue", "text": "Off my rocks!"},
  V("n30", "Then I count who comes back."),
 ],
 "beats": [
  {"id": "hook", "purpose": "Storm, the tower dark, a small girl at its door: only she knows the way up.", "emotion": -2},
  {"id": "world", "purpose": "The rule (the light holds back the fog that keeps things) and its funny price: Mrs. Pell waves at her missing shed.", "emotion": 1},
  {"id": "wound", "purpose": "The keeper who yells at every kid; Ada, scared of the dark, who keeps coming back anyway.", "emotion": -1},
  {"id": "mystery", "purpose": "He climbs 112 stairs nightly, then starts asking for help and pours tea on the table.", "emotion": -2},
  {"id": "turn", "purpose": "Storm. The light stays dark. He is blind. The fog heads for Mom's house.", "emotion": -4},
  {"id": "choice", "purpose": "Pitch black: she holds the rail, counts to 112 and pulls the lever.", "emotion": 3},
  {"id": "reveal", "purpose": "He wasn't chasing kids off; he was counting who came back.", "emotion": 4},
  {"id": "button", "purpose": "Years later she keeps the light and yells 'Off my rocks!' at a kid who keeps coming.", "emotion": 5},
 ],
 "setups": [
  {"id": "off_my_rocks", "setup": "sh09", "payoff": "sh37", "note": "Brand's one sentence is Ada's at the end, with its meaning reversed."},
  {"id": "stairs", "setup": "sh14", "payoff": "sh28", "note": "'One hundred and twelve stairs' is the count that gets her to the top in the dark."},
  {"id": "light_after_dark", "setup": "sh16", "payoff": "sh30", "note": "'The light comes after the dark' is his line, then hers."},
  {"id": "scared_of_dark", "setup": "sh10", "payoff": "sh25", "note": "The girl with a night-light climbs a pitch-black tower."},
  {"id": "blind_clues", "setup": "sh17", "payoff": "sh23", "note": "Asking her to light the stove and missing the cup: he couldn't see."},
 ],
 "music": [
  {"at": "sh01", "mood": "hush"}, {"at": "sh02", "mood": "warm"}, {"at": "sh07", "mood": "pensive"},
  {"at": "sh17", "mood": "sparse"}, {"at": "sh21", "mood": "drive"}, {"at": "sh25", "mood": "hush"},
  {"at": "sh28", "mood": "rise"}, {"at": "sh30", "mood": "swell"}, {"at": "sh33", "mood": "resolve"},
  {"at": "sh39", "mood": "outro", "offset": 0.4},
 ],
 "scenes": [
  # ---------------------------------------------------------------- hook: the dark tower in the storm
  {"id": "sc01", "set": "lighthouse_point", "time": "storm", "beat": "hook", "ambience": "storm", "weather": "storm",
   "lights": {"lighthouse": 0, "cottage_lantern": 0},
   "cast": {"ada": {"at": [1.6, 1.0], "yaw": 175}}, "start_expr": {"ada": "scared"}, "start_look": {"ada": "lamp"},
   "shots": [
    shot("sh01", "hook", ["n01"], cam("ws", "ada", 165, "low", "push", relative="body", lens=20),
         [{"who": "ada", "t": 0.0, "look": "lamp", "expr": "scared"}, {"who": "ada", "t": 0.2, "do": "sfx", "kind": "thunder"},
          {"who": "ada", "t": 2.4, "look": "tower_door", "expr": "determined"}], pad=0.3),
   ]},
  # ---------------------------------------------------------------- world: the rule and its price
  {"id": "sc02", "set": "harbour", "time": "dusk", "beat": "world", "ambience": "harbour",
   "beam": {"at": "far_lamp", "speed": 40, "length": 34, "radius": 2.2},
   "fog": {"size": [110, 16, 7], "density": 0.08, "path": [[0.0, 0, -36, 3], [1.0, 0, -35, 3]]},
   "cast": {"ada": {"at": [1.0, -2.6], "yaw": 0}, "pell": {"at": [5.45, 3.9], "yaw": 180}},
   "start_expr": {"ada": "calm", "pell": "peaceful"}, "start_look": {"ada": "far_lamp", "pell": "pell_garden"},
   "shots": [
    shot("sh02", "world", ["n02"], cam("ews", "ada", 180, "high", "drift", relative="body", lens=22),
         [{"who": "ada", "t": 0.0, "look": "far_lamp"}]),
    shot("sh03", "world", ["n03"], cam("ms", "ada", 25, "eye", "push"),
         [{"who": "ada", "t": 0.0, "look": [0, -30, 2], "expr": "worried"}]),
    shot("sh04", "world", ["n04"], insert("mooring", yaw=-35, dist=1.3, height="high"),
         [{"who": "ada", "t": 0.2, "look": "mooring"}]),
    shot("sh05", "world", ["n05"], cam("ws", "pell", 155, "slight_high", "drift", relative="body", lens=22),
         [{"who": "pell", "t": 0.0, "look": "pell_garden"}]),
    shot("sh06", "world", ["n06"], cam("ms", "pell", 160, "slight_high", "push", relative="body"),
         [{"who": "pell", "t": 0.1, "do": "wave", "dur": 1.3, "expr": "happy"}], pad=0.3),
   ]},
  # ---------------------------------------------------------------- wound: the keeper and his one sentence
  {"id": "sc03", "set": "lighthouse_point", "time": "dusk", "beat": "wound", "ambience": "harbour",
   "beam": {"at": "lamp", "speed": 40, "length": 40, "radius": 2.6},
   "cast": {"brand": {"at": [3.4, -2.0], "yaw": 270}, "ada": {"at": [-1.8, -1.2], "yaw": 95}},
   "start_expr": {"brand": "grumpy", "ada": "shy"}, "start_look": {"brand": "ada", "ada": "brand"},
   "shots": [
    shot("sh07", "wound", ["n07"], cam("ws", "brand", 25, "low", "push", relative="body", lens=22),
         [{"who": "brand", "t": 0.0, "do": "hands_behind", "dur": 40, "expr": "grumpy"}]),
    shot("sh08", "wound", ["n08"], cam("ecu", "brand", 12, "eye", "push", relative="face"),
         [{"who": "brand", "t": 0.3, "look": "ada", "expr": "grumpy"}]),
    shot("sh09", "wound", ["b01"], cam("ms", "brand", 32, "slight_low", "push_fast"),
         [{"who": "brand", "t": 0.0, "do": "point", "at": "ada.top", "dur": 1.2, "expr": "angry"},
          {"who": "ada", "t": 0.3, "do": "flinch", "dur": 0.6, "expr": "scared"}], pad=0.3),
   ]},
  {"id": "sc04", "set": "ada_bedroom", "time": "night", "beat": "wound", "ambience": "house_night",
   "cast": {"ada": "bed"}, "start_expr": {"ada": "worried"}, "start_look": {"ada": "window"},
   "shots": [
    shot("sh10", "wound", ["n09"], cam("ms", "ada", 20, "slight_high", "push"),
         [{"who": "ada", "t": 0.0, "look": "window", "expr": "scared"}, {"who": "ada", "t": 1.2, "look": "nightlight", "expr": "shy"}]),
   ]},
  {"id": "sc05", "set": "harbour", "time": "dusk", "beat": "wound", "ambience": "harbour",
   "beam": {"at": "far_lamp", "speed": 40, "length": 34, "radius": 2.2},
   "cast": {"mom": {"at": [-11.26, 3.25], "yaw": 0}, "ada": {"at": [-11.0, 2.2], "yaw": 190}},
   "start_expr": {"mom": "tender", "ada": "neutral"}, "start_look": {"mom": "ada", "ada": "mom"},
   "shots": [
    shot("sh11", "wound", ["n10"], cam("two", ["mom", "ada"], 10, "slight_high", "drift"),
         [{"who": "mom", "t": 0.1, "do": "offer", "dur": 1.4, "both": True, "expr": "tender"},
          {"who": "ada", "t": 0.5, "do": "reach", "to": "mom.chest", "dur": 0.9},
          {"who": "ada", "t": 1.6, "do": "walk", "to": [-8.0, 0.6], "dur": 1.8, "expr": "determined"}]),
   ]},
  {"id": "sc06", "set": "lighthouse_point", "time": "dusk", "beat": "wound", "ambience": "harbour",
   "beam": {"at": "lamp", "speed": 40, "length": 40, "radius": 2.6},
   "cast": {"brand": {"at": [3.4, -2.0], "yaw": 270}, "ada": {"at": [-6.5, -3.2], "yaw": 70}},
   "start_expr": {"brand": "angry", "ada": "determined"}, "start_look": {"brand": "ada", "ada": "brand"},
   "shots": [
    shot("sh12", "wound", ["b02"], cam("ms", "brand", 32, "slight_low", "push_fast"),
         [{"who": "brand", "t": 0.0, "do": "point", "at": "ada.top", "dur": 1.2, "expr": "angry"}], pad=0.3),
    shot("sh13", "wound", ["n11"], cam("ws", "ada", 30, "eye", "track"),
         [{"who": "ada", "t": 0.0, "do": "flinch", "dur": 0.5, "expr": "scared"},
          {"who": "ada", "t": 0.4, "do": "walk", "to": [-3.6, -1.6], "dur": 1.9, "expr": "determined", "look": "brand"}]),
    shot("sh14", "mystery", ["n12"], cam("ws", "brand", 170, "low", "drift", relative="body", lens=22),
         [{"who": "brand", "t": 0.0, "do": "walk", "to": [2.0, 2.9], "dur": 2.8, "look": "tower_door"},
          {"who": "ada", "t": 0.5, "look": "brand", "expr": "hopeful"}]),
   ]},
  {"id": "sc07", "set": "lamp_room", "time": "dusk", "beat": "mystery", "ambience": "lamp_room",
   "cast": {"brand": {"at": [0.0, -1.3], "yaw": 180}}, "start_expr": {"brand": "calm"}, "start_look": {"brand": "lever"},
   "shots": [
    shot("sh15", "mystery", [], cam("mcu", "brand", 85, "eye", "push", relative="body"),
         [{"who": "brand", "t": 0.05, "do": "reach", "to": "lever", "dur": 0.8, "expr": "calm"},
          {"who": "brand", "t": 0.6, "do": "sfx", "kind": "lever"}], dur=1.1),
    shot("sh16", "mystery", ["n13"], cam("ms", "brand", 45, "slight_low", "pull", relative="body", lens=28),
         [{"who": "brand", "t": 0.0, "look": "lens", "expr": "peaceful"}], lights={"lens": 1}),
   ]},
  {"id": "sc08", "set": "keeper_room", "time": "dusk", "beat": "mystery", "ambience": "living_room",
   "lights": {"stove": 0},
   "cast": {"brand": {"at": [-0.1, 1.05], "yaw": 0}, "ada": {"at": [1.05, -0.3], "yaw": 340}},
   "start_expr": {"brand": "neutral", "ada": "neutral"}, "start_look": {"brand": "ada", "ada": "brand"},
   "shots": [
    shot("sh17", "mystery", ["n14"], cam("ws", "brand", -20, "slight_high", "push", lens=20),
         [{"who": "brand", "t": 0.3, "do": "point", "at": "stove", "dur": 1.2, "expr": "neutral"},
          {"who": "ada", "t": 1.2, "look": "stove", "expr": "surprise"},
          {"who": "ada", "t": 2.2, "do": "walk", "to": [1.88, 0.87], "dur": 1.5, "face": "stove"}]),
    shot("sh18", "mystery", [], insert("stove", yaw=70, dist=1.0, height="slight_high"),
         [{"who": "ada", "t": 0.0, "do": "sfx", "kind": "match"}, {"who": "ada", "t": 0.1, "look": "stove"}], dur=1.0,
         lights={"stove": 1}),
    shot("sh19", "mystery", ["n15"], insert("cup", yaw=25, dist=0.75, height="high"),
         [{"who": "brand", "t": 0.2, "do": "reach", "to": "tea_reach", "dur": 1.8, "expr": "calm"}], lights={"stove": 1}),
    shot("sh20", "mystery", [], cam("cu", "ada", -15, "eye", "push"),
         [{"who": "ada", "t": 0.0, "look": "brand", "expr": "worried"}], dur=1.1, lights={"stove": 1}),
   ]},
  # ---------------------------------------------------------------- turn: the storm, the dark light, the blind keeper
  {"id": "sc09", "set": "harbour", "time": "storm", "beat": "turn", "ambience": "storm", "weather": "storm",
   "lights": {"far_lighthouse": 0},
   "cast": {"mom": {"at": [-11.0, 2.6], "yaw": 10}}, "start_expr": {"mom": "worried"}, "start_look": {"mom": "far_lamp"},
   "shots": [
    shot("sh21", "turn", ["n16"], cam("ws", "mom", 150, "high", "drift", relative="body", lens=18),
         [{"who": "mom", "t": 0.1, "do": "sfx", "kind": "thunder"}, {"who": "mom", "t": 0.0, "look": "far_lamp", "expr": "worried"}]),
   ]},
  {"id": "sc10", "set": "keeper_room", "time": "storm", "beat": "turn", "ambience": "storm_inside",
   "lights": {"stove": 0, "lantern": 0, "candle": 0},
   "cast": {"brand": "armchair", "ada": {"at": [-2.3, -1.0], "yaw": 100}},
   "start_expr": {"brand": "eyes_closed", "ada": "scared"}, "start_look": {"ada": "brand"},
   "shots": [
    shot("sh22", "turn", ["n17"], cam("ws", "ada", 20, "slight_high", "track", lens=20),
         [{"who": "ada", "t": 0.0, "do": "sfx", "kind": "door"},
          {"who": "ada", "t": 0.1, "do": "run", "to": [0.85, -1.6], "dur": 1.7, "expr": "scared", "look": "brand"}]),
    shot("sh23", "turn", ["b03"], cam("two", ["brand", "ada"], 0, "slight_high", "push"),
         [{"who": "brand", "t": 0.0, "expr": "hurt", "look": "ada"},
          {"who": "brand", "t": 0.3, "do": "reach", "to": "ada.chest", "dur": 1.8},
          {"who": "ada", "t": 0.6, "expr": "teary"}]),
   ]},
  {"id": "sc11", "set": "harbour", "time": "storm", "beat": "turn", "ambience": "storm", "weather": "storm",
   "lights": {"far_lighthouse": 0},
   "fog": {"size": [70, 16, 7], "density": 0.12, "path": [[0.0, -4, -40, 3], [1.0, -4, -12, 3]]},
   "cast": {"mom": {"at": [-11.0, 2.6], "yaw": 10}}, "start_expr": {"mom": "scared"}, "start_look": {"mom": [-4, -20, 1.5]},
   "shots": [
    shot("sh24", "turn", ["n18"], cam("ews", "mom", 165, "high", "push", relative="body", lens=20),
         [{"who": "mom", "t": 0.0, "look": [-4, -20, 1.5], "expr": "scared"}, {"who": "mom", "t": 1.5, "do": "hand_chest", "dur": 1.2}]),
   ]},
  # ---------------------------------------------------------------- choice: 112 stairs in the dark
  {"id": "sc12", "set": "tower_stair", "time": "storm", "beat": "choice", "ambience": "tower",
   "lights": {"wall_lantern": 0, "lightning": 0},
   "cast": {"ada": {"at": [-0.45, -0.6], "yaw": 40}}, "start_expr": {"ada": "scared"}, "start_look": {"ada": "stairs_up"},
   "shots": [
    shot("sh25", "choice", ["n19"], cam("ws", "ada", 25, "worm", "push", lens=16),
         [{"who": "ada", "t": 0.0, "look": "stairs_up", "expr": "scared"}, {"who": "ada", "t": 0.3, "do": "sfx", "kind": "thunder"}]),
    shot("sh26", "choice", ["n20"], cam("ms", "ada", -30, "eye", "push"),
         [{"who": "ada", "t": 0.0, "do": "walk", "to": [0.1, -0.45], "dur": 1.0, "face": "rail"},
          {"who": "ada", "t": 1.1, "do": "reach", "to": "rail", "dur": 2.0, "expr": "determined"}]),
    shot("sh27", "choice", ["n21"], cam("ecu", "ada", 10, "eye", "push", relative="face"),
         [{"who": "ada", "t": 0.0, "expr": "eyes_closed", "look": "stairs_up"}, {"who": "ada", "t": 1.6, "expr": "determined"}]),
   ]},
  {"id": "sc13", "set": "lamp_room", "time": "storm", "beat": "choice", "ambience": "lamp_room", "weather": "rain",
   "cast": {"ada": {"at": [-1.6, 0.0], "yaw": 90}}, "start_expr": {"ada": "determined"}, "start_look": {"ada": "lens"},
   "shots": [
    shot("sh28", "choice", ["n22"], cam("ms", "ada", -50, "eye", "rise", lens=28),
         [{"who": "ada", "t": 0.0, "do": "look_around", "dur": 1.3, "expr": "surprise"}, {"who": "ada", "t": 1.3, "look": "lens"}]),
    shot("sh29", "choice", ["n23"], cam("ms", "ada", -85, "eye", "push", relative="body"),
         [{"who": "ada", "t": 0.0, "do": "walk", "to": [0.0, -1.3], "dur": 1.5, "face": "lever", "expr": "determined"},
          {"who": "ada", "t": 1.6, "do": "reach", "to": "lever", "dur": 1.0},
          {"who": "ada", "t": 2.1, "do": "sfx", "kind": "lever"}]),
    shot("sh30", "choice", ["n24"], cam("ms", "ada", 45, "slight_low", "pull", relative="body", lens=28),
         [{"who": "ada", "t": 0.0, "look": "lens", "expr": "hopeful"}, {"who": "ada", "t": 1.0, "expr": "joy"}],
         lights={"lens": 1}, pad=0.4),
   ]},
  {"id": "sc14", "set": "lighthouse_point", "time": "storm", "beat": "choice", "ambience": "storm", "weather": "storm",
   "beam": {"at": "lamp", "speed": 50, "length": 45, "radius": 3.0, "strength": 4.0},
   "cast": {"brand": {"at": [-5.9, 2.8], "yaw": 110}}, "start_expr": {"brand": "teary_smile"}, "start_look": {"brand": "lamp"},
   "shots": [
    shot("sh31", "choice", [], cam("ws", "brand", 180, "low", "rise", relative="body", lens=16),
         [{"who": "brand", "t": 0.0, "look": "lamp", "expr": "teary_smile"}], dur=2.0),
   ]},
  {"id": "sc15", "set": "harbour", "time": "storm", "beat": "choice", "ambience": "storm", "weather": "rain",
   "beam": {"at": "far_lamp", "speed": 50, "length": 40, "radius": 2.6, "strength": 4.0},
   "fog": {"size": [70, 16, 7], "density": 0.12, "path": [[0.0, -4, -11, 3], [0.35, -4, -11, 3], [1.0, -4, -40, 3]]},
   "cast": {"mom": {"at": [-11.0, 2.6], "yaw": 10}}, "start_expr": {"mom": "scared"}, "start_look": {"mom": "far_lamp"},
   "shots": [
    shot("sh32", "choice", ["n25"], cam("ms", "mom", 20, "slight_low", "push"),
         [{"who": "mom", "t": 0.0, "look": "far_lamp", "expr": "surprise"}, {"who": "mom", "t": 1.2, "expr": "teary_smile"},
          {"who": "mom", "t": 1.4, "do": "hand_chest", "dur": 1.5}]),
   ]},
  # ---------------------------------------------------------------- reveal: who came back
  {"id": "sc16", "set": "lighthouse_point", "time": "dusk", "beat": "reveal", "ambience": "harbour",
   "cast": {"brand": {"at": [3.4, -2.0], "yaw": 270}, "kid1": {"at": [1.6, -3.0], "yaw": 80}, "kid2": {"at": [1.2, -1.6], "yaw": 100}},
   "start_expr": {"brand": "angry", "kid1": "smirk", "kid2": "happy"}, "start_look": {"brand": "kid1", "kid1": "brand", "kid2": "brand"},
   "beam": {"at": "lamp", "speed": 40, "length": 40, "radius": 2.6},
   "shots": [
    shot("sh33", "reveal", ["n26"], cam("ws", "kid1", 30, "eye", "drift", lens=22),
         [{"who": "brand", "t": 0.2, "do": "point", "at": "kid1.top", "dur": 1.2, "expr": "angry"},
          {"who": "kid1", "t": 0.6, "do": "run", "to": [-1.6, -3.1], "dur": 2.5, "expr": "scared"},
          {"who": "kid2", "t": 0.8, "do": "run", "to": [-1.5, -1.1], "dur": 2.4, "expr": "scared"}]),
   ]},
  {"id": "sc17", "set": "lighthouse_point", "time": "dawn", "beat": "reveal", "ambience": "harbour",
   "cast": {"brand": "bench", "ada": {"at": [-3.05, -3.0], "yaw": 0}},
   "start_expr": {"brand": "peaceful", "ada": "neutral"}, "start_look": {"brand": "ada", "ada": "brand"},
   "shots": [
    shot("sh34", "reveal", ["n27"], cam("two", ["brand", "ada"], 15, "slight_high", "push"),
         [{"who": "brand", "t": 0.2, "expr": "smirk", "look": "ada"}, {"who": "brand", "t": 1.4, "expr": "happy"}]),
    shot("sh35", "reveal", ["n28"], cam("cu", "ada", 15, "eye", "push"),
         [{"who": "ada", "t": 0.0, "look": "brand", "expr": "surprise"}, {"who": "ada", "t": 1.4, "expr": "teary_smile"}]),
   ]},
  # ---------------------------------------------------------------- button: she keeps the light
  {"id": "sc18", "set": "lighthouse_point", "time": "dusk", "beat": "button", "ambience": "harbour",
   "beam": {"at": "lamp", "speed": 40, "length": 40, "radius": 2.6},
   "wardrobe": {"ada": "keeper"},
   "cast": {"ada": {"at": [3.4, -2.0], "yaw": 270}, "kid3": {"at": [-3.0, -1.4], "yaw": 95}},
   "start_expr": {"ada": "calm", "kid3": "smirk"}, "start_look": {"ada": "kid3", "kid3": "ada"},
   "shots": [
    shot("sh36", "button", ["n29"], cam("ws", "ada", 25, "low", "push", relative="body", lens=22),
         [{"who": "ada", "t": 0.0, "do": "hands_behind", "dur": 2.5, "expr": "calm"}]),
    shot("sh37", "button", ["a01"], cam("ms", "ada", 32, "slight_low", "push_fast"),
         [{"who": "ada", "t": 0.0, "do": "point", "at": "kid3.top", "dur": 1.2, "expr": "angry"}], pad=0.3),
    shot("sh38", "button", [], cam("ms", "kid3", 20, "eye", "push"),
         [{"who": "kid3", "t": 0.0, "do": "flinch", "dur": 0.5, "expr": "scared"},
          {"who": "kid3", "t": 0.6, "do": "walk", "to": [-1.2, -1.6], "dur": 1.4, "expr": "determined", "look": "ada"}], dur=1.6),
    shot("sh39", "button", ["n30"], cam("cu", "ada", 15, "eye", "push", key=0.8),
         [{"who": "ada", "t": 0.0, "look": "kid3", "expr": "smirk"}, {"who": "ada", "t": 1.0, "expr": "happy"}], pad=1.4),
   ]},
 ],
}

print(json.dumps(sp, indent=1))
