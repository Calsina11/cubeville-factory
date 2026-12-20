"""Write 'In this town...' stories with Gemini, as JSON the engine understands.

python pipeline/story.py N OUT_DIR          (needs GEMINI_API_KEY)
"""
import zlib, os, sys, json, random, re, time, datetime, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, "state", "history.json")
try: CONFIG_ = json.load(open(os.path.join(ROOT, "config.json")))
except Exception: CONFIG_ = {}
API = "https://generativelanguage.googleapis.com/v1beta"
PREFERRED = ["gemini-4-hydrogen", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3-flash", "gemini-2.5-flash"]

SETS = ["street", "bleachers", "classroom", "bedroom", "park", "gym", "stage", "shop",
        "kitchen", "supermarket", "beach", "snow", "bus", "pool", "office", "city", "cafe", "tower", "floor", "hospital", "hill", "bridge", "clock", "seesaw", "road", "sky"]
MIN_WORDS, MAX_WORDS = 262, 345      # ~64 s .. ~84 s: measured 0.243 s per word (ci 49657664809: 334 words = 81.2 s) at ~4.1 words/s (tight pauses since 15-dic)
MIN_LINES = 18      # below this the narration is ~30-40 s: retry once with a length order
INDOOR_SETS = ("classroom", "bedroom", "gym", "shop", "kitchen", "supermarket", "bus", "office", "cafe", "floor", "hospital")
SEAT_SETS = ("classroom", "bedroom", "bus", "office", "cafe")
TIMES = ["day", "sunset", "night", "indoor"]
ACTIONS = ["idle", "talk", "walk", "run", "jump", "cheer", "dance", "huss", "lift", "point", "clap", "shrug", "facepalm",
           "shock", "sit", "study", "sleep", "fall", "spin", "wave", "stare", "laugh", "phone",
           "nod", "no", "think", "cry", "scared", "bow", "eat", "drink", "stomp", "pushup", "sneak", "swim", "dig", "throw", "float", "flail"]
EXPRS = ["laugh", "happy", "grin", "shock", "sad", "angry", "squeeze", "calm", "neutral", "smug", "cry", "scared", "wink"]
CAMS = ["closeup", "medium", "full", "wide", "low", "crowd", "ots", "top", "profile", "high", "dutch"]
HATS = ("hair", "cap", "beanie", "party", "none", "tophat", "veil", "chef")
CHAR_KINDS = ("person", "kid", "elder", "robot", "baby")
MOVES = ["push", "pull", "left", "right", "orbit", "shake", "static", "crane"]
PROPS = ["phone", "book", "trophy", "pizza", "coffee", "money", "gift", "ball", "burger", "crown", "sunglasses", "headphones",
         "balloon", "icecream", "microphone", "sign", "bag", "controller", "flower", "umbrella", "flashlight", "broom",
         "rock", "cat", "dog", "cake", "letter", "box", "candycane", "basket", "fish", "sardine", "bigfish", "shark", "rod",
         "potato", "apple", "cookie", "bread", "sushi", "file", "chalk", "shovel", "pebble", "snowball"]
FX = ["confetti", "money_rain", "snow", "zzz", "hearts", "sweat", "rain", "exclaim", "question", "sparkles", "music", "anger", "giant"]
USED_NAMES = []
# Story skeletons, rotated per story: one fixed template for every video reads as "templated storylines" (YouTube
# inauthentic-content policy, Jul-2026) and the 'huss' sound is fading (Virlo, 13-dic-2026). See knowledge/library.
STRUCTURES = {
    "underdog": """1. Rule: "In this town, everybody <does X>." then "Everybody... except me." (hook in the FIRST line)
2. Proof: exactly 3 examples of named locals living the rule, one line each; the third is the most absurd.
3. The narrator's problem with a concrete number ("Twelve years. Zero ...").
4. The plan + a grind montage with a 3-beat chant line invented for this story from its own verb (e.g. "Whisk. Whisk. Whisk."; never "Huss" - that sound is past its peak).
5. The big day (an event, contest or moment everyone watches).
6. The win: short line with a number, then a silent beat ("silence": true on that line).
7. A callback line to an earlier joke.
8. Final twist where the whole town flips (last line 2-9 words, deadpan).""",
    "loop": """1. Rule in the FIRST line: "In this town, everybody <does X>." then "Everybody... except me."
2. Proof: exactly 3 examples, named locals, the third one absurd.
3. Why the narrator is different, with one concrete number.
4. Escalation: the rule gets stricter, 3-4 lines, each bigger than the last.
5. The narrator is forced to try it once; it goes wrong in a specific, visual way (silent beat line, "silence": true).
6. Twist: the town realises the narrator was right OR the narrator secretly loves it.
7. LAST line: echo the first line almost word for word but flipped, so the video loops seamlessly back to the start. It is the very last item of "lines": nothing after it (no extra punchline, no silent beat).""",
    "mystery": """1. Rule in the FIRST line, stated as a creepy-funny fact: "In this town, nobody <does X>." / "everybody <does X>... at 3 a.m."
2. Everybody follows it without explaining why: 3 named locals, the third absurd.
3. The narrator is the only one who asks why; one concrete number (days, attempts, clues).
4. Investigation: 4-5 short lines, sneaking, clues, a close call (silent beat line, "silence": true).
5. Reveal of the real reason: harmless and absurd.
6. Final twist (2-9 words) that recasts the narrator.""",
    "heartfelt": """1. Rule in the FIRST line: "In this town, everybody gets <a thing> on their birthday / every year." then "Everybody... except me."
2. Proof: 3 named locals enjoying it, the third absurd and funny.
3. The narrator's quiet sadness with a concrete number ("Eleven birthdays. Zero ...").
4. The narrator decides to give it to somebody else instead (a small kind plan, 3-4 lines, still funny).
5. The moment: silent beat ("silence": true), the town notices.
6. Warm twist: the whole town does it for the narrator (or a funny reversal of who needed it); last line 2-9 words, still deadpan.""",
    "absurd": """Absurd comedy: ONE simple silly rule that anyone understands in two seconds, and a town that takes it completely seriously.
The fun comes from LOGIC: every joke is a believable consequence of that one rule, not random craziness.
1. FIRST line: the rule, short and clear, e.g. "In this town, everybody walks backwards on Tuesdays." /
   "In this town, you must high-five every tree." then "Everybody... except me."
2. Proof: 3 named locals living with the rule, ONE short line each (max 10 words). Each a bit sillier than the last,
   but always something you can picture and that follows from the rule.
3. Official seriousness: the mayor, a sign or a fine treats the rule as normal (1-2 lines, deadpan).
4. The narrator breaks the rule or fails at it in one clear, visual way; the town overreacts.
5. Consequences: 3-4 very short lines, each a new logical result of what just happened, building up.
6. Silent beat ("silence": true), then a simple, silly resolution that makes sense inside the rule.
7. Last line 2-9 words, deadpan: a small new rule or an echo of the first line.
RESTRAINT: at most ONE big exaggerated number in the whole story (the peak moment, with a "badge"); every other number is
small and believable. No piles of millions. One idea per line. Never explain the joke.""",
    "levels": """Power-scaling format (trending): everybody in town has a visible LEVEL of {level_topic}, shown on screen as a game badge.
1. FIRST line states the rule: "In this town, everybody has a {level_topic} level." then "Everybody... except me." or "Mine is zero."
2. Ranking montage, 4-6 named locals, ONE line each, every number MUCH bigger than the last and absurdly exaggerated,
   e.g. "My little brother? Two hundred X." / "The mailman? Fifteen thousand." / "The mayor? Ten million." / "Grandma? Nobody knows. The scanner exploded."
   Each of these lines MUST have a "badge" (see below) with the number in digits.
3. The narrator's own level, tiny and humiliating (badge "1" or "0.5" or "-3"), the town laughs.
4. Grind / glow-up: 4-6 very short lines, each one makes the narrator's number jump (badges growing: 10, 500, 90K...), funny specific methods.
5. The big test: the whole town watches the scanner (silent beat line, "silence": true, badge value "???").
6. Reveal: the narrator's number is the biggest ever (badge matching the spoken number, or "INFINITY" / "ERROR"), crowd shock, confetti/sparkles.
7. Final twist, last line 2-9 words, deadpan (e.g. the scanner was upside down, or now everybody wants to be level zero).""",
    "world": """The 12-part 'one law' story (the shape shared by block-world shorts with 3.5-26 M views; see knowledge/library/reference_world_story.md).
Keep ALL parts, each one short. Design part 9 (the reframe) FIRST, then plant its clues in parts 3, 4 and 6.
The narrator may be a NEWCOMER ("We moved in on Sunday and nobody told us the rule") - breaking the rule by accident is the fastest way into the story.
Between the rule and the reveal keep a thread of unease: 2-3 small eerie signs (something warm, a far rumble, a thing that moves at night) that the reveal explains.
Let one or two other characters SPEAK a short line of their own (the mayor's order, the creature's first words) - write it as normal dialogue inside the line.
1. Premise, ONE sentence with a picture in it: the law of this town, ideally with a trigger in time ("when you turn ten", "every first snow").
2. How it works: start with "You see," then 2-3 tiny concrete funny examples of named locals, in parallel sentences ("Bram's ... so he ... / Pip's ... so she ...").
3. The one rule or limit, short enough to fit on a sign ("And there's only one rule."), or a plain "Nobody knows why."
4. The odd detail nobody explains ("But here's the weird part."): the seed of the twist.
5. The narrator got the WORST version: three small specifics, one of which is exactly the tool the ending needs.
6. The cost: a mocking nickname ("Now everyone calls me <X>.") + what a parent or grandparent always says (one plain line, not understood yet).
7. The turn, one short sentence ("Then came ...", "Until ..."). From here: past tense.
8. Everyone else fails: the strong ones try one after another (three tries), each fails for a stated reason, in fragments ("It failed.").
9. The reframe: the narrator understands what the law REALLY meant - the thing everybody mocked is the tool. It re-explains the premise, it never adds new magic.
10. The act: short physical beats, a first try that falls short, then harder; one sound word as its own sentence ("Crack!") or a triple ("Up, up, up."); then a silent crowd ("silence": true).
11. Nobody is punished: the one who mocked is helped and becomes a friend.
(Never use these worlds, they belong to other channels: fire/water kingdoms, a sea that pulls back, an undersea kingdom behind a line, a stone giving
animal powers, ghost pets, zombies and a radio tower, powers from stars, a headless horseman, keys that open one door. Never the names Nell, Bram, Pip, Mia, Kai, Leo, Rex.)
12. Coda in present tense ("Now ..."), 2 lines: the new normal, and a callback joke of 4-12 words that turns an early detail upside down.""",
}
# What the "levels" structure measures. Exaggerated numbers + power scaling = high retention (Dec-2026 trend).
LEVEL_TOPICS = ["sword", "aura", "rizz", "handsome (looksmaxxing)", "mogging", "experience (XP)", "nonchalant", "drip", "luck", "speed",
                "IQ", "cooking", "gaming", "strength", "sleep", "chill", "main character energy", "dance", "kindness", "loud",
                "homework", "patience", "spicy food", "fame", "lazy", "snack", "football", "singing", "flex", "villain"]
THEMES = ["school", "sleep", "food", "phones and screens", "sports", "money", "weather", "holidays and Christmas", "pets",
          "music and dancing", "video games", "family", "first jobs", "gym and fitness", "manners and politeness", "birthdays",
          "shopping", "homework", "talent shows", "time and clocks", "gravity and physics", "colors", "voices and sounds",
          "friendship", "winter and snow", "summer", "fame", "rules and laws", "breakfast", "transport",
          "money: you get paid one coin every time something silly happens to you", "money: everything in town costs exactly one coin, even houses",
          "money: the richest person in town got rich in the dumbest way", "money: pocket money, allowance and piggy banks",
          "money: the town pays you for doing nothing, except the narrator", "money: prices change every minute",
          "a mysterious town secret (spooky but family friendly)", "a strange town tradition nobody explains"]

PROMPT = """You write viral YouTube Shorts in the "In this town" format: a deadpan kid narrator describes a town with one absurd rule, and how HE is the exception.
Write ONE new story, theme hint: "{theme}".{brief} Audience: English-speaking teens/young adults. Family-friendly: no violence, romance, real people, real brands, politics, religion, drugs or the word "Roblox".

STRUCTURE "{structure_name}" (follow it, about 32-40 short lines, 285-330 words total, 66-80 seconds narrated FAST with no dead air (GOLDEN RULE: never under 270 words, never over 345)):
{structure}
HOOK: the first line must make people stop scrolling within 2 seconds: state the absurd rule immediately, no intro.
The rule must be VISIBLE in line 1's shot: its set, action, props and "with" characters SHOW people doing the thing (rule "everybody
walks backwards" -> townspeople walking, not the hero standing still). Prefer rules about something people DO or HAVE (seen) over
rules about something that never happens or nobody does (an absence cannot be shown: those openings were skipped far more).
RULE TEST before writing: the rule fits in under 10 words, can be shown in one shot, and suggests at least 5 different everyday
situations it would change (school, food, shopping, sleep, sports...). If you cannot list 5 in your head, pick a better rule.
NEVER BORING: every single line adds something new (a number, a reveal, a reaction, a joke, a new place). No two calm lines in a row,
no filler, no explanations. Escalate: each example bigger and crazier than the last. Big exaggerated numbers are good.
SLANG: you may use 1-2 current internet words naturally if they fit (e.g. larping, nonchalant, chalant, aura, aura farming, clanker, delulu, locked in, cooked), never forced.
Never "mogging" or "-maxxing" (2026 words of the year, but tied to looksmaxxing / manosphere culture: wrong for a family channel).
BADGES: optional on-screen game badge for a line that reveals someone's level, score or count (shown big above the character with a
count-up and a ding). Use it whenever a number about a person is said; in the "text" the number stays written as words, and the badge value must be
EXACTLY that same number in digits (text "two million" -> "2,000,000"; "nine hundred ninety-nine trillion" -> "999T").
Style: very short sentences, present or past tense, punchlines of 1-3 words, numbers written as words, no emojis inside "text".
VISUAL TRUTH (the owner's rule, it applies to EVERY story): whatever the line says must be literally visible and countable.
- A number of things somebody holds (2-6): set "prop_count" to that number ("three burgers" -> prop "burger", prop_count 3). Never say a number the picture cannot show.
- A state of a person must be seen on the body: "state": "thin" (starving: narrow body, pale face, sunken cheeks, patched rags), "poor" (faded, patched clothes),
  "rich" (top hat, suit, gold chain), "fancy" (tie and a neat shirt). Use it on the hero and inside "with" entries. A cast member may carry "state" too and keeps it in every shot.
  More states the engine can show: "wet" (soaked, shiny, dripping), "dirty" (mud on face and clothes), "cold" (beanie, scarf, snow on shoulders),
  "hurt" (head bandage, plaster), "sleepy" (pyjamas and nightcap); jobs: "chef", "doctor", "police", "firefighter", "teacher" (cardigan, glasses, ID lanyard), "lifeguard" (red vest with white cross, whistle), "astronaut" (white suit, helmet, life-support pack) (full uniform).
  If a line says somebody is soaked / muddy / freezing / bandaged / a chef / a doctor / a cop / a firefighter / a teacher / a lifeguard / an astronaut, that shot MUST carry that "state".
- In tower stories give every cast member "floor": 1-8 (the narrator too); people automatically look as rich or as poor as their floor, and the neighbours in a
  "floor" shot too. A line about a floor shows SOMEBODY WHO LIVES THERE (hero.who = that neighbour, or leave "who" null), not the narrator, unless the narrator is there.
- A number that FLOATS over people's heads (their worth, score, level, days left, likes...): give a cast member "tag": "500,000" (digits, commas, ?, $, + or -;
  max 13 characters) and it hangs over that person in every shot; a hero / "with" entry may override it for one shot (the number changes!). For a town where
  EVERYBODY has one, set "crowd_tags": "random" at the top level (or "tags": ["5,000", "80,000"] inside one shot's crowd). "???" = an unknown number.
RHYTHM (measured on shorts with 3.5-26 M views): half of the sentences have 5-7 words, at least a quarter have 4 words or fewer, and only ONE
may be long (up to 20 words). Build with parallel pairs or triples ("A does this. B does that."), start some sentences with And / But / Then,
use round big numbers and repeat them, everyday words a seven-year-old knows, no adverb piles, no abstract nouns, no moral said out loud.
BUT / SO TEST (Parker-Stone 'South Park test', Clip.co 1 B views): between two beats the link must be BUT (a problem) or SO (a consequence),
never 'and then'. If you can read two consecutive beats with 'and then', merge or replace one with a complication.
REACTION BEAT: right after the biggest reveal, give ONE short line (1-4 words) whose shot is a closeup of a face reacting (expr shock, smug or
cry), so the reveal lands before the next escalation (animated relationship shorts with 386 K likes hold 2-3 s on the reaction).
The narrator states impossible things as plain facts and undercuts them with something small and domestic. Every odd detail of the first
third must come back in the last third - if a detail does not come back, cut it. The last line should make the viewer smile, not gasp.
CALLBACK: plant ONE concrete, visible thing early (an object, a name or a number in lines 2-5) and bring it back in one of the
last 3 lines with a new meaning; viewers love the payoff and it rewards watching to the end.
LAST LINE: a concrete physical image or a number, never a moral or an explanation (tone examples from other stories, do not copy: "My calves have calves." / "Forty chicken breasts. Meal prepped.").

Already used rules (do NOT repeat or closely resemble): {used}
NAMES: invent fresh, varied first names for the locals in every story (mix of cultures, some funny). Do NOT use any of these already used names: {names}

VISUALS: every line has 1-2 "shots". Use ONLY these values:
- set: {sets}
  time: {times}  (outdoor sets street/bleachers/park/stage/beach/snow/pool/city: day, sunset or night; indoor sets: "indoor" = daytime, or "sunset" / "night")
  Use MANY different sets in one story (5-8), pick the place that fits each line (kitchen for food, bus for commuting, office for jobs, cafe for coffee/breakfast/dates/gossip/waiting, hospital for births/babies/doctors/getting hurt (bed, heart monitor, cots with newborns), pool/beach for summer, snow for winter and Christmas, supermarket for shopping...).
- hero.action / crowd.action: {actions}
  (sit/study only in classroom, bedroom, bus, office or cafe; sleep only in bedroom or hospital; lift and pushup fit the gym; swim only in pool; walk/run/sneak move the character through the set)
- hero.action2 (optional): a second action for the second half of the same shot, e.g. action "idle" then action2 "shock", or "think" then "cheer"
- hero.expr / crowd.expr: {exprs}
- camera: {cams}   move: {moves}
- hero.prop / crowd.prop (optional): {props}
  Size comparisons are a great gag: props "sardine" (tiny fish), "fish", "bigfish" (as big as a kid) and "shark" (a monster) are the same animal at four
  sizes - show the small one and the huge one in consecutive shots, and use action "cheer" when someone lifts bigfish/shark. "rod" is a fishing rod.
  fx "giant" (outdoor sets only, camera wide or low): a GIANT person looks down at the town through a glass wall behind the skyline - the town turns out to
  be inside a terrarium/snow globe/toy box. Use it only for that kind of reveal, with move "shake" and a scared or shocked crowd.
  If the story is about an object or a pet (pet rock, letter to Santa, gift basket, cake, cat...), the hero HOLDS the matching prop in every
  shot where it is mentioned, so viewers SEE it. Never build a story around an object that is not in this list or in the sets.
- fx (optional list): {fx}
- crowd.count 0-14 (0 = hero alone), crowd.hats: "party" | "random" | "none"
  "tower" = the outside of a town that is ONE giant building with 8 numbered floors (floor 1 at the top). "floor" = inside one of those floors: add
  "level": 1-8 to the shot (1 = penthouse with marble, gold, an indoor pool and a ball pit; each floor down is poorer; 8 = bare concrete, one mattress,
  one weak bulb, no window). The floor number is painted on the wall. Only use these two sets for stories about the tower.
  "city" = the whole town's main square with the town hall (good for the mayor, town announcements, big reveals).
SHOW WHAT THE LINE SAYS (most important visual rule): whoever and whatever a line mentions must be ON SCREEN in that line's shot, in a
place that fits. If the line is "the mayor sends his robot to marry his wife", the shot shows the mayor, the robot and the wife, not the
mayor alone. Never show a character alone on a random set while the narration talks about other people or things.
CAST: list every recurring or mentioned character once in "cast" (key = short lowercase id) so they look the same in every shot:
  "cast": {{"mayor": {{"kind": "person", "look": {{"shirt": "#hex", "pants": "#hex", "hat_style": "hair|cap|beanie|party|none|tophat|veil|chef", "hat": "#hex", "hair": "#hex",
            "pattern": null or ["stripes|dots|stars|checker|knit", "#base", "#accent"]}}}}, "helper": {{"kind": "robot", "look": {{"shirt": "#hex accent colour"}}}}}}
  kind: person | kid (small child) | baby (newborn/toddler: tiny body, big head, nappy and dummy) | elder (grandma/grandpa) | robot (any robot, machine helper, AI, "clanker").
  hat_style tophat = mayor/rich/boss, veil = bride, chef = cook.
- hero.who: the cast id of the character the camera is on (omit it or use "narrator" for the narrator).
- with: 0-2 extra characters standing next to the hero in this shot: [{{"who": "<cast id or 'narrator'>", "action": "...", "expr": "...", "prop": null}}].
  Use "with" whenever a line involves two or three specific characters (someone and their robot, a couple, the narrator next to the person he talks about).
- interact: null | "highfive" | "shake" | "give" | "sidehug" — the hero and the FIRST "with" character really touch: a high five (a win, a deal done, "we did it",
  best friends), a handshake (a deal, a bet, meeting someone, a truce) or "give": the hero HANDS his "prop" to that character (a gift,
  a pizza, money, a letter, a trophy, a cat… whatever the line says changes hands: paying, gifting, a delivery, passing a prize) or "sidehug": arm around
  that character's shoulders, both smiling at the camera like a photo (best friends, family, a reunion, making up, "we did it together", a happy ending). Use it 1-3 times per story where the line is about two people
  agreeing or celebrating together; it overrides the hero's action for that shot.
Vary cameras a lot: closeup for reactions, low for the win, crowd for the town, profile (side view) for walking or two characters, high (from above)
to show a place and the people in it, dutch (tilted) for tension or chaos, wide to show a new place. Never use the same camera in two lines in a row.
Match expressions to the line. Do not start every story on the same set: line 1's set must fit THIS rule.

Return ONLY JSON:
{{"rule": "<the absurd rule, short>",
  "names": ["every character name used in the story"],
  "headline": "<2-6 WORD HOOK shown on screen during the whole video, CAPS, creates curiosity, e.g. 'NOBODY HERE IS REAL' or 'I'M THE ONLY ONE WHO CARES'>",
  "youtube_title": "<max 70 chars, starts with 'In this town', may end with one emoji>",
  "never_title": "<max 60 chars, the same premise as a 2nd-person WARNING that starts with 'Never', concrete and tied to THIS rule, may end with one emoji, e.g. 'Never land in bin 7 here 🎯' or 'Never tell this town your real age'>",
  "you_title": "<max 60 chars, the same premise put on the VIEWER, starting with 'If you' or 'When you', concrete and tied to THIS rule, may end with one emoji, e.g. 'If you lie here, you grow a block 📏' or 'When you land in bin 7 in this town'>",
  "description": "<hook sentence + 1 line that makes people comment, no hashtags here>",
  "hashtags": ["6-8 specific hashtags for THIS story's topic, lowercase, e.g. #larping #nonchalant #gymtok"],
  "first_comment": "<a 'Which…' or 'What…' question with 2-3 CONCRETE options taken from THIS story, so replying takes one word, e.g. 'Which neighbour are you: the 200X guy or the one at 15,000? 👇' or 'What rule would break you first: no talking or no sitting? 👇'. Never a yes/no question, never 'comment below'>",
  "share_line": "<1 short line that makes people SEND the video to a friend, tied to this story, e.g. 'Send this to your friend who never stops eating 🍔'>",
  "tags": ["5-8 tags"],
  "festive": false,
  "mood": "<background music mood that fits THIS story: whimsy (the channel's signature light 'tin-tin-tin' carousel tune: glockenspiel + pizzicato; best for funny, cozy and absurd stories) | upbeat | silly | tense | epic | chill>",
  "cast": {{"<id>": {{"kind": "person", "look": {{}}}}}},
  "lines": [{{"text": "...", "delivery": "<how the narrator says it, 2-6 words: e.g. 'deadpan, matter-of-fact', 'excited, building up', 'whispering a secret', 'shocked', 'smug and proud', 'tired and dramatic'>",
             "emph": ["1-2 KEY WORDS from this line in CAPS"], "silence": false, "pause_after": 0,
             "badge": null or {{"label": "<1-2 WORDS, what is measured, e.g. SWORD LVL, AURA, RIZZ>", "value": "<digits, e.g. 200X, 15,000, 10M, 999,999,999, INFINITY, ???>"}},
             "shots": [{{"set": "...", "level": null, "time": "...", "hero": {{"who": "narrator", "action": "...", "expr": "...", "expr2": null, "action2": null, "prop": null, "prop_count": 1, "state": null}}, "with": [], "interact": null,
                        "crowd": {{"count": 0, "action": "...", "expr": "...", "hats": "random"}}, "camera": "...", "move": "...", "fx": []}}]}}]}}
"""


DEAD_MODELS = set()
QUOTA_UNTIL = {}        # model -> time.time() until which it is skipped (HTTP 429 "exceeded your current quota")
QUOTA_SKIP = 600        # 17-dic (ci-test 50077195346): 3.5/3.6-flash answered 429 on EVERY draft; each draft still spent calls on them
T_START = time.time()   # the 'write' job has 60 min for a whole batch: the overload wait is only used in its first 20 min
OVERLOAD_WAIT = (75,)   # every model 503/timeout at once ("high demand ... usually temporary"): wait and go round once more


def _req(url, body=None, key=None, timeout=90):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


def pick_models(key):
    try:
        ms = _req(f"{API}/models?pageSize=200", key=key).get("models", [])
        names = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception as e:
        print("[story] list models failed:", e); names = []
    out = [m for m in PREFERRED if m in names] or [m for m in names if "flash" in m and "image" not in m and "tts" not in m
                                                    and "lite" not in m][:3] or PREFERRED
    # last resort (14-dic: every flash model failed at once, 2.5-flash is retired): the flash-lite models have their own
    # quota, so a story still gets written when the main models are exhausted
    lite = sorted([m for m in names if "flash-lite" in m and not any(x in m for x in ("image", "tts", "audio", "live"))], reverse=True)
    return [m for m in out if m != "gemini-2.5-flash"] + lite[:2] + (["gemini-2.5-flash"] if "gemini-2.5-flash" in out and not lite else [])


STRUCTURE_WEIGHTS = {"underdog": 3, "loop": 3, "mystery": 2, "heartfelt": 1, "levels": 5, "absurd": 3, "world": 5}   # owner (14-dic): loves levels + absurd


BATCH_MAX = {"levels": 2, "absurd": 2}     # owner's favourites may appear twice per batch, never back to back

# 17-dic (hemeroteca, TeamYouTube/Veri): YouTube's own example of non-monetisable "inauthentic" content is "narrated
# stories with only superficial differences" with the "same outcome". Every underdog/levels story ended the same way
# (the narrator wins big). The OUTCOME is now planned like the structure: never the same as the last published story,
# no repeats inside a batch, and only kinds that fit the structure (world keeps its 12-part ending; loop keeps its echo).
ENDINGS = {
    "win": "The narrator wins, exactly as the structure says.",
    "backfire": "The narrator WINS, but the prize instantly becomes the new problem (the trophy is a duty, the title comes with a chore, "
                "fame makes the rule apply to them twice). The final line shows the narrator stuck with it, deadpan.",
    "glorious_fail": "The narrator LOSES the big moment in one clear, visual way - and that exact failure is what the town loves and copies. "
                     "No secret win: the loss stays a loss, it simply becomes the new trend.",
    "culprit": "Reveal near the end that the narrator (or their past self) accidentally CAUSED the rule in the first place; plant one clue in the "
               "first third so it is fair. The town never finds out; the last line is the narrator quietly keeping the secret.",
    "upstaged": "At the big moment one of the three named locals from the proof lines (normally the absurd third one) steals the ending with a "
                "bigger, simpler result; the narrator ends as the audience. Keep it kind and funny, no humiliation.",
    "draw": "The big test ends in an absurd TIE or a broken result (the scanner, judge or rule cannot decide); the town invents a silly new "
            "rule on the spot to settle it, and that rule is the last line.",
}
ENDING_WEIGHTS = {"win": 2, "backfire": 2, "glorious_fail": 2, "culprit": 1, "upstaged": 1, "draw": 1}
ENDING_FITS = {"underdog": ("win", "backfire", "glorious_fail", "culprit", "upstaged"),
               "levels": ("win", "backfire", "draw", "upstaged", "culprit"),
               "absurd": ("win", "backfire", "glorious_fail", "culprit", "draw"),
               "mystery": ("win", "culprit", "backfire"),
               "heartfelt": ("win", "upstaged"),
               "loop": ("win", "backfire", "glorious_fail", "culprit"),
               "world": ("win",)}


NOVELTY_MAX = 0.6      # rule_clash score that asks for one more draft


def plan_endings(structures, recent):
    """Outcome per story of a batch: fits its structure, never the same as the previous story (published or in this batch)
    and no repeats inside the batch while another fitting outcome is left."""
    out = []; prev = recent[-1] if recent else None; used = set()
    for sname in structures:
        fits = ENDING_FITS.get(sname, ("win",))
        cand = [e for e in fits if e != prev and e not in used] or [e for e in fits if e != prev] or list(fits)
        e = random.choices(cand, weights=[ENDING_WEIGHTS[x] for x in cand])[0]
        out.append(e); used.add(e); prev = e
    return out


def ending_order(ending):
    if ending in (None, "win") or ending not in ENDINGS: return ""
    return ("ENDING (this OVERRIDES the win/reveal/twist beats of the structure where they conflict; keep every other beat, the silent "
            "beat and the length): " + ENDINGS[ending] + " Make the outcome obvious on screen (actions and expressions), never explained.")


def plan_structures(n, forced, recent):
    """Structure per story of a batch: weighted, but no repeat inside the batch (while there are structures left) and
    never the same as the last published story. Same template five times in a row = "templated storylines" risk."""
    out = []; left = {s: BATCH_MAX.get(s, 1) for s in STRUCTURE_WEIGHTS}
    prev = recent[-1] if recent else None
    for k in range(n):
        if forced[k] in STRUCTURES: out.append(forced[k]); left[forced[k]] = left.get(forced[k], 1) - 1; prev = forced[k]; continue
        cand = {s: w for s, w in STRUCTURE_WEIGHTS.items() if s != prev and left.get(s, 0) > 0} or \
               {s: w for s, w in STRUCTURE_WEIGHTS.items() if s != prev}
        sname = random.choices(list(cand), weights=list(cand.values()))[0]
        out.append(sname); left[sname] = left.get(sname, 1) - 1; prev = sname
    return out


def opener_set(st):
    try: return st["lines"][0]["shots"][0]["set"]
    except Exception: return None


def generate(key, theme, used, models, brief="", structure=None, recent_topics=(), avoid_open=(), extra=""):
    sname = structure if structure in STRUCTURES else os.environ.get("STORY_STRUCTURE") if os.environ.get("STORY_STRUCTURE") in STRUCTURES else \
        random.choices(list(STRUCTURE_WEIGHTS), weights=list(STRUCTURE_WEIGHTS.values()))[0]
    stext = STRUCTURES[sname]
    if sname == "levels":
        topic = random.choice([t for t in LEVEL_TOPICS if t not in recent_topics] or LEVEL_TOPICS)
        stext = stext.replace("has a {level_topic}", ("has an " if topic[0] in "aeiouAEIOU" else "has a ") + topic).replace("{level_topic}", topic)
        theme = f"{topic} level"
    prompt = PROMPT.format(structure_name=sname, structure=stext, names=", ".join(USED_NAMES[-80:]) or "none", theme=theme, brief=("\nMANDATORY CONCEPT from the channel owner (follow it, keep it satirical and family-friendly, "
                                               "no real people or brands, never real financial advice): " + brief) if brief else "", used="; ".join(used[-60:]) or "none", sets=", ".join(x for x in SETS if x not in ("bridge", "clock", "seesaw", "road")), times=", ".join(TIMES),
                           actions=", ".join(ACTIONS), exprs=", ".join(EXPRS), cams=", ".join(CAMS), moves=", ".join(MOVES),
                           props=", ".join(PROPS), fx=", ".join(FX))
    if sname == "world":      # the longest we allow: Bernat's golden rule is 61-85 s for every video
        prompt = prompt.replace("about 32-40 short lines, 285-330 words total, 66-80 seconds narrated FAST with no dead air (GOLDEN RULE: never under 270 words, never over 345)", "about 36-42 short lines, 295-330 words total, 72-82 seconds narrated FAST with no dead air (GOLDEN RULE: never under 285 words, never over 345)")
    if avoid_open:   # the last videos opened here: a new first frame keeps the feed from looking templated
        prompt += "\nVARIETY: the FIRST shot of line 1 must NOT use these sets (recent videos opened there): " + ", ".join(avoid_open) + "\n"
    if extra: prompt += "\n" + extra + "\n"
    prompt += "\nNO ENGAGEMENT BAIT anywhere (lines, titles, description): never 'wait for it', 'watch till the end', 'follow for part 2', 'like and subscribe', 'comment below'.\n"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 1.05}}
    errs = []
    # 17-dic (ci-test 50066432813): the newest models failed on EVERY draft and each failure cost up to 3 slow attempts,
    # so 4 drafts of one story took > 35 min and the 40-min 'write' job timed out. A model that failed all its attempts
    # once gets ONE attempt from then on (it may be only overloaded: 3.6-flash failed draft 1 and wrote draft 2), and
    # each failure is logged with the time it cost.
    # 17-dic 16h (ci-test 50077195346, 14:35 UTC): every model was overloaded (503) or out of quota (429) for ~10 min and
    # the only model that answered (flash-lite) wrote 29 s -> rendered for nothing. Now a model out of quota is skipped
    # for QUOTA_SKIP s, and when EVERY model failed only with overload/timeouts we wait OVERLOAD_WAIT and go round again.
    for rnd in range(len(OVERLOAD_WAIT) + 1):
        out = _generate_round(key, models, body, sname, topic if sname == "levels" else None, errs)
        if out: return out
        if rnd < len(OVERLOAD_WAIT) and time.time() - T_START < 1200 and any(QUOTA_UNTIL.get(m, 0) < time.time() for m in models):
            print(f"[story] every model failed (overload), waiting {OVERLOAD_WAIT[rnd]} s and trying again", flush=True)
            time.sleep(OVERLOAD_WAIT[rnd])
    last = errs[-1] if errs else None
    print("[story] every model failed:\n  " + "\n  ".join(errs[-12:]), flush=True)
    raise RuntimeError(f"Gemini failed: {last}")


def _generate_round(key, models, body, sname, topic, errs):
    for m in models:
        t0 = time.time()
        if QUOTA_UNTIL.get(m, 0) > t0:
            continue
        for attempt in range(1 if m in DEAD_MODELS else 3):
            try:
                r = _req(f"{API}/models/{m}:generateContent", body, key)
                txt = r["candidates"][0]["content"]["parts"][0]["text"]
                txt = re.sub(r"^```(json)?|```$", "", txt.strip())
                out = json.loads(txt)
                if isinstance(out, list) and out and isinstance(out[0], dict): out = out[0]     # some models wrap the story in a list
                if not isinstance(out, dict): raise ValueError("model returned no JSON object")
                if isinstance(out, dict):
                    DEAD_MODELS.discard(m)
                    out["structure"] = sname
                    if sname == "levels": out["level_topic"] = topic
                return out, m
            except urllib.error.HTTPError as e:
                raw = e.read()[:300]
                last = f"{m}: HTTP {e.code} {raw}"; errs.append(last[:220])
                if e.code in (404, 400, 403): break
                if e.code == 429 and b"quota" in raw.lower():      # out of quota: skip it for a while, never retry now
                    QUOTA_UNTIL[m] = time.time() + QUOTA_SKIP
                    print(f"[story] {m} out of quota, skipped for {QUOTA_SKIP // 60} min", flush=True); break
                if e.code == 429 and attempt >= 1: break      # quota: move on to the next model instead of waiting
                time.sleep(4 * (attempt + 1))
            except Exception as e:
                last = f"{m}: {e}"; errs.append(last[:220]); time.sleep(3)
        if QUOTA_UNTIL.get(m, 0) > time.time(): continue
        DEAD_MODELS.add(m)
        print(f"[story] {m} failed after {time.time() - t0:.0f} s, one try per draft from now on: {(errs or ['?'])[-1][:160]}", flush=True)
    return None


def _pick(v, allowed, default):
    return v if v in allowed else default


def _look(d):
    """Clean a character look dict (colours, hat, pattern)."""
    lk = {k: v for k, v in (d or {}).items() if k in ("shirt", "pants", "hat_style", "hat", "hair", "pattern", "logo", "skin", "hair_style")}
    if lk.get("hair_style") not in ("short", "long", "bun", "spiky", "ponytail", "flat", "curly"): lk.pop("hair_style", None)
    for k in ("shirt", "pants", "hat", "hair", "skin"):
        if k in lk and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(lk[k])): lk.pop(k)
    if lk.get("hat_style") not in HATS: lk.pop("hat_style", None)
    p = lk.get("pattern")
    if not (isinstance(p, list) and len(p) == 3 and p[0] in ("stripes", "dots", "stars", "checker", "knit")
            and all(re.fullmatch(r"#[0-9A-Fa-f]{6}", str(x)) for x in p[1:])): lk["pattern"] = None
    lk["logo"] = False
    lk.setdefault("hat_style", "hair")
    return lk


_floor_mem = {}
STATES = {"thin": 8, "starving": 8, "hungry": 8, "poor": 7, "rich": 1, "fancy": 3}      # how somebody LOOKS (engine: director.wealth_look)
CONDS = {"wet": "wet", "soaked": "wet", "drenched": "wet", "dirty": "dirty", "muddy": "dirty", "cold": "cold", "freezing": "cold", "frozen": "cold",
         "hurt": "hurt", "injured": "hurt", "bandaged": "hurt", "sleepy": "sleepy", "tired": "sleepy", "pajamas": "sleepy", "pyjamas": "sleepy",
         "chef": "chef", "cook": "chef", "doctor": "doctor", "nurse": "doctor", "police": "police", "cop": "police", "officer": "police",
         "firefighter": "firefighter", "fireman": "firefighter", "teacher": "teacher", "lifeguard": "lifeguard",
         "astronaut": "astronaut", "spaceman": "astronaut", "pale": "pale"}      # what happened to somebody / their job, seen on the body (engine: director.cond_look)
COND_WORDS = [(re.compile(r"\b(soaked|drenched|dripping wet|wet to the bone)\b"), "wet"), (re.compile(r"\b(covered in mud|muddy)\b"), "dirty"),
              (re.compile(r"\b(freezing|frozen solid|shivering)\b"), "cold"), (re.compile(r"\b(bandages?|bandaged|broken arm|injured)\b"), "hurt"),
              (re.compile(r"\b(pajamas|pyjamas)\b"), "sleepy")]


def _cond(d):
    """A visible condition/job from "state" (or "job") of a cast entry / hero / with dict."""
    if not isinstance(d, dict): return None
    for k in ("state", "job"):
        v = str(d.get(k) or "").strip().lower()
        if v in CONDS: return CONDS[v]
    return None


NUMW = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def _tag(v):
    """A number floating over somebody's head ("500,000", "???", "LVL 3"): upper case, digits and a few signs, max 13 chars."""
    if v in (None, "", False): return None
    t = re.sub(r"[^A-Z0-9.,+?$\- ]", "", str(v).upper()).strip()[:13]
    return t or None


def _wealth(d):
    """1 (rich) .. 8 (starving) from a cast entry / hero / with dict: "state" wins, then "floor"."""
    if not isinstance(d, dict): return None
    st_ = str(d.get("state") or "").strip().lower()
    if st_ in STATES: return STATES[st_]
    try:
        f = int(d.get("floor"))
        return f if 1 <= f <= 8 else None
    except (TypeError, ValueError): return None


# 17-dic 16h (hemeroteca 14h, Clutch: viewers scroll past engagement-bait clichés; YouTube: "inauthentic"/templated): these
# phrases never reach the narration, the titles or the captions. Whole clause removed; a line left empty is dropped.
CLICHE_RE = re.compile(r"[,;:\-\s]*\b(?:(?:make sure (?:to|you) |don'?t forget to )?(?:like (?:and|&) subscribe|subscribe (?:for more|to (?:my|our|the) channel))|"
                       r"follow (?:me |us )?for (?:more|part \w+)|(?:watch|stay) (?:un)?till? the end|wait for it|"
                       r"you won'?t believe (?:what happen(?:s|ed) next|this)|comment (?:below|down below)|smash (?:that|the) like)\b[^.!?:|]*[.!?:|]*",
                       re.I)


def strip_cliches(text):
    t = CLICHE_RE.sub("", str(text or "")).strip(" ,;:-|")
    return t[:1].upper() + t[1:]


TITLE_ARMS = ("town", "never", "you")


def sanitize(st):
    """Force every value into the engine's vocabulary so a creative model can't break a render."""
    for ln in st.get("lines") or []:
        if isinstance(ln, dict) and ln.get("text") and CLICHE_RE.search(str(ln["text"])):
            print(f"[story] cliché removed: {str(ln['text'])[:80]!r}", flush=True); ln["text"] = strip_cliches(ln["text"])
    for k in ("youtube_title", "town_title", "never_title", "you_title", "title", "hook", "headline", "description", "first_comment"):
        if isinstance(st.get(k), str) and CLICHE_RE.search(st[k]):
            st[k] = strip_cliches(st[k]) or st[k]
    cast = {}
    for k, v in (st.get("cast") or {}).items() if isinstance(st.get("cast"), dict) else []:
        if isinstance(v, dict) and len(cast) < 12:
            cast[str(k).strip().lower()[:24]] = {"kind": _pick(v.get("kind"), list(CHAR_KINDS), "person"), "look": _look(v.get("look") if isinstance(v.get("look"), dict) else {})}
            w_ = _wealth(v)
            if w_: cast[str(k).strip().lower()[:24]]["wealth"] = w_
            c_ = _cond(v)
            if c_: cast[str(k).strip().lower()[:24]]["cond"] = c_
            t_ = _tag(v.get("tag"))
            if t_: cast[str(k).strip().lower()[:24]]["tag"] = t_
            if v.get("body") in ("fat", "slim", "thin"): cast[str(k).strip().lower()[:24]]["body"] = "slim" if v["body"] == "thin" else v["body"]
    alltext = " ".join(str(l.get("text", "")) for l in (st.get("lines") or []) if isinstance(l, dict)).lower()
    for k in cast:      # "Nia the chef", "Orla the police officer": the job is worn in every shot of that character
        m_ = re.search(r"\b" + re.escape(k) + r",?\s+(?:is\s+)?the\s+(chef|cook|doctor|nurse|police|cop|officer|firefighter|fireman|teacher|lifeguard|astronaut)\b", alltext)
        if m_ and not cast[k].get("cond"): cast[k]["cond"] = CONDS[m_.group(1)]
    st["cast"] = cast
    lines = []
    tower_story = any(isinstance(sh, dict) and sh.get("set") == "floor" for ln_ in (st.get("lines") or []) if isinstance(ln_, dict) for sh in (ln_.get("shots") or []))
    narr_w = (cast.get("narrator") or {}).get("wealth") or _wealth(st.get("narrator") if isinstance(st.get("narrator"), dict) else None) or (8 if tower_story else None)
    _floor_mem.clear()
    for ln in st.get("lines", []):
        text = str(ln.get("text", "")).strip()
        if not text: continue
        shots = []
        for sh in (ln.get("shots") or [{}])[:2]:
            s = sh if isinstance(sh, dict) else {}
            set_ = _pick(s.get("set"), SETS, "street")
            time_ = _pick(s.get("time"), TIMES, "day")
            if set_ in INDOOR_SETS and time_ == "day": time_ = "indoor"
            if set_ not in INDOOR_SETS and time_ == "indoor": time_ = "night" if set_ == "stage" else "day"
            h = s.get("hero") if isinstance(s.get("hero"), dict) else {}
            c = s.get("crowd") if isinstance(s.get("crowd"), dict) else {}
            hero = {"action": _pick(h.get("action"), ACTIONS, "talk"), "expr": _pick(h.get("expr"), EXPRS, "happy")}
            if h.get("prop") in PROPS:
                hero["prop"] = h["prop"]
                try: n_ = int(h.get("prop_count") or 1)
                except (TypeError, ValueError): n_ = 1
                m_ = re.search(r"\b(two|three|four|five|six|[2-6])\s+(?:\w+\s+)?" + re.escape(h["prop"][:4]), text.lower())      # "three burgers" said aloud
                if m_: n_ = NUMW.get(m_.group(1)) or int(m_.group(1))
                if 2 <= n_ <= 6: hero["prop_n"] = n_
            who = str(h.get("who") or "").strip().lower()
            narr = who in ("", "narrator", "me", "hero")
            hw = _wealth(h) or (cast.get(who) or {}).get("wealth") or (narr_w if narr else None)
            if narr and narr_w and (hw or 0) > 3: hw = narr_w      # the narrator does not change body from shot to shot (he may only get rich)
            if hw: hero["wealth"] = hw
            hc = _cond(h) or (cast.get(who) or {}).get("cond")
            if not hc and narr:
                hc = next((c_ for rx_, c_ in COND_WORDS if rx_.search(text.lower())), None) if (re.search(r"\b(i|i'm|i am|me|my)\b", text.lower()) and not re.search(r"\b(except|never|not)\b|n't", text.lower())) else None
            if hc: hero["cond"] = hc
            ht = _tag(h.get("tag")) or (cast.get(who) or {}).get("tag") or ((cast.get("narrator") or {}).get("tag") if narr and not (st.get("exact") and h.get("who") in (None, "")) else None)
            if ht: hero["tag"] = ht
            if ht and _tag(h.get("tag2")): hero["tag2"] = _tag(h.get("tag2"))      # 18-dic: the plate changes to this number on the jump
            hb = (cast.get(who) or {}).get("body") or ((cast.get("narrator") or {}).get("body") if narr else None)
            if h.get("body") in ("fat", "slim", "thin"): hb = "slim" if h["body"] == "thin" else h["body"]
            if hb: hero["body"] = hb
            if who in cast: hero["look"] = dict(cast[who]["look"]); hero["kind"] = cast[who]["kind"]
            elif isinstance(h.get("look"), dict): hero["look"] = _look(h["look"])
            withs = []
            for wv in (s.get("with") or [])[:2] if isinstance(s.get("with"), list) else []:
                if not isinstance(wv, dict): continue
                wid = str(wv.get("who") or "").strip().lower()
                if wid == who and who: continue
                wa = _pick(wv.get("action"), ACTIONS, "idle")
                if wa in ("walk", "run", "sneak", "swim", "sit", "study", "sleep", "pushup", "fall", "spin"): wa = "idle"
                one = {"action": wa, "expr": _pick(wv.get("expr"), EXPRS, "happy")}
                if wv.get("prop") in PROPS: one["prop"] = wv["prop"]
                ww = _wealth(wv) or (cast.get(wid) or {}).get("wealth")
                if ww: one["wealth"] = ww
                wc = _cond(wv) or (cast.get(wid) or {}).get("cond")
                if wc: one["cond"] = wc
                wt = _tag(wv.get("tag")) or (cast.get(wid) or {}).get("tag") or ((cast.get("narrator") or {}).get("tag") if wid in ("narrator", "me", "hero") else None)
                if wt: one["tag"] = wt
                wb = (cast.get(wid) or {}).get("body") or ((cast.get("narrator") or {}).get("body") if wid in ("narrator", "me", "hero") else None)
                if wb: one["body"] = wb
                if wid in ("narrator", "me", "hero"):
                    if not who or who in ("narrator", "me", "hero"): continue
                    one["narrator"] = True
                    if narr_w: one["wealth"] = narr_w
                elif wid in cast: one["look"] = dict(cast[wid]["look"]); one["kind"] = cast[wid]["kind"]
                elif isinstance(wv.get("look"), dict): one["look"] = _look(wv["look"])
                else: continue
                withs.append(one)
            if hero["action"] in ("sit", "study") and set_ not in SEAT_SETS: hero["action"] = "talk" if hero["action"] == "sit" else "think"
            if hero["action"] == "sleep" and set_ not in ("bedroom", "hospital"): hero["action"] = "idle"
            if hero["action"] == "lift" and set_ != "gym": hero["action"] = "cheer"
            if hero["action"] == "swim" and set_ != "pool": hero["action"] = "wave"
            a2 = h.get("action2")
            if a2 in ACTIONS and a2 != hero["action"] and a2 not in ("walk", "run", "sneak", "swim", "sit", "study", "sleep", "pushup", "fall") \
                    and hero["action"] not in ("walk", "run", "sneak", "swim", "sit", "study", "sleep", "pushup", "fall"): hero["action2"] = a2
            if h.get("expr2") in EXPRS: hero["expr2"] = h["expr2"]
            try: cnt = max(0, min(14, int(c.get("count", 0))))
            except Exception: cnt = 0
            crowd = {"count": cnt, "action": _pick(c.get("action"), ACTIONS, "idle"), "expr": _pick(c.get("expr"), EXPRS, "happy"),
                     "hats": _pick(c.get("hats"), ["party", "random", "none"], "random")}
            if crowd["action"] in ("sleep", "walk", "run", "fall", "spin", "sneak", "swim", "pushup", "study"): crowd["action"] = "cheer" if crowd["action"] == "spin" else "idle"
            if c.get("prop") in PROPS: crowd["prop"] = c["prop"]
            try:      # 19-dic: a town of children (crowd of kid-sized neighbours): "size" 0.4-1.0 scales every extra of this shot
                if c.get("size") is not None and 0.4 <= float(c["size"]) < 1.0: crowd["size"] = round(float(c["size"]), 2)
            except (TypeError, ValueError): pass
            ctg = c.get("tags") if c.get("tags") is not None else st.get("crowd_tags")      # a town where EVERYBODY wears a number
            if isinstance(ctg, list): ctg = [t for t in (_tag(x) for x in ctg[:16]) if t]
            if ctg == "random" or ctg is True: crowd["tags"] = "random"
            elif ctg: crowd["tags"] = ctg
            fx = [f for f in (s.get("fx") or []) if f in FX][:2]
            shot = {"set": set_, "time": time_, "hero": hero, "crowd": crowd, "camera": _pick(s.get("camera"), CAMS, "medium"),
                    "move": _pick(s.get("move"), MOVES, "push"), "fx": fx}
            if set_ == "hill":      # the plinko mountain: where on it this shot happens
                sp = str(s.get("spot") or "foot").lower(); shot["spot"] = sp if sp in ("foot", "far", "top", "slope", "hay", "chair", "rocks", "wall") else "foot"
                if shot["spot"] in ("far", "top", "slope", "wall", "rocks"): shot["crowd"] = dict(crowd, count=0)
            if set_ == "bridge":    # the fog bridge: where on it, and whether the fog is up (default) or has fallen
                sp = str(s.get("spot") or "gate").lower(); shot["spot"] = sp if sp in ("gate", "far", "plank", "booth", "roof", "other") else "gate"
                shot["fog"] = s.get("fog") is not False
                if shot["spot"] in ("far", "plank", "roof"): shot["crowd"] = dict(crowd, count=0)
            if set_ == "clock":     # the sun clock (sun_hand.json): which street / roof / the hand / the gears, where the sun is
                months = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
                sp = str(s.get("spot") or "feb").lower()[:5]; sp = sp[:3] if sp[:3] in months else sp
                shot["spot"] = sp if sp in months + ("far", "roof", "hand", "gears") else "feb"
                sn = str(s.get("sun") or "").lower()[:3]; shot["sun"] = sn if sn in months else None
                shot["lit"] = bool(s.get("lit")); shot["wheat"] = bool(s.get("wheat"))
                shot["jam"] = bool(s.get("jam")) or (shot["spot"] == "gears" and "between the gears" in text.lower())
                if shot["spot"] in ("far", "roof", "hand", "gears"): shot["crowd"] = dict(crowd, count=0)
            if set_ == "seesaw":    # the giant seesaw (seesaw_town.json): where on it, and whether it is still tilted (default) or flat
                sp = str(s.get("spot") or "low").lower(); shot["spot"] = sp if sp in ("low", "far", "plank", "mid", "high") else "low"
                shot["tilt"] = s.get("tilt") is not False
                if s.get("stampede"): shot["stampede"] = max(10, min(400, int(s["stampede"])))      # the town running up the plank (far view)
                if shot["spot"] in ("far", "plank"): shot["crowd"] = dict(crowd, count=0)
            if set_ == "road":      # the Double Road (double_road.json): where on the hill, and the gate / chalk / ladders / cart state
                sp = str(s.get("spot") or "one").lower(); shot["spot"] = sp if sp in ("one", "far", "three", "ten", "ladder", "gate", "gatetop", "behind", "pit", "chalk") else "one"
                so = {}
                if str(s.get("gate") or "").lower() in ("open", "shut"): so["gate"] = str(s["gate"]).lower()
                try: so["chalk"] = max(2, min(40, int(s["chalk"]))) if s.get("chalk") is not None else None
                except (TypeError, ValueError): pass
                if s.get("ladders") in ("stack", "down"): so["ladders"] = s["ladders"]
                for k_ in ("cart", "cart_full", "empty"):
                    if s.get(k_): so[k_] = True
                if str(s.get("hands") or "").lower() == "chalk": so["hands"] = "chalk"
                shot["setopt"] = {k_: v_ for k_, v_ in so.items() if v_ is not None}
                if shot["spot"] in ("far", "behind"): shot["crowd"] = dict(crowd, count=0)
            if st.get("exact") and isinstance(s.get("float"), dict):      # gravity is off in this shot (engine/gravity.py; hand-written scripts only)
                shot["float"] = json.loads(json.dumps(s["float"]))
                try: shot["crowd"] = dict(shot["crowd"], count=max(0, min(26, int(c.get("count", 0)))))
                except (TypeError, ValueError): pass
            if set_ == "tower" and s.get("climb"):      # somebody hangs on the facade beside the window of that floor
                try: shot["climb"] = max(1, min(8, int(s["climb"]))); shot["crowd"] = dict(crowd, count=0)
                except (TypeError, ValueError): pass
            if set_ == "floor":
                # the floor the line talks about ("floor seven", "floor 2") wins; else the writer's "level"; else stay on the last floor shown
                m = re.search(r"\bfloor\s+(one|two|three|four|five|six|seven|eight|[1-8])\b", text.lower())
                fp_ = re.search(r"\b(i|me|my|we|us|our)\b", text.lower())
                there = re.search(r"(^(on|by|at)\s+floor\s|\b(doors of|reached|into|onto|up to|down to|arrived at)\s+floor\s)", text.lower())
                if m and not there and "lvl" in _floor_mem and (fp_ or (who in cast and not narr)): m = None
                if st.get("exact") and s.get("level"): m = None      # hand-written scripts say exactly where each shot happens      # "I told him floor eight cooks..." is said wherever the narrator already is
                if m: lvl = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}.get(m.group(1)) or int(m.group(1))
                else:
                    try: lvl = int(s.get("level"))
                    except (TypeError, ValueError): lvl = _floor_mem.get("lvl", 8)
                shot["level"] = _floor_mem["lvl"] = max(1, min(8, lvl))
                first_person = re.search(r"\b(i|me|my|we|us|our|i'm|i'd|i've)\b", text.lower())
                anon = st.get("exact") and h.get("who") in (None, "")
                if narr and (m or anon) and shot["level"] != (narr_w or 8) and not first_person:      # a line about another floor shows somebody who lives there
                    hero.pop("look", None); hero.pop("kind", None); hero["resident"] = shot["level"]; hero["wealth"] = shot["level"]
                elif not narr and not hero.get("wealth"): hero["wealth"] = shot["level"]
                for one in withs:
                    if not one.get("wealth") and not one.get("narrator"): one["wealth"] = shot["level"]
            if withs and hero["action"] not in ("walk", "run", "sneak", "swim", "sleep", "pushup", "fall"):
                shot["with"] = withs
                it = str(s.get("interact") or "").strip().lower().replace("-", "").replace(" ", "")
                it = {"highfive": "highfive", "hi5": "highfive", "handshake": "shake", "shake": "shake", "shakehands": "shake",
                      "give": "give", "handover": "give", "hand": "give", "gift": "give", "pass": "give",
                      "sidehug": "sidehug", "hug": "sidehug", "armaround": "sidehug", "pose": "sidehug", "photo": "sidehug", "selfie": "sidehug"}.get(it)
                if it is None and hero["action"] in ("cheer", "clap", "laugh") and withs[0]["action"] in ("cheer", "clap", "laugh", "wave") \
                        and zlib.crc32(text.encode()) % 2 == 0: it = "highfive"      # two people celebrating together: half the time they slap hands
                if it is None and hero.get("prop") not in (None, "crown", "sunglasses", "headphones", "umbrella", "sign", "broom", "rod", "bigfish", "shark") \
                        and not re.search(r"\b(never|nobody|no one|refuses?|won'?t|doesn'?t|don'?t|can'?t)\b", text, re.I) and re.search(r"\b(give|gives|gave|giving|hands? (?:him|her|them|it|over|out)|handed|pays?|paid|delivers?|delivered)\b", text, re.I):
                    it = "give"      # the line says something changes hands and the hero is holding it: really hand it over
                if it is None and withs[0]["action"] not in ("sit", "study", "sleep") and hero["action"] in ("idle", "talk", "cheer", "laugh", "wave") \
                        and re.search(r"\b(hugs?|hugged|hugging|best friends?|bff|reunit\w*|made up|family photo|selfie)\b", text, re.I) \
                        and not re.search(r"\b(never|nobody|no one|refuses?|won'?t|doesn'?t|don'?t|can'?t)\b", text, re.I):
                    it = "sidehug"   # the line is about closeness: arm around the shoulders
                if it and hero["action"] not in ("sit", "study"): shot["interact"] = it
            shots.append(shot)
        emph = [re.sub(r"[^A-Za-z0-9]", "", str(e)).upper() for e in (ln.get("emph") or [])][:2]
        line = {"text": text, "delivery": str(ln.get("delivery") or "")[:60], "emph": [e for e in emph if e], "silence": bool(ln.get("silence")),
                "pause_after": 0.9 if ln.get("silence") else min(0.6, max(0.0, float(ln.get("pause_after") or 0))),
                "shots": shots}
        b = ln.get("badge")
        if shots and shots[0]["hero"].get("tag"): b = None      # the number already floats over the hero's head: a badge would say it twice (and cover it)
        if isinstance(b, dict) and b.get("value") not in (None, ""):
            val = re.sub(r"[^A-Z0-9.,+?\-∞ ]", "", str(b["value"]).upper()).strip()[:13]
            lab = re.sub(r"[^A-Z0-9 ]", "", str(b.get("label") or "LEVEL").upper()).strip()[:14] or "LEVEL"
            if val: line["badge"] = {"label": lab, "value": val}
        # 17-dic (meme "In my hood, everybody… but not me", 14.9 M views since 5-dic: the joke lives in the calm pose on the
        # turn). On the early "...except me" line the narrator strikes an unbothered shrug instead of standing idle/talking.
        if len(lines) < 3 and shots and re.search(r"\b(?:except|but not|not) me\b", text, re.I) and os.environ.get("CV_EXCEPT_POSE", "1") != "0":
            h0 = shots[-1]["hero"]
            if h0["action"] in ("idle", "talk", "stare") and not h0.get("action2") and not shots[-1].get("interact") and not h0.get("prop"):
                h0["action"] = "shrug"
                if h0.get("expr") in ("happy", "neutral", "calm"): h0["expr"] = "smug"
        # 18-dic: a line that says somebody THREW something gets the throw (the object really flies: director.fly_throw) on its
        # first shot if the hero was just standing there; "pebble/stone" and "snowball" pick the projectile.
        if shots and os.environ.get("CV_THROW_SANITIZE", "1") != "0" and re.search(r"\b(?:threw|throws?|throwing|toss(?:ed|es|ing)?|hurl(?:ed|s)?|lobbed|chucked|flung)\b", text, re.I) \
                and not re.search(r"\b(?:threw|throws?|throwing|toss(?:ed|es|ing)?|hurl(?:ed|s)?|flung|chucked)\s+(?:me|him|her|us|them|you|up|out|away|a party|a fit|in the towel)\b", text, re.I):
            h0 = shots[0]["hero"]
            if h0["action"] in ("idle", "talk", "stare", "point", "cheer", "wave", "huss", "shrug") and not h0.get("action2") and not shots[0].get("interact"):
                h0["action"] = "throw"
                if shots[0].get("camera") == "closeup": shots[0]["camera"] = "medium"     # the arc must fit in the frame for a beat
                if re.search(r"\bsnow ?balls?\b", text, re.I): h0["prop"] = "snowball"
                elif re.search(r"\b(?:pebbles?|stones?)\b", text, re.I) or h0.get("prop") == "rock" and not re.search(r"\bpet rock\b", text, re.I): h0["prop"] = "pebble"
        lines.append(line)
    if len(lines) < 8: raise ValueError("story too short")
    st["lines"] = lines
    st["youtube_title"] = str(st.get("youtube_title") or ("In this town, " + st.get("rule", "")))[:95]
    nt = re.sub(r"\s+", " ", str(st.get("never_title") or "")).strip()
    st["never_title"] = nt[:80] if re.match(r"(?i)never\b", nt) and 12 <= len(nt) <= 80 else ""
    yt = re.sub(r"\s+", " ", str(st.get("you_title") or "")).strip()
    st["you_title"] = yt[:80] if re.match(r"(?i)(?:if|when) you\b", yt) and 14 <= len(yt) <= 80 else ""
    tags = [str(t).strip("#")[:30] for t in (st.get("tags") or [])]
    for t in ("shorts", "in this town", "roblox", "roblox animation", "roblox story", "roblox shorts", "animated story", "animation", "storytime", "funny", "cartoon"):
        if t not in [x.lower() for x in tags]: tags.append(t)
    st["tags"] = tags[:15]
    desc = re.sub(r"\s*#\w+", "", str(st.get("description") or "")).strip()
    topic = []
    for h in (st.get("hashtags") or []) + re.findall(r"#\w+", str(st.get("description") or "")):
        h = "#" + re.sub(r"[^a-z0-9_]", "", str(h).lower().lstrip("#"))
        if len(h) > 2 and h not in topic: topic.append(h)
    base = ["#shorts", "#inthistown", "#roblox", "#animation", "#storytime", "#funny", "#cartoon", "#viral", "#fyp"]      # 15-dic, decisión de Bernat: #roblox a secas, como todos los canales del género con visitas
    tags_all = []
    for h in base[:3] + topic[:7] + base[3:]:
        if h not in tags_all: tags_all.append(h)
    st["hashtags"] = tags_all[:14]
    # 17-dic (AIR "17 hacks", 3-dic-2026 + vidIQ 16-dic): YouTube shows 3 hashtags and 3-5 is the useful range -> the
    # description carries 5 (#shorts #inthistown #roblox + 2 of the topic); the full list stays for Instagram's caption.
    st["description"] = (desc + "\n\n" + " ".join(st["hashtags"][:int(os.environ.get("CV_DESC_TAGS", "5"))])).strip()[:4800]
    hl = re.sub(r"[^A-Za-z0-9 '?!.,]", "", str(st.get("headline") or "")).strip().upper()
    if not (2 <= len(hl.split()) <= 7):
        hl = re.sub(r"[^A-Za-z0-9 ']", "", str(st.get("rule") or "")).strip().upper()
        hl = " ".join(hl.split()[:6])
    st["headline"] = hl
    st["first_comment"] = str(st.get("first_comment") or "Would you survive in this town? 👇")[:300]
    st["share_line"] = str(st.get("share_line") or "")[:150] or None
    st["festive"] = bool(st.get("festive"))
    if st.get("opening") not in ("keep", "hold"): st.pop("opening", None)      # hand-written scripts may keep their own first shot (it is already the climax)
    st["mood"] = st.get("mood") if st.get("mood") in ("whimsy", "upbeat", "silly", "tense", "epic", "chill") else None
    return st


def find_episode(ref):
    """A published/queued video (state/queue) by story_id, "<run_id>-<idx>" or a piece of its title: the base of a sequel."""
    import glob
    ref = str(ref).strip().lower(); best = None
    for f in sorted(glob.glob(os.path.join(ROOT, "state", "queue", "*.json"))):
        try: it = json.load(open(f))
        except Exception: continue
        key = os.path.basename(f)[:-5].lower()
        if ref in (key, str(it.get("story_id", "")).lower()) or (len(ref) > 6 and ref in str(it.get("title", "")).lower()): best = it
    if best is None: print(f"[story] sequel_of {ref!r}: no such video in state/queue, writing a normal story")
    return best


def sequel_brief(prev):
    cast = "; ".join(f"{k} ({v.get('kind', 'person')})" for k, v in (prev.get("cast") or {}).items())
    return (f"\nSEQUEL: this is PART {int(prev.get('part') or 1) + 1} of the video \"{prev.get('title', '')}\" (town rule: \"{prev.get('rule', '')}\"). "
            "Same town, same rule, same narrator, picking up right after its ending; line 1 may say \"Remember when...\" or restate the rule in 1 line. "
            + (f"REUSE these cast ids exactly (their looks are fixed): {cast}. " if cast else "")
            + "New escalation and a NEW twist; do not retell part 1.")


RULE_STOP = set("the a an and or of in on at to is are be it its this that town every everybody everyone everything nobody one's "
                "their they them you your my me i with for from by as when has have gets get got there who what all each "
                "one whole while never ever except single day time can cannot must not".split())


def _rule_words(t):
    out = set()
    for w in re.findall(r"[a-z]+", str(t or "").lower()):
        if len(w) < 3 or w in RULE_STOP: continue
        for suf in ("ing", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3: w = w[:-len(suf)]; break
        out.add(w)
    return out


def rule_clash(rule, used, structure=None, last=60):
    """18-dic 10h (hemeroteca OutlierKit/Fliki: a channel of animated stories was removed for 'episodes that only change names';
    YouTube's own example of non-monetizable: 'narrated stories with only superficial differences'). Overlap coefficient of
    the rule's content words against each of the last `last` rules; returns (score, closest rule). 'levels' shares its
    template on purpose ("has a X level"), so for it only the words beyond the template count."""
    a = _rule_words(rule)
    if structure == "levels": a -= {"level"}
    best = (0.0, "")
    if len(a) < 2: return best
    for r in list(used)[-last:]:
        b = _rule_words(r)
        if structure == "levels": b -= {"level"}
        if len(b) < 2: continue
        sc = len(a & b) / min(len(a), len(b))
        if sc > best[0]: best = (round(sc, 2), r)
    return best


def loop_echo(st):
    """Share of words the LAST spoken line has in common with the first one (same measure as plan._words / _loop_outro)."""
    def w(t):
        return set(x for x in re.findall(r"[a-z']+", (t or "").lower()) if len(x) > 2 and x not in ("the", "and", "this", "town", "everybody", "everyone"))
    ls = [str(x.get("text", "")) for x in (st.get("lines") or []) if isinstance(x, dict) and str(x.get("text", "")).strip() and not x.get("silence")]
    if len(ls) < 4: return 1.0
    a, b = w(ls[0]), w(ls[-1])
    return len(a & b) / max(1, len(a | b)) if a else 1.0


def main():
    n = int(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    key = os.environ["GEMINI_API_KEY"]
    hist = json.load(open(HISTORY)) if os.path.exists(HISTORY) else {"rules": []}
    USED_NAMES[:] = hist.get("names", [])
    models = pick_models(key); print("[story] models:", models)
    today = datetime.date.today().isoformat()
    themes = [(t, "", None) for t in random.sample(THEMES, n)]
    if datetime.date.today().month == 12 and n > 2: themes[-1] = ("holidays and Christmas", "", None)
    # owner requests (state/requests.json) go first
    reqf = os.path.join(ROOT, "state", "requests.json")
    req = json.load(open(reqf)) if os.path.exists(reqf) else {"queue": [], "done": []}
    take = [r for r in req["queue"] if str(r.get("not_before") or "") <= today][:n]; sequels = {}      # dated themes (New Year...) wait for their day
    if os.environ.get("STORY_SKIP_REQUESTS"): take = []
    scripts = {}      # requests that carry a finished script (state/scripts/<file>.json, written by a Claude session): used as is, no model call
    for k, r in enumerate(take):
        sp = os.path.join(ROOT, "state", "scripts", str(r.get("script") or "-"))
        if r.get("script") and os.path.exists(sp): scripts[k] = sp
    for k, r in enumerate(take):
        themes[k] = (r["theme"], r.get("brief", ""), r.get("structure"))
        prev = find_episode(r.get("sequel_of")) if r.get("sequel_of") else None
        if prev: sequels[k] = prev; themes[k] = (themes[k][0], themes[k][1] + sequel_brief(prev), themes[k][2] or prev.get("structure"))
    if not os.environ.get("STORY_STRUCTURE") in STRUCTURES:
        plan = plan_structures(n, [t[2] for t in themes], hist.get("structures", []))
        themes = [(t[0], t[1], plan[k]) for k, t in enumerate(themes)]
        print("[story] structures:", plan)
    forced_end = os.environ.get("STORY_ENDING")
    endings = [forced_end if forced_end in ENDINGS else e for e in
               plan_endings([t[2] or "underdog" for t in themes], hist.get("endings", []))]
    for k in sequels: endings[k] = "win"      # a Part 2 keeps the tone of the episode it continues
    print("[story] endings:", endings)
    made = 0; made_k = set()
    for i, (theme, brief, structure) in enumerate(themes):
        short = None; extra = ""; loop_extra = ""; loop_retry = None; novel_retry = None; end_extra = ending_order(endings[i])
        for attempt in range(4):
            try:
                try:
                    if i in scripts:
                        st, model = json.load(open(scripts[i])), "claude-script"; st.setdefault("structure", structure)
                    else: st, model = generate(key, theme, hist["rules"], models, brief, structure,
                                         recent_topics=hist.get("level_topics", [])[-12:], avoid_open=list(dict.fromkeys(hist.get("openers", [])[-3:])), extra=(end_extra + " " + extra + " " + loop_extra).strip())
                except Exception:
                    if not (short or loop_retry): raise
                    print("[story] new draft failed, keeping the previous one", flush=True); st, model = short or loop_retry[:2]
                # 15-dic: the flash-lite fallback (night quota) wrote 12 lines / 30 s although the prompt asks for 24-30.
                # Too short -> one more draft with an explicit length order; keep the longer of the two.
                nl = len([x for x in (st.get("lines") or []) if isinstance(x, dict)])
                nw = sum(len(str(x.get("text", "")).split()) for x in (st.get("lines") or []) if isinstance(x, dict))
                # GOLDEN RULE (Bernat, 15-dic): every video lasts 61-85 s. Narration runs ~0.31 s per word -> 205..275 words.
                # 16-dic: one retry was not enough (flash-lite wrote a 25 s story twice and it was rendered for nothing):
                # up to 4 drafts, keeping the one closest to the window, and only giving up after the last one.
                if (nl < MIN_LINES or nw < MIN_WORDS or nw > MAX_WORDS) and attempt < 3 and i not in scripts:
                    print(f"[story] {model} wrote {nl} lines / {nw} words (~{nw * 0.245:.0f} s), asking again for 275-325 words", flush=True)
                    if short is None or abs(nw - 305) < abs(sum(len(str(x.get("text", "")).split()) for x in (short[0].get("lines") or []) if isinstance(x, dict)) - 305):
                        short = (st, model)
                    structure = structure or st.get("structure")
                    extra = (f"LENGTH CHECK: a previous draft of this story had {nw} words (~{nw * 0.235:.0f} seconds) and was rejected: the video must last 61-85 seconds. "
                             f"Write 32-40 lines and 275-325 words: every beat of the structure gets its lines; add concrete examples and one more obstacle, never filler.")
                    continue
                if i not in scripts and not novel_retry and attempt < 3 and os.environ.get("CV_NOVELTY", "1") != "0":
                    sc_, near_ = rule_clash(st.get("rule", ""), hist["rules"], st.get("structure") or structure)
                    if sc_ >= NOVELTY_MAX:
                        novel_retry = (st, model, sc_)
                        print(f"[story] novelty: rule {st.get('rule', '')!r} overlaps {sc_:.0%} with {near_!r}, asking for a new premise", flush=True)
                        extra = (extra + f" NOVELTY CHECK: a previous draft used the rule \"{str(st.get('rule', ''))[:120]}\", too close to an "
                                 f"earlier video (\"{near_[:120]}\"). Invent a DIFFERENT rule: another everyday thing, another place, another "
                                 f"kind of consequence. Same structure and theme.").strip()
                        continue
                if novel_retry and rule_clash(st.get("rule", ""), hist["rules"], st.get("structure") or structure)[0] > novel_retry[2]:
                    st, model = novel_retry[0], novel_retry[1]      # the second draft is even closer: keep the first
                # 17-dic: a 'loop' story only loops if its LAST spoken line echoes the first (plan._loop_outro needs >= 40 % shared
                # words to bring the last shot back to the opening frame). ci-test 49934805514: Gemini put the echo in the
                # second-to-last line and closed on another punchline -> no loop. One more draft with an explicit order; if that
                # one fails too, the better of the two is kept (never more than one extra model call for this).
                if (st.get("structure") or structure) == "loop" and i not in scripts and not loop_retry and attempt < 3:
                    sim = loop_echo(st)
                    if sim < 0.4:
                        loop_retry = (st, model, sim)
                        print(f"[story] loop: last line shares {sim:.0%} of the first line's words, asking for the echo at the very end", flush=True)
                        first = next((str(x.get("text", "")) for x in (st.get("lines") or []) if isinstance(x, dict) and str(x.get("text", "")).strip()), "")
                        loop_extra = (
                            f"LOOP CHECK: a previous draft did not end on the echo. The VERY LAST line of 'lines' must repeat the first line "
                            f"(\"{first[:120]}\") almost word for word, flipped by the story's twist, and nothing may come after it: "
                            f"no extra punchline, no silent line. Keep every other beat.")
                        continue
                if loop_retry and loop_retry[2] > loop_echo(st) and abs(sum(len(str(x.get("text", "")).split()) for x in (loop_retry[0].get("lines") or []) if isinstance(x, dict)) - 305) < 80:
                    st, model = loop_retry[0], loop_retry[1]
                if short:      # keep whichever draft is closer to the 61-85 s window
                    w2 = sum(len(str(x.get("text", "")).split()) for x in (short[0].get("lines") or []) if isinstance(x, dict))
                    if abs(w2 - 305) < abs(nw - 305): st, model = short
                # 17-dic 16h (ci-test 50077195346): after 4 drafts the only answer was a 29 s story from the fallback model and it
                # was rendered (~55 min of runners) although it can never be published (golden rule 61-85 s). Under ~48 s = no story.
                nw = sum(len(str(x.get("text", "")).split()) for x in (st.get("lines") or []) if isinstance(x, dict))
                if i not in scripts and nw < int(MIN_WORDS * 0.75):
                    raise RuntimeError(f"best draft has {nw} words (~{nw * 0.243:.0f} s), far under the 61-85 s rule: not rendering it")
                if i in sequels:      # Part 2: the same characters with the same looks, the same narrator, "Part N" in the title
                    prev = sequels[i]; st["cast"] = {**(st.get("cast") if isinstance(st.get("cast"), dict) else {}), **(prev.get("cast") or {})}
                st = sanitize(st)
                if i in sequels:
                    part = int(prev.get("part") or 1) + 1; st["part"] = part; st["sequel_of"] = prev.get("story_id")
                    if prev.get("narrator_look"): st["narrator_look"] = prev["narrator_look"]
                    if not re.search(r"part\s*\d", st.get("youtube_title", ""), re.I): st["youtube_title"] = (st["youtube_title"].rstrip() + f" (Part {part})")[:100]
                hist.setdefault("structures", []).append(st.get("structure"))
                st["ending_type"] = st.get("ending_type") if st.get("ending_type") in ENDINGS else (endings[i] if i not in scripts else "win")
                hist.setdefault("endings", []).append(st["ending_type"])
                if st.get("level_topic"): hist.setdefault("level_topics", []).append(st["level_topic"])
                if opener_set(st): hist.setdefault("openers", []).append(opener_set(st))
                st["id"] = f"{today}-{i + 1}"; st["theme"] = theme; st["model"] = model
                # 15-dic, Bernat: 1 of every 2 videos with the runner gameplay below, each with ONE kind of run (A/B test in metrics)
                mix = CONFIG_.get("layout_mix")
                k_ = len(hist.get("rules", []))
                if mix != "alternate":      # 16-dic 21:51 Bernat: everything full screen -> the flash-forward A/B keeps running on its own (1 of every 2)
                    # 17-dic, Bernat ("1k jail", Tested for Creators, 3,098 Shorts): the first second decides if the seed
                    # audience swipes -> the climax opens EVERY video (A/B closed). A hand-written script may still say no.
                    st["tease"] = bool(st["tease"]) if "tease" in st else True
                # 17-dic (hemeroteca GalloBloX: "Nunca…" 217k vs 21-34k "En este pueblo…" in the same channel): title A/B.
                # Half the stories go out with the 2nd-person warning title ("Never…"); the narration still opens with "In this
                # town". Its parity is offset from `tease` so the two A/B tests do not overlap. A hand-written script may choose.
                # 17-dic 20h (hemeroteca Clean Capture: 9 of 13 explanatory animated Shorts > 60 M open with "If/When you…"):
                # 3rd arm 'you'. The rotation over pairs of stories is town, never, you (env CV_TITLE forces one arm).
                ts = st.get("title_style") if st.get("title_style") in TITLE_ARMS else (os.environ.get("CV_TITLE") if os.environ.get("CV_TITLE") in TITLE_ARMS else TITLE_ARMS[(k_ // 2) % 3])
                alt = st.get("never_title") if ts == "never" else st.get("you_title") if ts == "you" else ""
                if alt and i not in sequels:
                    st["town_title"] = st["youtube_title"]; st["youtube_title"] = alt
                else: ts = "town"
                st["title_style"] = ts
                # 17-dic (hemeroteca Emplifi: on-screen text beyond the captions cost -6 % at 10 s in voiced videos): headline A/B.
                # 'short' = the hook headline fades out after the first sentence; 'full' = it stays. Parity offset from tease/title.
                if st.get("headline_mode") not in ("full", "short"): st["headline_mode"] = "short" if (k_ // 4) % 2 == 1 else "full"
                if mix == "alternate":
                    st["layout"] = "split" if k_ % 2 == 0 else "full"
                    if st.get("force_layout") in ("split", "full"): st["layout"] = st["force_layout"]      # a hand-written world story built around a big set asks for the full frame
                    st["tease"] = bool(st["tease"]) if "tease" in st else True      # 17-dic: always (see above)
                    if st["layout"] == "split": st["runner_style"] = ("perfect", "crash", "police", "nocoins", "caught")[(k_ // 2) % 5]
                json.dump(st, open(os.path.join(out, f"story{i + 1}.json"), "w"), indent=1)
                hist["rules"].append(st.get("rule", "")); made += 1
                hist.setdefault("names", []).extend([str(x)[:20] for x in (st.get("names") or [])][:8])
                USED_NAMES[:] = hist["names"]
                print(f"[story] {st['id']} ({model}): {st['youtube_title']}")
                made_k.add(i)
                break
            except Exception as e:
                print(f"[story] attempt {attempt + 1} failed: {e}")
    if take:
        # 17-dic 16h: a requested theme whose story failed (Gemini down) stays in the queue for the next batch (twice at most),
        # instead of being marked as used
        done_ = [r for k, r in enumerate(take) if k in made_k]
        for k, r in enumerate(take):
            if k not in made_k: r["failed"] = int(r.get("failed", 0)) + 1
        drop = [r for r in take if r in done_ or int(r.get("failed", 0)) >= 2]
        req["queue"] = [r for r in req["queue"] if not any(r is t for t in drop)]
        req["done"] = (req.get("done", []) + [dict(r, used=today) for r in done_])[-100:]
        json.dump(req, open(reqf, "w"), indent=1, ensure_ascii=False)
    hist["rules"] = hist["rules"][-300:]; hist["names"] = hist.get("names", [])[-200:]
    for k in ("structures", "level_topics", "openers", "endings"): hist[k] = hist.get(k, [])[-50:]
    os.makedirs(os.path.dirname(HISTORY), exist_ok=True); json.dump(hist, open(HISTORY, "w"), indent=1)
    if made == 0: raise SystemExit("no stories generated")


def from_script(path, out):
    """python pipeline/story.py --script state/scripts/X.json OUT.json : a finished hand-written script -> a story the factory
    can render (same clean-up as a requested script in main(), without Gemini, the request queue or the history)."""
    st = sanitize(json.load(open(path)))
    st["id"] = st.get("id") or os.path.splitext(os.path.basename(path))[0]; st["model"] = "claude-script"
    st["ending_type"] = st.get("ending_type") if st.get("ending_type") in ENDINGS else "win"
    st["tease"] = bool(st["tease"]) if "tease" in st else True
    st["title_style"] = "town"
    if st.get("headline_mode") not in ("full", "short"): st["headline_mode"] = "full"
    st.setdefault("layout", "full")
    json.dump(st, open(out, "w"), indent=1)
    print(f"[story] {st['id']} (script): {st['youtube_title']}, {sum(len(l['text'].split()) for l in st['lines'])} words")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--script": from_script(sys.argv[2], sys.argv[3])
    else: main()
