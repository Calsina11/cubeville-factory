# "Part 1" cuts of the six weekend stories (owner's order 19-dic 08:22): 60-80 s, stop right before the big reveal,
# last line "Part two is on my profile." The base script keeps the full story (its second half becomes part 2).
import json, sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen import S, Ln, save
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..") + "/"
CTA = ("PART 2", "???")      # owner 19-dic 09:30: nothing says "part 1" inside the video or its title; the end asks "Part 2?"

def build(base_name, out, hook, upto, inserts, tail, drop=(), **kw):
    """hook: Ln or None (keep the base hook); upto: last base line kept; inserts: {base index: [Ln, ...]} placed AFTER that line."""
    d = dict(json.load(open(R + base_name))); B = d["lines"]
    L = [hook or copy.deepcopy(B[0])]
    for i in range(1, upto + 1):
        if i not in drop: L.append(copy.deepcopy(B[i]))
        L += inserts.get(i, [])
    L += tail
    d.pop("force_layout", None)
    d.update(lines=L, exact=True, opening="hold", tease=False, layout="full", headline_mode="short", part=1, **kw)
    save(R + out, d)

# ───────────── 1. SEESAW ─────────────
def W(spot, cam, move, who, act, expr, tilt=True, **k):
    return S("seesaw", cam, move, who, act, expr, spot=spot, tilt=tilt, **{"time": "day", **k})
build("seesaw_cake.json", "seesaw_cake_p1.json",
 Ln("Nobody from the mud has ever seen the top of this seesaw. I'm thirty kilos. I'm walking up through the clouds. And they just opened.", "hushed, breathless",
    [W("mid", "medium", "pull", "narrator", "walk", "scared", time="sunset", tag="30", fx=["sweat"]), W("high", "closeup", "shake", "narrator", "stare", "shock", tag="30")], ["NOBODY", "THE CLOUDS"], None, 0.15),
 20, {
  19: [Ln("Dot said, if you see something scary up there, run.", "small, serious",
          [W("plank", "closeup", "push", "dot", "talk", "neutral", prop="book", time="night", with_=[("narrator", "stare", "neutral")])], ["RUN"]),
       Ln("I said, what could be scary? They are just better.", "shrugging",
          [W("plank", "closeup", "push", "narrator", "shrug", "neutral", time="night", tag="30")], ["JUST BETTER"])],
  20: [Ln("Step one hundred. Step one fifty. My legs were shaking.", "panting",
          [W("mid", "low", "crane", "narrator", "walk", "scared", time="sunset", tag="30", fx=["sweat"])], ["ONE FIFTY"], ("STEP", "150")),
       Ln("Then I heard it. Chewing. Very quiet chewing.", "whisper",
          [W("high", "dutch", "push", "narrator", "sneak", "scared", tag="30", fx=["question"])], ["CHEWING"]),
       Ln("The clouds opened. And I saw the High End.", "slow, awed",
          [W("high", "low", "pull", "narrator", "shock", "shock", tag="30")], ["THE HIGH END"]),
       Ln("I counted them. Twice. Because I did not believe the number.", "stunned",
          [W("high", "closeup", "shake", "narrator", "stare", "shock", tag="30", fx=["exclaim"])], ["TWICE"], ("HOW MANY", "???"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [W("high", "closeup", "push", "narrator", "point", "grin", tag="30")], ["PART TWO"], CTA)],
 drop=(1,), headline="NOBODY HAS SEEN THE TOP",
 youtube_title="In This Town, Everybody Lives on a Giant Seesaw… ⚖️",
 description="400 people live on the low end of a giant seesaw, in the mud. Nobody has ever seen the high end. One kid weighs exactly 30 kilos.",
 hashtags=["#seesaw", "#plottwist", "#mystery", "#storytime"],
 first_comment="Part 2? 👇 How many people do YOU think live up there?")

# ───────────── 2. DOUBLE ROAD ─────────────
RD = lambda spot, cam, move, who, act, expr, **k: S("road", cam, move, who, act, expr, spot=spot, **{"time": "day", **k})
build("double_road.json", "double_road_p1.json", None, 19, {
  6: [Ln("Nobody asks what is on square eleven. You don't ask. You save.", "flat, like a law",
         [RD("three", "medium", "push", "narrator", "shrug", "neutral", prop="money", n=4, crowd=5)], ["YOU SAVE"])],
  10: [Ln("They send no letters. No coins. Not even a wave over the wall.", "lower, uneasy",
          [RD("gate", "low", "crane", "narrator", "stare", "neutral", gate="shut", fx=["question"])], ["NO LETTERS", "NO COINS"], ("CAME BACK", "0"))],
  12: [Ln("He already packed. One bag. He says he will send for me.", "quiet",
          [RD("ten", "closeup", "push", "pop", "idle", "happy", prop="bag", time="sunset")], ["ONE BAG"])],
  17: [Ln("I said, maybe square eleven is very smooth. She did not laugh.", "nervous joke",
          [RD("gate", "closeup", "push", "narrator", "shrug", "scared", time="night", gate="shut", with_=[("dot", "stare", "neutral")])], ["VERY SMOOTH"])],
  19: [Ln("The wall was cold. Dot went first. She looked. And she stopped breathing.", "hushed",
          [RD("gatetop", "closeup", "push", "dot", "stare", "shock", time="night")], ["STOPPED BREATHING"]),
       Ln("I said, what is it? Is it square eleven?", "whisper",
          [RD("gate", "low", "crane", "narrator", "cheer", "scared", time="night", gate="shut", lift=3)], ["SQUARE ELEVEN"]),
       Ln("She said, don't look down.", "tiny, deadly",
          [RD("gatetop", "closeup", "static", "dot", "no", "scared", time="night")], ["DON'T"], None, 0.25),
       Ln("I looked down.", "slow, dread",
          [RD("gatetop", "wide", "pull", "narrator", "scared", "scared", time="night"), RD("gatetop", "closeup", "shake", "narrator", "stare", "shock", time="night", fx=["exclaim"])], ["LOOKED DOWN"], ("BEHIND THE GATE", "???"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [RD("gatetop", "closeup", "push", "narrator", "point", "scared", time="night")], ["PART TWO"], CTA)],
 headline="NOBODY COMES BACK",
 youtube_title="In This Town, Every Step Up Doubles Your Pay… 🪜",
 description="Ten stone squares up one hill. Every square pays double. And nobody who walks through the gate after square ten ever comes back. One night, two kids climbed it.",
 hashtags=["#plottwist", "#mystery", "#storytime", "#roblox"],
 first_comment="Part 2? 👇 What is behind the gate?")

# ───────────── 3. SUN ON THE CLOCK HAND ─────────────
def C(spot, cam, move, who, act, expr, sun="feb", lit=False, **k):
    return S("clock", cam, move, who, act, expr, spot=spot, sun=sun, lit=lit, wheat=False, **{"time": "night", **k})
build("sun_hand.json", "sun_hand_p1.json", None, 27, {
  27: [Ln("Small. Slow. Like they had done it ten thousand times.", "whisper",
          [C("gears", "closeup", "push", "narrator", "stare", "scared", state="pale")], ["TEN THOUSAND TIMES"]),
       Ln("I walked closer. The floor creaked. The filing stopped.", "tense, slow",
          [C("gears", "low", "push", "narrator", "sneak", "scared", state="pale", fx=["sweat"])], ["STOPPED"]),
       Ln("He turned around. And I knew that face.", "tiny, dread",
          [C("gears", "closeup", "shake", "narrator", "shock", "shock", state="pale", fx=["exclaim"])], ["THAT FACE"], ("WHO", "???"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [C("gears", "closeup", "push", "narrator", "point", "scared", state="pale")], ["PART TWO"], CTA)],
 headline="SOMEBODY IS STEALING OUR SUN",
 youtube_title="In This Town, Your Birth Month Decides Your Sun… ☀️",
 description="The sun is a lamp on a giant clock hand. Twelve streets, one per month, two hours of light each. February gets twenty minutes. One kid from February jumped on the hand to find out why.",
 hashtags=["#plottwist", "#mystery", "#storytime", "#roblox"],
 first_comment="Part 2? 👇 What month were YOU born? That's your street.")

# ───────────── 4. FOG BRIDGE ─────────────
def Bz(spot, cam, move, who, act, expr, **k):
    return S("bridge", cam, move, who, act, expr, spot=spot, fog=True, **{"time": "day", **k})
build("fog_bridge.json", "fog_bridge_p1.json", None, 20, {
  6: [Ln("One window looks at our town. I never saw the other one.", "lower",
         [Bz("booth", "closeup", "push", "fen", "stare", "smug")], ["THE OTHER ONE"], ("WINDOWS", "2"))],
  8: [Ln("For a kid, two hundred. I asked.", "dry",
         [Bz("booth", "medium", "push", "fen", "no", "smug", with_=[("tam", "stare", "sad")])], ["TWO HUNDRED"])],
  9: [Ln("No letters. No coins. No shouting across. The fog eats everything.", "flat, uneasy",
         [Bz("far", "wide", "pull", "narrator", "stare", "neutral")], ["THE FOG EATS EVERYTHING"], ("CAME BACK", "0"))],
  12: [Ln("He blinks it three times. Every night. Nothing ever blinks back.", "quiet, sad",
          [Bz("gate", "closeup", "push", "tam", "point", "sad", prop="flashlight", time="night")], ["THREE TIMES"], ("BLINKS", "3"))],
  19: [Ln("Then he smiled. He said, enjoy the other side. Everybody does.", "oily, slow",
          [Bz("booth", "closeup", "push", "fen", "talk", "wink", prop="money")], ["EVERYBODY DOES"])],
  20: [Ln("Plank eighty. I heard something. Stones. Somebody carrying stones.", "whisper",
          [Bz("plank", "dutch", "push", "narrator", "sneak", "scared", fx=["question"])], ["STONES"], ("PLANK", "80")),
       Ln("Plank ninety. A light. Blinking. Three times.", "tiny, stunned",
          [Bz("plank", "closeup", "shake", "narrator", "stare", "shock", fx=["exclaim"])], ["THREE TIMES"], ("PLANK", "90"), 0.2),
       Ln("Then the fog opened.", "slow",
          [Bz("other", "closeup", "pull", "narrator", "shock", "shock")], ["OPENED"]),
       Ln("And I saw who was holding it.", "whisper, dread",
          [Bz("plank", "closeup", "shake", "narrator", "stare", "shock")], ["WHO"], ("WHO", "???"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [Bz("plank", "closeup", "push", "narrator", "point", "scared")], ["PART TWO"], CTA)],
 headline="NOBODY CROSSES TWICE",
 youtube_title="In This Town, Nobody Crosses The Bridge Twice… 🌫️",
 description="One hundred planks. One coin per plank. Everybody who saves it crosses into the fog, and nobody ever comes back. Odo and Tam saved for 140 days to find out why.",
 hashtags=["#plottwist", "#mystery", "#storytime", "#roblox"],
 first_comment="Part 2? 👇 What is on the other side?")

# ───────────── 5. TOWER 3 ─────────────
F = lambda lvl, cam, move, who, act, expr, **k: S("floor", cam, move, who, act, expr, level=lvl, **{"time": "indoor", **k})
T = lambda cam, move, who, act, expr, climb=None, **k: S("tower", cam, move, who, act, expr, **({"climb": climb} if climb else {}), **k)
build("tower_hat.json", "tower_hat_p1.json", None, 20, {
  8: [Ln("Every boss did. Eleven bosses. Eleven times.", "flat",
         [F(1, "medium", "push", "gold", "eat", "smug", prop="sushi", n=3)], ["ELEVEN"])],
  13: [Ln("Floor eight got quiet. Bo stopped counting out loud. That is never good.", "low, uneasy",
          [F(8, "medium", "push", "bo", "stare", "angry", with_=[("narrator", "stare", "scared")])], ["NEVER GOOD"]),
       Ln("He just kept sweeping. The same spot. For two days.", "slower",
          [F(8, "closeup", "push", "bo", "huss", "angry", prop="broom", time="night")], ["THE SAME SPOT"], ("DAYS", "2"))],
  15: [Ln("And on his pillow, one grain of rice. From day one.", "hushed",
          [F(8, "closeup", "push", "narrator", "think", "scared", time="night", fx=["question"])], ["ONE GRAIN"])],
  16: [Ln("My arms were burning. One minute. Maybe less.", "panting",
          [T("wide", "shake", "narrator", "cheer", "squeeze", climb=2, fx=["sweat"])], ["ONE MINUTE"])],
  20: [Ln("He looked at me. He was not angry. That was the scary part.", "quiet, cold",
          [F(1, "closeup", "push", "bo", "stare", "calm", prop="broom", time="night")], ["NOT ANGRY"]),
       Ln("Then the broom came down.", "tiny, deadly",
          [F(1, "low", "shake", "bo", "stomp", "squeeze", prop="broom", time="night"), F(1, "closeup", "shake", "narrator", "shock", "scared", time="night", fx=["exclaim"])], ["CAME DOWN"], ("ON WHAT", "???"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [F(1, "closeup", "push", "narrator", "point", "scared", time="night")], ["PART TWO"], CTA)],
 headline="1 MINUTE TO STOP HIM",
 youtube_title="In This Town, Whoever Wears the Hat Is the Boss… 🎩",
 description="Floor 1 earns $2,000 an hour. Floor 8 earns $1. Whoever wears the gold hat is the boss. Tonight a kid from floor 8 is climbing the rope with a broom.",
 hashtags=["#tower", "#plottwist", "#mystery", "#richvspoor", "#storytime"],
 first_comment="Part 2? 👇 What did Bo hit?")

# ───────────── 6. MOUNTAIN 2 ─────────────
H = lambda spot, cam, move, who, act, expr, **k: S("hill", cam, move, who, act, expr, spot=spot, **{"time": "day", **k})
build("hill_brother.json", "hill_brother_p1.json", None, 20, {
  9: [Ln("She watched me go. A post cannot cry. But she tried.", "quiet, sad",
         [H("slope", "closeup", "push", "mompost", "stare", "sad")], ["SHE TRIED"])],
  13: [Ln("Last week he missed the wall. The whole wall.", "dry, deadpan",
          [H("wall", "high", "shake", "bro", "fall", "shock", time="night", fx=["exclaim"])], ["THE WHOLE WALL"])],
  14: [Ln("The whole town came to watch. They brought snacks.", "flat, bitter",
          [H("foot", "medium", "push", None, "eat", "happy", prop="cookie", crowd=8, cact="eat")], ["SNACKS"])],
  17: [Ln("I did not tell Finn. He cannot keep a secret. Or a grip.", "dry",
          [H("wall", "medium", "static", "bro", "shrug", "happy", time="night", with_=[("narrator", "think", "neutral")])], ["A SECRET"])],
  19: [Ln("Badly. Of course.", "deadpan",
          [H("slope", "high", "shake", "bro", "fall", "shock")], ["BADLY"])],
  20: [Ln("Mom's hand. She looked at him. Then at the rocks.", "slow, dread",
          [H("slope", "closeup", "push", "mompost", "stare", "angry")], ["THE ROCKS"]),
       Ln("And I had three seconds.", "tiny, deadly",
          [H("rocks", "closeup", "shake", "narrator", "stare", "scared", fx=["exclaim"])], ["THREE SECONDS"], ("SECONDS", "3"), 0.25)]},
 [Ln("Part two?", "curious, teasing", [H("rocks", "closeup", "push", "narrator", "point", "scared")], ["PART TWO"], CTA)],
 headline="MOM IS WAITING HALFWAY DOWN",
 youtube_title="In This Town, My Brother Jumps Off the Mountain Today… ⛰️",
 description="At eighteen you jump. Hay: a normal life. The red chair: nobility. The rocks: you turn into a stone post. A post only gets out when its own blood hits the rocks. Today my little brother jumps.",
 hashtags=["#plottwist", "#mystery", "#storytime", "#animation"],
 first_comment="Part 2? 👇 What would YOU do in three seconds?")

# ───────────── 20-dic (owner: yesterday's cuts held ~40 % vs 63 % of the tower): the mystery before second 10, the rule after it ─────────────
def reorder(name, keys):
    """keys: line starts, in the new order, for the lines that move right after the hook; the rest keep their order."""
    p = R + name; d = json.load(open(p)); L = d["lines"]
    front = []
    for k in keys:
        hit = [l for l in L[1:] if l["text"].startswith(k)]; assert len(hit) == 1, (name, k, len(hit)); front.append(hit[0])
    d["lines"] = [L[0]] + front + [l for l in L[1:] if l not in front]
    save(p, d)
reorder("fog_bridge_p1.json", ["Everybody who saves it, goes.", "No letters. No coins.", "My friend Tam's dad crossed", "He promised a coin", "Tam still waits", "He blinks it three times"])
reorder("tower_hat_p1.json", ["And last night, Bo was not", "His broom was gone", "And on his pillow"])
reorder("hill_brother_p1.json", ["In this town, on your eighteenth", "The rest is rocks.", "My mom has been a post", "Two years ago, I jumped.", "Because a post only gets out"])
def retext(name, old, new):
    p = R + name; d = json.load(open(p)); hit = [l for l in d["lines"] if l["text"] == old]; assert len(hit) == 1, (name, old)
    hit[0]["text"] = new; save(p, d)
retext("fog_bridge_p1.json", "Everybody who saves it, goes. Nobody ever comes back.", "Everybody who saves one hundred coins, crosses. Nobody ever comes back.")
retext("tower_hat_p1.json", "And last night, Bo was not in his bed.", "Last night, Bo was not in his bed.")
retext("hill_brother_p1.json", "The rest is rocks. Eighty percent. And you turn into a stone post.", "Eighty percent hit the rocks. And turn into a stone post.")
