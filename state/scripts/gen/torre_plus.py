# "Torre+" (19-dic, thread "Subir la retención con vídeos tipo torre"): two new stories in the one-building town, written with what
# the best ladder stories of the niche do (studied 19-dic: 818K, 440K, 210K, 67K): ladder in <15 s with absurd pictures, narrator at the
# bottom by second ~15, a ticking number on screen, a refrain over three tries, and the last line turns the threat towards the narrator.
# Part-1 rules of the owner: frame 0 = the instant before the climax, no "part 1" anywhere, the end asks "Part two?".
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen import S, Ln, save
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..") + "/"
base = json.load(open(R + "tower_ten_days.json"))
CTA = ("PART 2", "???")
def F(lvl, cam, move, who, act, expr, **k):
    t2 = k.pop("tag2", None); d = S("floor", cam, move, who, act, expr, level=lvl, **{"time": "indoor", **k})
    if t2: d["hero"]["tag2"] = t2
    return d
def T(cam, move, who, act, expr, climb=None, **k):
    return S("tower", cam, move, who, act, expr, **({"climb": climb} if climb else {}), **{"time": "night", **k})
def kids(d, n, act="idle", expr="happy", tags=None):      # the neighbours of this town are children
    d["crowd"] = {"count": n, "action": act, "expr": expr, "hats": "none", "size": 0.66}
    if tags: d["crowd"]["tags"] = tags
    return d
NLOOK = base["narrator_look"]

# ───────────── 1. EVERY BIRTHDAY YOU LOSE A FLOOR ─────────────
L = [
 Ln("In ten seconds I turn eight. Nobody in this town has ever turned eight. And something behind my wall just said my name.", "whisper, breathless, scared",
    [F(8, "closeup", "push", "narrator", "scared", "scared", prop="cake", time="night"), F(8, "dutch", "shake", "narrator", "stare", "scared", time="night", fx=["exclaim"])],
    ["TEN SECONDS", "EVER", "MY NAME"], ("TO MIDNIGHT", "0:10"), 0.15),
 Ln("In this town, everybody lives in ONE building. Eight floors.", "deadpan, matter-of-fact",
    [T("low", "crane", "narrator", "point", "neutral", time="day")], ["ONE", "EIGHT"]),
 Ln("You are born on floor one. Two thousand dollars an hour. For napping.", "impressed, dry",
    [kids(F(1, "medium", "push", "pip", "idle", "calm", prop="money", n=5, fx=["money_rain", "zzz"]), 3, "bow", tags=["0", "0", "0"])], ["TWO THOUSAND", "NAPPING"], ("PER HOUR", "2,000")),
 Ln("But every birthday, you move down one floor.", "flat, like a law",
    [kids(F(2, "low", "push", "one", "wave", "happy"), 2, tags=["1", "1"]), kids(F(3, "high", "push", "two", "shrug", "neutral"), 2, tags=["2", "2"])], ["EVERY BIRTHDAY", "DOWN"]),
 Ln("At three you get fifty. At five, ten. At six, five dollars and a mattress.", "fast, listing, slowing down",
    [kids(F(4, "medium", "right", "lu", "wave", "happy"), 2, tags=["3", "3"]), kids(F(7, "high", "push", "six", "facepalm", "sad"), 2, "idle", "sad", tags=["6", "6"])], ["FIFTY", "MATTRESS"], ("PER HOUR", "5")),
 Ln("I'm seven. Floor eight. One dollar. I turn the crank of the food lift.", "tired, flat",
    [F(8, "wide", "right", "narrator", "huss", "squeeze", fx=["sweat"]), F(8, "closeup", "push", "narrator", "stare", "sad")], ["SEVEN", "ONE DOLLAR"], ("PER HOUR", "1")),
 Ln("There are no grown-ups here. Nobody asks why.", "low, a strange detail",
    [kids(F(8, "dutch", "push", "narrator", "think", "neutral", fx=["question"]), 3, "shrug", "sad", tags=["7", "7", "7"])], ["NO GROWN-UPS"]),
 Ln("And there is no floor nine.", "quiet, uneasy",
    [T("low", "push", "narrator", "stare", "scared")], ["NO FLOOR NINE"], None, 0.15),
 Ln("Last year my friend Mo turned eight. In the morning, his mattress was empty.", "sad, remembering",
    [F(8, "medium", "push", "mo", "wave", "happy", prop="cake", time="night"), F(8, "high", "pull", "narrator", "stare", "sad")], ["MO", "EMPTY"]),
 Ln("Just his cake. One bite gone.", "hushed",
    [F(8, "closeup", "push", "narrator", "think", "scared", prop="cake")], ["ONE BITE"]),
 Ln("The year before, Pim. Before that, Ada. Just the cake.", "flat, counting",
    [F(8, "high", "push", "narrator", "point", "sad", prop="cake", n=3)], ["JUST THE CAKE"], ("KIDS GONE", "41")),
 Ln("Tonight is my turn. So I tried everything.", "decided, quick",
    [F(8, "closeup", "static", "narrator", "stare", "scared", time="night")], ["MY TURN"], ("TO MIDNIGHT", "6 H"), 0.1),
 Ln("I climbed the rope. Floor seven pushed me off. They said, your floor is DOWN.", "fast, breathless",
    [T("medium", "crane", "narrator", "cheer", "squeeze", climb=7, fx=["sweat"]), T("low", "shake", "narrator", "fall", "shock", climb=7)], ["PUSHED", "DOWN"], ("TO MIDNIGHT", "4 H")),
 Ln("I hid in the food lift. It only goes down to eight. And eight is me.", "dry, defeated",
    [F(8, "medium", "push", "narrator", "facepalm", "sad", time="night")], ["EIGHT IS ME"], ("TO MIDNIGHT", "2 H")),
 Ln("So I wrote to my little sister. She is three. She sent down a drawing.", "soft, curious",
    [F(4, "closeup", "push", "lu", "wave", "happy"), F(8, "medium", "push", "narrator", "think", "neutral", prop="letter", time="night")], ["A DRAWING"]),
 Ln("A very tall person. Holding her hand.", "slow, cold",
    [F(8, "closeup", "push", "narrator", "stare", "shock", prop="letter", time="night", fx=["question"])], ["VERY TALL"], None, 0.2),
 Ln("Nobody here is tall.", "whisper",
    [F(8, "dutch", "static", "narrator", "stare", "scared", time="night")], ["TALL"]),
 Ln("Every night, something taps on my wall. Tonight it stopped.", "whispering a secret",
    [F(8, "low", "push", "narrator", "sneak", "scared", time="night", fx=["exclaim"])], ["TAPS", "STOPPED"], ("TO MIDNIGHT", "1 MIN")),
 Ln("I lit my candle. I didn't wish for sushi. I wished for nine.", "small, brave",
    [F(8, "closeup", "push", "narrator", "stare", "sad", prop="cake", time="night")], ["NINE"], ("TO MIDNIGHT", "0:10")),
 Ln("Three. Two. One.", "counting, tiny",
    [F(8, "closeup", "shake", "narrator", "scared", "scared", prop="cake", time="night")], ["ONE"], ("TO MIDNIGHT", "0:01"), 0.2),
 Ln("The seven over my head turned into an eight.", "slow, stunned",
    [F(8, "low", "push", "narrator", "shock", "shock", time="night", tag2="8", fx=["sparkles"])], ["EIGHT"]),
 Ln("And the wall opened.", "flat, dread",
    [F(8, "dutch", "shake", "narrator", "scared", "shock", time="night", fx=["exclaim"])], ["OPENED"], None, 0.25),
 Ln("A hand came out. A very big hand.", "whisper",
    [F(8, "closeup", "push", "narrator", "stare", "shock", time="night")], ["VERY BIG"]),
 Ln("And a voice I had never heard said, happy birthday, son.", "slow, cold, then warm",
    [F(8, "closeup", "shake", "narrator", "shock", "scared", time="night", fx=["exclaim"])], ["SON"], ("WHO", "???"), 0.3),
 Ln("Part two?", "curious, teasing", [F(8, "closeup", "push", "narrator", "point", "scared", time="night")], ["PART TWO"], CTA),
]
kid = lambda floor, tag, shirt, hair, skin="#F6C27E", hat=None: {"kind": "kid", "floor": floor, "tag": tag, "look": {"skin": skin, "shirt": shirt, "pants": "#4A4A58", "hat_style": hat or "hair", "hat": "#FFC93B", "hair": hair}}
cast = {
 "narrator": {"kind": "kid", "floor": 8, "tag": "7", "look": {}},
 "pip": {"kind": "baby", "floor": 1, "tag": "0", "look": {"skin": "#F6C27E", "shirt": "#FFFFFF", "pants": "#F2E6C4", "hat_style": "hair", "hair": "#E8C36A"}},
 "one": kid(2, "1", "#B79AE8", "#5A3A1E", hat="tophat"), "two": kid(3, "2", "#3A6FE8", "#2B1B12", "#C68642"),
 "lu": kid(4, "3", "#F4A7C0", "#B5541E", "#B87A4B"), "six": kid(7, "6", "#8C857A", "#2B1B12", "#E8B48A"),
 "mo": kid(8, "7", "#7A7468", "#3A2A1A", "#C68642"),
}
d = dict(base)
d.update(lines=L, cast=cast, narrator_look=NLOOK, exact=True, opening="hold", tease=False, layout="full", structure="mystery", mood="tense", part=1,
         rule="the whole town is one building; you are born rich on floor one and every birthday you move down one floor; there is no floor nine and nobody has ever turned eight",
         names=["Mo", "Pim", "Ada"], headline="NOBODY HERE TURNS 8", headline_mode="short",
         youtube_title="In This Town, Every Birthday You Lose a Floor… 🎂",
         description="You are born on floor 1 with $2,000 an hour. Every birthday you move down one floor. There are eight floors, no grown-ups, and nobody has ever turned eight. Tonight one kid does.",
         hashtags=["#tower", "#birthday", "#plottwist", "#mystery", "#storytime", "#roblox"],
         first_comment="Part 2? 👇 Who is behind the wall?", share_line="Send this to the friend whose birthday is next 🎂",
         tags=["in this town", "plot twist", "tower", "mystery", "birthday", "animated story"])
save(R + "tower_birthday_p1.json", d)

# ───────────── 2. DRAW NIGHT ─────────────
P = lambda cam, move, who, act, expr, **k: T(cam, move, who, act, expr, **k)      # the square at the foot of the tower, at night
L = [
 Ln("This paper decides the rest of my life. The whole building is watching me open it. And Mr. Gold just stopped smiling.", "hushed, breathless",
    [P("closeup", "push", "narrator", "phone", "scared", prop="letter", crowd=8, cact="stare", fx=["sweat"]), P("low", "push", "gold", "stare", "angry", crowd=4, cact="stare")],
    ["THIS PAPER", "STOPPED SMILING"], ("MY NEW FLOOR", "???"), 0.15),
 Ln("In this town, everybody lives in ONE building. Your floor decides your pay.", "deadpan, matter-of-fact",
    [T("low", "crane", "narrator", "point", "neutral", time="day")], ["ONE", "PAY"]),
 Ln("Floor one gets two thousand an hour. And a pool. Indoors.", "impressed, a little bitter",
    [F(1, "medium", "push", "gold", "laugh", "smug", prop="money", n=5, fx=["money_rain"], crowd=3, cact="bow")], ["TWO THOUSAND", "POOL"], ("PER HOUR", "2,000")),
 Ln("Floor four gets fifty. Floor eight gets one dollar and half a potato. That's me.", "fast, then flat",
    [F(4, "medium", "right", None, "wave", "happy", crowd=2), F(8, "closeup", "push", "narrator", "eat", "sad", prop="potato")], ["FIFTY", "ONE DOLLAR"], ("PER HOUR", "1")),
 Ln("But once a year, there is draw night.", "lower, a secret",
    [P("low", "crane", "narrator", "stare", "neutral", crowd=8, cact="cheer")], ["DRAW NIGHT"]),
 Ln("Eight papers in a gold hat. The number you pull is your new floor.", "clear, like a rule",
    [P("medium", "push", "gold", "point", "smug", prop="letter", n=3, crowd=5, cact="stare")], ["EIGHT PAPERS", "NEW FLOOR"]),
 Ln("Mr. Gold has pulled a one. Thirty years in a row.", "dry, suspicious",
    [F(1, "low", "orbit", "gold", "spin", "smug", fx=["sparkles"])], ["THIRTY YEARS"], ("ONES IN A ROW", "30")),
 Ln("Lucky man. That's what everybody says. Out loud.", "deadpan",
    [P("closeup", "push", "narrator", "shrug", "neutral", crowd=6, cact="clap")], ["LUCKY", "OUT LOUD"]),
 Ln("My Nan has pulled an eight. Sixty times.", "sad, flat",
    [F(8, "closeup", "push", "nan", "stare", "sad")], ["SIXTY"], ("EIGHTS IN A ROW", "60")),
 Ln("Tonight, little Bo went first.", "tense",
    [P("medium", "push", "bo", "think", "scared", prop="letter", crowd=6, cact="stare")], ["BO"]),
 Ln("Eight.", "flat", [P("closeup", "shake", "bo", "cry", "sad", prop="letter")], ["EIGHT"], ("BO", "8"), 0.1),
 Ln("Then Nan. Eight.", "flat, tired",
    [P("closeup", "push", "nan", "shrug", "sad", prop="letter")], ["EIGHT"], ("NAN", "8"), 0.1),
 Ln("The baker from floor five. Eight. He fell over.", "quick, dry",
    [P("medium", "shake", "baker", "fall", "shock", crowd=5, cact="shock")], ["EIGHT"], ("BAKER", "8")),
 Ln("That's when I counted. Three eights. In one hat.", "slow, working it out",
    [P("dutch", "push", "narrator", "think", "neutral", fx=["question"])], ["THREE EIGHTS", "ONE HAT"], ("EIGHTS IN THE HAT", "3 ?")),
 Ln("Then it was me.", "small", [P("low", "push", "narrator", "walk", "scared", crowd=8, cact="stare")], ["ME"], None, 0.15),
 Ln("My hand was shaking. I pulled one paper. Folded twice.", "hushed",
    [P("closeup", "push", "narrator", "stare", "scared", prop="letter", fx=["sweat"])], ["FOLDED TWICE"]),
 Ln("Mr. Gold was smiling. He always smiles on draw night.", "low, uneasy",
    [P("low", "push", "gold", "stare", "smug")], ["ALWAYS SMILES"]),
 Ln("I opened it.", "tiny", [P("closeup", "static", "narrator", "phone", "scared", prop="letter")], ["OPENED"], ("MY NEW FLOOR", "???"), 0.3),
 Ln("One.", "stunned, flat",
    [P("closeup", "shake", "narrator", "shock", "shock", prop="letter", fx=["exclaim"])], ["ONE"], ("MY NEW FLOOR", "1"), 0.15),
 Ln("Nobody cheered. Nobody moved. Everybody looked at Mr. Gold.", "slow, quiet",
    [P("wide", "pull", "narrator", "stare", "shock", crowd=10, cact="shock"), P("closeup", "push", "gold", "stare", "angry")], ["NOBODY", "MR. GOLD"]),
 Ln("He put his hand in the hat. One paper left.", "tense, slow",
    [P("medium", "push", "gold", "think", "angry", prop="letter", crowd=5, cact="stare")], ["ONE PAPER LEFT"]),
 Ln("Eight.", "cold", [P("low", "shake", "gold", "shock", "shock", prop="letter", fx=["exclaim"])], ["EIGHT"], ("MR. GOLD", "8"), 0.2),
 Ln("That night I slept on floor one. On a sofa bigger than my room.", "amazed, soft",
    [F(1, "medium", "push", "narrator", "idle", "calm", time="night", fx=["zzz"])], ["FLOOR ONE"], ("PER HOUR", "2,000")),
 Ln("At midnight, a note slid under my door.", "whisper",
    [F(1, "high", "push", "narrator", "think", "neutral", prop="letter", time="night", fx=["question"])], ["A NOTE"]),
 Ln("It said, the hat never had a one in it. I gave you mine.", "reading, slow",
    [F(1, "closeup", "push", "narrator", "stare", "shock", prop="letter", time="night")], ["NEVER", "MINE"]),
 Ln("Now lock the food lift.", "cold, urgent",
    [F(1, "dutch", "static", "narrator", "stare", "scared", prop="letter", time="night")], ["LOCK"], None, 0.25),
 Ln("And the food lift bell rang. It was coming up. From floor eight.", "whisper, dread",
    [F(1, "low", "shake", "narrator", "scared", "scared", time="night", fx=["exclaim"]), F(8, "low", "push", "gold", "huss", "angry", time="night", fx=["sweat"])], ["COMING UP", "FLOOR EIGHT"], ("WHO IS IN IT", "???"), 0.3),
 Ln("Part two?", "curious, teasing", [F(1, "closeup", "push", "narrator", "point", "scared", time="night")], ["PART TWO"], CTA),
]
cast = dict(base["cast"])
cast["baker"] = {"kind": "person", "floor": 5, "look": {"skin": "#E9B07A", "shirt": "#FFFFFF", "pants": "#3A3A48", "hat": "#FFFFFF", "hat_style": "chef", "hair": "#5A3A1E"}}
d = dict(base)
d.update(lines=L, cast=cast, narrator_look=NLOOK, exact=True, opening="hold", tease=False, layout="full", structure="mystery", mood="tense", part=1,
         rule="the whole town is one building and your floor decides your pay; once a year everybody pulls a number from a gold hat and that is their new floor; the boss has pulled a one thirty years in a row",
         names=["Mr. Gold", "Nan", "Bo"], headline="1 PAPER. 8 FLOORS.", headline_mode="short",
         youtube_title="In This Town, One Paper Decides Your Floor… 🎩",
         description="Floor 1 earns $2,000 an hour. Floor 8 earns $1. Once a year everybody pulls a number from a gold hat. Mr. Gold has pulled a one for thirty years. Tonight a kid from floor 8 pulls his paper.",
         hashtags=["#tower", "#plottwist", "#mystery", "#richvspoor", "#storytime", "#roblox"],
         first_comment="Part 2? 👇 Who gave him the one?", share_line="Send this to the luckiest friend you have 🎩",
         tags=["rich vs poor", "plot twist", "tower", "mystery", "in this town", "animated story"])
save(R + "tower_draw_p1.json", d)
