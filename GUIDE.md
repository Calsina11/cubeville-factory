# How to make 3D blocky "In this town" Shorts with Claude

The free guide from the Cubeville video. It is the overview of a system that writes, renders and schedules
story Shorts by itself. No animation software, no AI video generator: Claude writes code, and the code builds every frame in 3D.

This is the map, not every line of code. Follow it in order and let Claude do the building.

---

## 1. What you need

| Thing | What it does | Cost |
|---|---|---|
| Claude (Claude Code or the Claude app) | Builds the whole factory and keeps improving it | your plan |
| A GitHub account | Stores the code and renders the videos (GitHub Actions) | free for public repos |
| An AI API key with a free tier | Writes the daily scripts and records the narrator | free tier |
| A posting tool (or upload by hand) | Schedules the uploads | optional |

You do not need Blender installed, Roblox Studio or an editor. The render engine is Blender's Python module and runs on GitHub's servers.

## 2. The honest money math

Shorts usually pay about **$0.03 to $0.10 per 1,000 views**. So 100 million views is roughly **$3,000 to $10,000**.
One video will not do much. The point of this system is volume with quality: several good videos every day.

## 3. The first prompt

Start a new project with Claude and say it in plain words:

```
Build me a factory that makes "In this town" story Shorts (9:16) with blocky toy characters of our OWN design.
Everything is rendered in 3D with code (Blender's Python module, no AI video generators).
I want: a story writer that follows a fixed formula, a 3D engine (sets, characters, camera, lighting),
a narrator voice with word-by-word captions, an editor that cuts and adds sound, and a GitHub Actions
workflow that produces videos on a schedule. Work in small steps, render test frames, and look at them
before you tell me something works.
```

Three rules that save you weeks:

1. **Original characters only.** Blocky style is fine; copying a game's avatars, name or logo is not.
2. **Make Claude look at its own frames.** "Render a still and check it" beats any description.
3. **One change at a time, tested on a full video before it goes live.**

## 4. The story formula

Every video is one town with one absurd rule, told by a deadpan kid who is the exception.

1. **The rule** in the very first line. No intro. ("In this town, everybody has a dance level.")
2. **Three examples** of named locals, one line each, each crazier than the last.
3. **The narrator's problem**, with a concrete number.
4. **The grind**: a short training montage.
5. **A silent beat**: the whole town watches.
6. **The reveal**, then a deadpan last line that calls back to something from the start.

Writing rules that matter more than they look:

- Half of the sentences have 5 to 7 words. A quarter have 4 or fewer. Only one long sentence.
- Present tense for the world, past tense once the event starts.
- Big round numbers, repeated. Everyday words.
- Plant one visible detail early and bring it back at the end.
- The last line is a picture or a number. Never a moral.

Prompt for the daily script writer:

```
Write one "In this town" story, 24-30 short lines, 210-250 words. First line states the absurd rule.
Then 3 examples, the narrator's problem with a number, a grind montage, one silent beat, the reveal,
and a deadpan last line of 2-9 words that calls back to an early detail. Return JSON: for every line give
the text, the set, who is in the shot, what they do, their expression and the camera.
```

## 5. Show what the line says

Our biggest mistake: a line said "the mayor sent his robot to marry his wife" and the video showed the mayor alone.

The fix:

- Every story declares a **cast** (cousin, mayor, grandma, robot...) with a fixed look.
- Every shot names **who the line is about** and up to two people next to them.
- If the engine cannot show it, rewrite the line.

## 6. The edit that holds attention

- A new shot on almost every sentence (about 35 cuts per minute).
- One word on screen at a time, in the lower third, never over a face.
- A whoosh on every camera whip, a ding when a number lands, a pop when someone appears.
- The music drops out just before the punchline.
- A different opening every video (aerial dive into the city, punch-in on the hero, hero walking in).
- Houses twice as tall as the characters. Scale is what makes it feel like a town and not a diorama.

## 7. Autopilot with GitHub

The repository has one workflow that runs on a schedule:

```
write 5 stories -> record the voice -> render on 4 machines in parallel -> edit + captions -> send for approval -> schedule
```

- Split the render into shards so each job stays far below the job time limit.
- Keep a test branch: pushing to it renders one full video without publishing anything.
- Never merge to the main branch something you have not seen as a finished video.

## 8. Let it improve itself

Every few hours a scheduled Claude session does one loop:

1. Read the latest results (retention, skips, comments).
2. Pick **one** weakness.
3. Fix it, test it on a full video, look at the frames.
4. Write down what it changed and what it learned.

The rule behind it: **don't ask the AI for an opinion, make it measure.** Count cuts per minute, words per second,
how many shots show the people the line mentions.

## 9. Checklist before a video goes out

- [ ] The rule is in the first line and understood in two seconds
- [ ] Every person or object a line names is visible in that shot
- [ ] No three shots in a row with the same framing
- [ ] No character intersects a wall, a prop or another character
- [ ] Captions never cover a face
- [ ] The big number on screen equals the number the narrator says
- [ ] The last line lands in silence
- [ ] The opening is different from yesterday's

---

Made by Cubeville. If this helped, the next video shows how the 3D engine works inside.
