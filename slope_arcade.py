#!/usr/bin/env python3
"""Slope Arcade — six slope games for grades 8 and 9.

Run: python slope_arcade.py (or py slope_arcade.py on Windows).
Open the printed address in your browser. For a live duel, open the same
Wi-Fi address on two devices and select The Floor, then Find a player.
The host computer must keep this program running throughout the game.

All game logic, pages, and styles are included. Uses only Python's standard
library. Set PORT or use --port to change the port; --host sets the interface.
"""
import argparse
import json
import os
import random
import re
import secrets
import socket
import time
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit


CATEGORIES = ["Two points", "Equations", "Line types", "Real life"]

def show(value):
    return str(value).replace("-", "−")

def eq(m, b):
    term = "" if m == 0 else ("x" if m == 1 else "−x" if m == -1 else show(m) + "x")
    if term and b:
        return term + (" + " if b > 0 else " − ") + str(abs(b))
    return term or show(b)

def question(prompt, answer, distractors, why, category, level, rng, graph=None):
    options = list(dict.fromkeys([answer, *distractors]))[:4]
    rng.shuffle(options)
    return dict(prompt=prompt, answer=answer, options=options, why=why, category=category, level=level, graph=graph)

def make_deck(seed=None):
    rng = random.Random(seed)
    items = []
    def add(*args, graph=None):
        items.append(question(*args, rng, graph))
    def numeric(prompt, v, why, cat, lvl, graph=None):
        v=Fraction(v)
        distract=[-v, 1/v if v else 1, v+1, v-1, v+2, v-2]
        add(prompt, show(v), [show(x) for x in distract], why, cat, lvl, graph=graph)
    for level in range(1,4):
        for j in range(8):
            run=rng.choice([2,3,4]); rise=rng.choice([1,2,3,4,5]) * (-1 if level>1 and j%2==0 else 1)
            if level==1: rise=run*rng.choice([1,2,-1,-2])
            x,y=rng.randint(-4,1),rng.randint(-4,3)
            m=Fraction(rise,run)
            if level==3 and j%2==0:
                numeric(f"A line with slope {show(m)} passes through ({x}, {y}) and ({x+run}, k). Find k.", y+rise,
                        f"The run is {run}. Multiply it by {show(m)} to get a rise of {rise}. Add that to {y} to get {y+rise}.",0,level)
            else:
                numeric(f"Find the slope through ({x}, {y}) and ({x+run}, {y+rise}).",m,
                        f"The change in y is {rise} and the change in x is {run}. Rise ÷ run = {rise}/{run} = {show(m)}.",0,level,[[x,y],[x+run,y+rise]])
            b=rng.choice([-5,-3,2,4,6])
            if level==1:
                numeric(f"What is the slope of y = {eq(m,b)}?",m,f"In y = mx + b, the coefficient of x is the slope. Here it is {show(m)}.",1,level)
            elif level==2:
                k=rng.choice([-3,-2,2,3]); n=rng.randint(1,4)
                numeric(f"What is the slope of {k}y = {eq(n,b)}?",Fraction(n,k),f"Divide both sides by {k}. The coefficient of x becomes {show(Fraction(n,k))}.",1,level)
            else:
                add(f"Which line has slope {show(m)} and y-intercept {b}?",f"y = {eq(m,b)}",
                    [f"y = {eq(-m,b)}",f"y = {eq(m,-b)}",f"y = {eq(-m,-b)}"],f"Substitute m = {show(m)} and b = {b} into y = mx + b.",1,level)
            if level==1:
                name, value, reason=rng.choice([("horizontal","Zero","A horizontal line has no rise."),("vertical","Undefined","A vertical line has zero run. Division by zero is undefined."),("rising from left to right","Positive","As x increases, y also increases."),("falling from left to right","Negative","As x increases, y decreases.")])
                add(f"What kind of slope does a line that is {name} have?",value,["Zero","Positive","Negative","Undefined"],reason,2,level)
            elif level==2:
                numeric(f"A line is parallel to y = {eq(m,b)}. What is its slope?",m,f"Parallel nonvertical lines have equal slopes, so the slope is {show(m)}.",2,level)
            else:
                numeric(f"A line is perpendicular to y = {eq(m,b)}. What is its slope?",-1/m,f"Perpendicular nonvertical lines have slopes that are negative reciprocals. The negative reciprocal of {show(m)} is {show(-1/m)}.",2,level)
            rate=rng.randint(2,9); t=rng.randint(3,8); start=rng.randint(3,14)
            if level==1:
                numeric(f"A cyclist travels {rate*t} miles in {t} hours at a constant speed. What is the rate in miles per hour?",rate,f"Distance ÷ time = {rate*t} ÷ {t} = {rate} miles per hour.",3,level)
            elif level==2:
                numeric(f"A tank drops from {start+rate*t} liters to {start} liters in {t} minutes. What is its signed rate in liters per minute?",-rate,f"The volume changes by −{rate*t} liters. Divide by {t} minutes to get −{rate} liters per minute.",3,level)
            else:
                numeric(f"A rental costs ${start+rate*2} for 2 hours and ${start+rate*t} for {t} hours. What is the hourly rate in dollars?",rate,f"The cost rises by ${rate*(t-2)} over {t-2} more hours. The rate is ${rate} per hour.",3,level)
    feud=[]
    for m in [2,-1,3,-2,1,4]:
        correct=[f"y = {eq(m,3)}",f"Rise {m*2}, run 2",f"(0, 1) to (2, {1+2*m})",f"y = {eq(m,-4)}"]
        wrong=[f"y = {eq(-m,3)}",f"Rise {m}, run 2",f"(0, 0) to (2, {2*m+2})", "A vertical line"]
        reason=[f"The coefficient of x is {show(m)}.",f"{m*2} ÷ 2 = {show(m)}.",f"The rise is {2*m} and the run is 2.",f"Changing the intercept leaves the slope at {show(m)}."]
        wrong_reason=[f"The coefficient of x is {show(-m)}.",f"The slope is {show(Fraction(m,2))}.",f"The slope is {m+1}.","A vertical line has undefined slope."]
        feud.append(dict(prompt=f"Find the four clues with a slope of {show(m)}.",correct=correct,wrong=wrong,why=dict(zip(correct+wrong,reason+wrong_reason))))
    rng.shuffle(feud)
    memory=[]
    for m in [Fraction(-3),Fraction(-2),Fraction(-1),Fraction(-1,2),Fraction(0),Fraction(1,2),Fraction(1),Fraction(2),Fraction(3)]:
        example=f"y = {eq(m,rng.choice([-4,-2,3,5]))}"
        memory.append(dict(clue=example,match="m = "+show(m),why=f"{example} has slope {show(m)}."))
    return dict(questions=items,feud=feud,memory=memory,categories=CATEGORIES)


def make_floor_clues():
    deck=[]
    def add(kind, hint, answer, *, text='', points=None, words=(), aliases=()):
        deck.append(dict(kind=kind, hint=hint, answer=str(answer),accept=list(dict.fromkeys([str(answer),*aliases])),text=text,points=points,words=list(words)))
    types=['Positive','Negative','Zero','Undefined']
    def eq(m,b):
        left={1:'x',-1:'−x',0:''}.get(m,str(m).replace('-','−')+'x')
        if not left:return 'y = '+str(b)
        return 'y = '+left+((' + ' if b>0 else ' − ')+str(abs(b)) if b else '')
    for k in [-2,-1,1,2]:
        for typ,pts,alias in [
            ('positive',[[-3,k-1],[3,k+1]],['positive slope','increasing','rising']),
            ('negative',[[-3,k+1],[3,k-1]],['negative slope','decreasing','falling']),
            ('zero',[[-3,k],[3,k]],['zero slope','0','horizontal','horizontal line']),
            ('undefined',[[k,-3],[k,3]],['undefined slope','vertical','vertical line'])]:
            add('Graph flash','Name the slope type.',typ,points=pts,words=types,aliases=alias)
    for m in [Fraction(-3),Fraction(-2),Fraction(-3,2),Fraction(-1),Fraction(-1,2),Fraction(0),Fraction(1,2),Fraction(1),Fraction(3,2),Fraction(2),Fraction(3)]:
        for b in [-3,2,4]:
            add('Equation flash','Name the slope, m.',m,text=eq(m,b),aliases=['zero'] if not m else [])
        for factor in [1,2]:
            rise=m.numerator*factor;run=m.denominator*factor
            add('Rise / run','Name the slope as a number.',m,text=f'Rise {rise}   /   Run {run}',aliases=['zero'] if not m else [])
        if m:
            add('Line pair','Name the relationship.','parallel',text=eq(m,-3)+'\n'+eq(m,2),words=['Parallel','Perpendicular','Neither'],aliases=['parallel lines'])
            add('Line pair','Name the relationship.','perpendicular',text=eq(m,2)+'\n'+eq(-1/m,-1),words=['Parallel','Perpendicular','Neither'],aliases=['perpendicular lines'])
            add('Line pair','Name the relationship.','neither',text=eq(m,2)+'\n'+eq(m+1,3),words=['Parallel','Perpendicular','Neither'],aliases=['neither one'])
    for x,y in [(2,1),(-3,1),(3,-2),(-2,-1)]:
        add('Two points','Name the slope between the dots.',Fraction(y,x),points=[[0,0],[x,y]])
    for n in [-2,0,3]:
        add('Equation flash','Name the slope type.','undefined',text=f'x = {n}',words=types,aliases=['vertical','undefined slope'])
    return deck


CLUES = make_floor_clues()


ROUND_SECONDS = 45
PASS_SECONDS = 3
COUNTDOWN = 3
DISCONNECT = 18
QUEUE_LEASE = 12
KEEP_RESULT = 180
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?\Z")


def matches(guess, clue):
    value = guess.lower().strip().replace("−", "-")
    if value in clue["accept"]:
        return True
    compact = value.replace(" ", "")
    if len(compact) > 32 or not NUMBER.fullmatch(compact) or not NUMBER.fullmatch(clue["answer"]):
        return False
    try:
        return Fraction(compact) == Fraction(clue["answer"])
    except (ValueError, ZeroDivisionError):
        return False


class Duel:
    def __init__(self, players, now):
        self.players = players
        self.id = secrets.token_hex(12)
        self.seen = [now, now]
        self.bank = [float(ROUND_SECONDS), float(ROUND_SECONDS)]
        self.correct = [0, 0]
        self.turn = random.randrange(2)
        self.started = now + COUNTDOWN
        self.anchor = self.started
        self.lock_until = 0
        self.order = random.sample(CLUES, len(CLUES))
        self.index = 0
        self.winner = None
        self.reason = ""
        self.ended = None

    def settle(self, now):
        if self.ended is not None:
            return
        # Settle whichever event actually happened first, even after a long sleep.
        deadline = self.anchor + self.bank[self.turn]
        missing = min(range(2), key=lambda i: self.seen[i])
        disconnect = self.seen[missing] + DISCONNECT
        first = min(now, deadline, disconnect)
        self.bank[self.turn] = max(0, self.bank[self.turn] - max(0, first - self.anchor))
        self.anchor = max(self.anchor, first)
        if now >= min(deadline, disconnect):
            timed_out = deadline <= disconnect
            loser = self.turn if timed_out else missing
            self.finish(1 - loser, "time" if timed_out else "disconnect", first)

    def finish(self, winner, reason, now):
        self.winner, self.reason, self.ended = winner, reason, now

    def advance(self, now):
        self.index += 1
        if self.index == len(self.order):
            winner = -1 if self.bank[0] == self.bank[1] else int(self.bank[1] > self.bank[0])
            self.finish(winner, "deck", now)

    def action(self, who, action, body, now):
        if action == "leave" and self.ended is None:
            self.finish(1 - who, "leave", now)
        if action not in ("guess", "pass") or self.ended is not None:
            return None
        if (who != self.turn or now < max(self.started, self.lock_until)
                or body.get("clue") != self.index or body.get("match") != self.id):
            return "stale"
        if action == "guess":
            if not matches(body["guess"], self.order[self.index]):
                return "wrong"
            self.correct[who] += 1
            self.turn = 1 - who
        else:
            self.lock_until = now + PASS_SECONDS
        self.advance(now)
        return "correct" if action == "guess" else "passed"

    def snapshot(self, who, now):
        view = dict(status="finished" if self.ended is not None else "playing",
                    match=self.id, you=who, turn=self.turn, clue=self.index, bank=self.bank.copy(),
                    correct=self.correct.copy(), starts_in=max(0, self.started - now),
                    pass_in=max(0, self.lock_until - now), winner=self.winner, reason=self.reason)
        if self.ended is None and now >= max(self.started, self.lock_until):
            view["card"] = {k: v for k, v in self.order[self.index].items() if k not in ("answer", "accept")}
        return view


class FloorQueue:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = Lock()
        self.waiting = {}
        self.games = {}
        self.sweep_at = 0

    def clean(self, now):
        if now < self.sweep_at:
            return
        self.sweep_at = now + 1
        self.waiting = {p: seen for p, seen in self.waiting.items() if now - seen < QUEUE_LEASE}
        for game in set(self.games.values()):
            game.settle(now)
            if game.ended is not None and now - game.ended > KEEP_RESULT:
                for player in game.players:
                    self.games.pop(player, None)

    def request(self, player, action, body):
        with self.lock:
            now = self.clock()
            self.clean(now)
            game = self.games.get(player)
            if game is None and action == "join" and player not in self.waiting:
                partner = next((p for p, seen in self.waiting.items() if now - seen < QUEUE_LEASE), None)
                if partner is None:
                    self.waiting[player] = now
                else:
                    del self.waiting[partner]
                    game = Duel([partner, player], now)
                    self.games[partner] = self.games[player] = game
            if game is None:
                if action == "leave":
                    self.waiting.pop(player, None)
                if player in self.waiting:
                    self.waiting[player] = now
                    return dict(status="waiting")
                return dict(status="gone")
            who = game.players.index(player)
            game.settle(now)
            game.seen[who] = now
            verdict = game.action(who, action, body, now)
            view = game.snapshot(who, now)
            if verdict:
                view["verdict"] = verdict
            return view


PAGE = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#fafbf9">
  <meta name="description" content="Six math games for practicing slope in grades 8 and 9.">
  <link rel="icon" href="data:,">
  <link rel="stylesheet" href="/style.css">
  <script src="/floor.js" defer></script>
  <script src="/arcade.js" defer></script>
  <title>Slope Arcade</title>
</head>
<body>
  <a href="#main" class="skip">Skip to content</a>
  <header>
    <div class="bar">
      <a href="#home" class="brand" aria-label="Slope Arcade home"><span id="brand-icon"></span>Slope Arcade</a>
      <nav aria-label="Main navigation">
        <a href="#home" data-nav="home">Games</a>
        <a href="#stats" data-nav="stats">My stats</a>
      </nav>
      <button class="sound" id="sound" aria-label="Enable sound"></button>
    </div>
  </header>
  <main id="main" tabindex="-1"></main>
  <dialog id="dialog" aria-labelledby="dialog-title">
    <div id="dialog-content"></div>
    <button id="close-dialog" class="close" aria-label="Close dialog">×</button>
  </dialog>
</body>
</html>
'''


STYLES = r'''/* Page and navigation */
:root {
  color-scheme: light;
  --ink: #20282e;
  --muted: #58646e;
  --line: #d8dfe3;
  --blue: #235d8d;
  --wash: #edf4f8;
  --paper: #fff;
  --soft: #f6f8f9;
  --radius: 7px;
}
* { box-sizing: border-box; }
body { margin: 0; background: #fafbf9; color: var(--ink); font: 16px/1.5 "Segoe UI", system-ui, sans-serif; }
a { color: var(--blue); }
button, input { font: inherit; }
button { cursor: pointer; color: inherit; }
button:disabled { cursor: default; }
button, a { -webkit-tap-highlight-color: transparent; touch-action: manipulation; }
a:focus-visible, button:focus-visible, input:focus-visible { outline: 3px solid #598db7; outline-offset: 3px; }
header { background: var(--paper); border-bottom: 1px solid var(--line); }
.bar, main { width: min(936px, calc(100% - 48px)); margin-inline: auto; }
.bar { display: flex; align-items: center; gap: 30px; min-height: 65px; }
.brand { display: inline-flex; align-items: center; gap: 9px; color: var(--ink); text-decoration: none; font-weight: 680; font-size: 20px; letter-spacing: -.65px; }
.brand .ico { color: var(--blue); width: 24px; height: 24px; }
nav, .actions, .interval, .back, .btn, .meta { display: inline-flex; align-items: center; gap: 8px; }
nav a { color: var(--muted); text-decoration: none; font-weight: 550; font-size: 14px; padding: 7px 12px; border-radius: 5px; }
nav a.active { background: var(--wash); color: var(--blue); }
.sound { display: grid; place-items: center; margin-left: auto; border: 0; background: transparent; width: 40px; height: 40px; color: var(--muted); border-radius: 5px; }
.sound:hover, nav a:hover { background: var(--soft); }
.ico { width: 18px; height: 18px; vertical-align: middle; flex-shrink: 0; }
main { padding-block: clamp(28px, 5vw, 58px) 48px; min-height: calc(100vh - 66px); }
main:focus { outline: none; }
.skip { position: fixed; top: -70px; left: 12px; background: white; padding: 10px; z-index: 1; }
.skip:focus { top: 8px; }
h1, h2, h3, p { margin-top: 0; }
h1 { margin-bottom: 8px; font-size: clamp(34px, 4vw, 47px); letter-spacing: -.055em; line-height: 1.12; font-weight: 650; }
h2 { font-size: clamp(20px, 2.7vw, 25px); margin-bottom: 12px; line-height: 1.3; letter-spacing: -.035em; font-weight: 620; }
p { color: var(--muted); }
.intro { display: flex; justify-content: space-between; align-items: end; gap: 20px; margin-bottom: 29px; }
.intro p { margin: 0; max-width: 51ch; }
.actions { flex-wrap: wrap; }
.btn { min-height: 42px; justify-content: center; padding: 9px 16px; border-radius: var(--radius); font-weight: 600; font-size: 14px; text-decoration: none; border: 1px solid var(--line); }
.primary { background: var(--blue); color: white; border-color: var(--blue); }
.primary:hover { background: #184b75; }
.secondary, .option, .square { background: var(--paper); }
.secondary:hover { background: var(--soft); }
.btn .ico { width: 15px; height: 15px; }

/* Game directory */
.directory-tools { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
.filters { display: flex; flex-wrap: wrap; gap: 3px; }
.chip { color: var(--muted); background: transparent; border: none; border-radius: 5px; padding: 8px 12px; font-size: 14px; }
.chip.on { background: #e7eff4; color: #204e70; font-weight: 600; }
.chip:hover { color: var(--blue); }
.gcount, .meta { color: var(--muted); font-size: 13px; }
.cards { margin-top: 12px; border-block: 1px solid var(--line); }
.card { display: grid; grid-template-columns: 42px minmax(0, 1fr) 72px 20px; gap: 16px; align-items: center; padding: 18px 8px; text-decoration: none; color: inherit; }
.card + .card { border-top: 1px solid var(--line); }
.card:hover { background: #f0f4f5; }
.game-icon { border: 1px solid #d7dfe1; border-radius: 9px; background: #f2f5f4; color: #4d6468; width: 42px; height: 42px; display: grid; place-items: center; }
.game-icon .ico { width: 21px; height: 21px; }
.card h3 { margin: 0 0 1px; font-size: 18px; letter-spacing: -.025em; font-weight: 620; }
.card p { margin: 0; font-size: 14px; line-height: 1.45; }
.card .meta { justify-self: end; }
.card > .ico { color: #6a7f8d; width: 16px; }
.enter, .feedback { animation: appear .17s ease-out; }
@keyframes appear { from { opacity: .65; transform: translateY(2px); } to { opacity: 1; transform: none; } }
button, .card, nav a, .btn { transition: background-color .16s ease, color .16s ease, border-color .16s ease; }

/* Game boards */
.stage, .stats { max-width: 800px; margin: auto; }
.back { font-size: 14px; text-decoration: none; margin-bottom: 18px; }
.back:hover, .floor-pass:hover { text-decoration: underline; }
.pane, dialog { background: var(--paper); border: 1px solid var(--line); border-radius: 10px; padding: clamp(18px, 4vw, 34px); }
.pane h1, .stats h1 { font-size: clamp(29px, 4vw, 38px); }
.game-kicker, .cap, .label, .hint, .game-note { color: var(--muted); font-size: 13px; }
.game-kicker, .cap, .label { display: block; margin-bottom: 5px; }
.instructions { max-width: 66ch; margin: 12px 0 22px; }
.settings { display: flex; align-items: center; gap: 8px; margin: 0 0 16px; }
.settings input { width: 18px; height: 18px; accent-color: var(--blue); }
.statebar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 6px; color: #415361; background: var(--soft); border-block: 1px solid var(--line); font-size: 14px; padding: 10px 12px; margin: 18px 0; }
.question { margin-block: 15px; }
.options, .answer-grid, .floor-modes { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 9px; }
.option, .clue, .flip, .square, .floor-mode { border: 1px solid #c9d2d8; border-radius: var(--radius); padding: 11px; min-height: 45px; font-weight: 550; }
.option:hover:enabled, .flip:hover:enabled, .square:hover:enabled, .clue:hover:enabled, .floor-mode:hover:enabled { border-color: #7393ac; background: var(--wash); }
.option.good, .flip.matched { color: #275b3c; border-color: #95b7a1; background: #edf6ee; }
.option.bad { color: #863e36; border-color: #cfa39d; background: #fcf0ee; }
.feedback { background: var(--soft); border-left: 3px solid #8099ab; padding: 10px 14px; margin: 16px 0; }
.feedback p { margin: 3px 0; }
.board-slot { display: flex; align-items: center; gap: 12px; background: var(--soft); border: 1px solid var(--line); border-radius: 5px; padding: 10px 13px; min-height: 44px; }
.board-slot strong { color: var(--blue); }.hidden-line { height: 2px; width: 45%; background: #c2cdd4; }
.jeop-board { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 7px; }
.col-title { text-align: center; align-self: end; font-size: 13px; color: var(--muted); }
.clue, .flip { background: var(--wash); color: #254f73; }
.clue { font-size: 18px; }.clue:disabled { color: #859299; background: var(--soft); }
.tile-board { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 8px; margin: 16px 0; }
.flip { min-height: 72px; }.flip.revealed { background: white; border-color: #7294b2; }
.square-board { display: grid; grid-template-columns: repeat(3,1fr); gap: 7px; max-width: 300px; margin: 18px auto; }
.square { aspect-ratio: 1; font-size: 27px; color: var(--blue); }.square.bot { color: #955b3a; }
.chart { display: block; background: #fafcfd; width: min(260px,100%); height: 132px; margin: 14px 0; border: 1px solid var(--line); border-radius: 5px; }
.scorecards { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 10px; margin: 22px 0; }
.metric { padding: 14px; background: var(--soft); border: 1px solid var(--line); border-radius: var(--radius); }
.metric b, .metric small { display: block; }.metric b { font-size: 24px; }.metric small { color: var(--muted); }
.record { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 0; border-top: 1px solid var(--line); }
.record span { font-size: 14px; color: var(--muted); }
.result .trophy { display: none; }.result .cap { text-transform: capitalize; }
dialog { position: fixed; max-width: min(420px, calc(100% - 28px)); color: var(--ink); }
dialog h2 { padding-right: 24px; }dialog li { margin-block: 6px; }dialog p:last-child { margin-bottom: 0; }
dialog::backdrop { background: #18252c60; }.close { position: absolute; right: 8px; top: 7px; width: 40px; height: 40px; background: transparent; border: 0; font-size: 25px; }

/* The Floor */
.floor-mode { text-align: left; padding: 16px; background: var(--soft); }.floor-mode:disabled { opacity: .6; }
.floor-mode span, .floor-mode b { display: block; }.floor-mode span { color: var(--muted); font-size: 14px; margin-top: 3px; }
.floor-head, .floor-clocks { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
.floor-head h1 { margin: 0; }.floor-head .btn { min-height: 36px; }
.floor-clock { flex: 1; padding: 8px 12px; text-align: center; border: 1px solid var(--line); border-radius: var(--radius); background: var(--soft); }
.floor-clock.active { border-color: #6d91ad; background: var(--wash); }
.floor-clock small { display: block; font-size: 13px; color: var(--muted); }.floor-clock b { font-size: 29px; font-weight: 620; font-variant-numeric: tabular-nums; }
.floor-clock span, .floor-vs { color: var(--muted); font-size: 12px; margin-left: 4px; }
.floor-turn { text-align: center; color: var(--blue); font-weight: 600; font-size: 14px; }
.floor-card { margin: 9px 0 14px; padding: 17px 10px; min-height: 116px; display: grid; justify-items: center; align-content: center; background: #f7f9f9; border: 1px solid var(--line); border-radius: 7px; text-align: center; }
.floor-card h2 { margin-bottom: 7px; }.floor-count { font-size: 35px; }
.floor-expression { font: 550 clamp(20px,4vw,28px)/1.45 ui-monospace, Consolas, monospace; white-space: pre-line; }
.floor-chart { display: block; width: min(240px,100%); height: 138px; }.floor-coords { font-size: 13px; color: var(--muted); }
.floor-words { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 9px; }.floor-words button { flex: 1; }
#floor-form { display: flex; gap: 7px; }#floor-guess { min-width: 0; flex: 1; padding: 10px 12px; border: 1px solid #aebfc9; border-radius: var(--radius); font-size: 16px; }
.floor-pass { border: 0; padding: 10px 0; font-size: 14px; color: var(--blue); background: transparent; }
.share-address { padding: 12px; background: var(--wash); border-radius: 5px; overflow-wrap: anywhere; }.share-address small { display: block; }
.skip-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 670px) {
  .intro { align-items: flex-start; flex-direction: column; gap: 14px; }
  .bar, main { width: calc(100% - 32px); }.bar { gap: 12px; min-height: 56px; }
  .card { gap: 12px; }.tile-board { grid-template-columns: repeat(3,minmax(0,1fr)); }
}
@media (max-width: 480px) {
  .brand { font-size: 17px; gap: 5px; }.brand .ico { width: 19px; }.bar { gap: 5px; }
  nav { gap: 2px; }nav a { font-size: 13px; padding: 7px 9px; }
  .intro { margin-bottom: 20px; }.gcount { display: none; }.filters { gap: 0; }.chip { padding: 8px 10px; font-size: 13px; }
  .card { grid-template-columns: 33px minmax(0,1fr) 15px; gap: 10px; padding: 14px 1px; }.card .meta { display: none; }.game-icon { width: 33px; height: 33px; border-radius: 7px; }
  .card h3 { font-size: 17px; }.card p { font-size: 13px; }
  .pane { padding: 16px; }.metric { padding: 10px; }.metric small { font-size: 12px; }.scorecards { gap: 6px; }
  .board-slot { padding: 8px; gap: 6px; font-size: 14px; }.col-title { font-size: 11px; }.clue { padding: 9px 4px; }
  .floor-words .option { padding: 7px; font-size: 13px; }.floor-clocks { gap: 4px; }.floor-clock { padding: 6px; }
  .record { flex-wrap: wrap; }.floor-chart { height: 118px; }.floor-mode { padding: 12px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; }
}
'''


FLOOR_JS = r'''"use strict";

const Floor = (() => {
  let page = null;
  const resource = "/api/floor/";
  const seconds = () => performance.now() / 1000;
  const remainingLabel = s => Math.max(0, s).toFixed(1);
  function session(value) {
    try {
      if (value === null) sessionStorage.removeItem("slope.floor.session");
      else if (value !== undefined) sessionStorage.setItem("slope.floor.session", value);
      return sessionStorage.getItem("slope.floor.session");
    } catch { return null }
  }
  function randomToken() {
    return Array.from(crypto.getRandomValues(new Uint8Array(24)), n => n.toString(16).padStart(2,"0")).join("");
  }
  async function api(token, name, body={}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4500);
    try {
      const res = await fetch(resource + name, {method:"POST",cache:"no-store",signal:controller.signal,
        headers:{"Content-Type":"application/json","X-Player-Token":token},body:JSON.stringify(body)});
      if (!res.ok) throw Error("Server unavailable");
      return await res.json();
    } finally { clearTimeout(timeout) }
  }
  function stop() {
    if (!page) return;
    clearTimeout(page.poll);
    clearInterval(page.tick);
    if (page.token) {
      api(page.token,"leave").catch(()=>{});
      session(null);
    }
    page=null;
  }
  function shell(inner) {
    renderPage(`<section class="stage floor">${back}<div class="pane floor-pane">${inner}</div></section>`);
  }
  const lobbyRules = "You each have 45 seconds. Name the slope or relationship on screen to switch clocks. Wrong guesses keep your clock running. Pass to get a new clue after three seconds.";
  function lobby(p) {
    shell(`<span class="game-kicker">Slope identification duel</span><h1>The Floor</h1><p class="instructions">${lobbyRules}</p><div class="floor-modes"><button class="floor-mode" data-floor="bot"><b>Play a bot</b><span>Start a solo duel now.</span></button><button class="floor-mode" id="live-button" data-floor="live" ${p.online?"":"disabled"}><b>Find a player</b><span>Match with another device.</span></button></div><p class="hint" id="availability" role="status">${p.online?"Both players choose Find a player on the same server.":p.checking?"Checking multiplayer availability…":"For two-device play, run slope_arcade.py and open the same server address on both devices."}</p>`);
  }
  async function mount() {
    const p={online:false, checking:location.protocol!=="file:", token:null,mode:"lobby", info:{}, lastKey:"",serial:0, applied:0};
    page=p;lobby(p);
    if (!p.checking) return;
    try {
      const r=await fetch(resource+"info",{cache:"no-store",signal:AbortSignal.timeout(4500)});
      if (!r.ok) throw Error();
      p.info=await r.json();p.online=p.info.available===true;
    } catch {p.online=false}
    p.checking=false;
    if (page!==p||p.mode!=="lobby") return;
    const prior=session();
    if (p.online&&prior) return startLive(p,prior);
    lobby(p);
  }
  function notice(msg) { const el=$("#floor-note");if(el) el.textContent=msg }
  function netMessage(msg) { const el=$("#floor-net");if(el) el.textContent=msg }
  function waiting(p,joining=false) {
    const local=["localhost","127.0.0.1"].includes(location.hostname);
    const address=local?p.info.lan?.[0]:location.origin;
    shell(`<span class="game-kicker">Live matchmaking</span><h1>${joining?"Joining the queue…":"Waiting for a player"}</h1><p>Keep this page open. The duel starts when another player joins this server’s queue.</p>${address?`<div class="share-address"><small>Open on the other device</small><a href="${escapeHTML(address)}/#game/floor">${escapeHTML(address)}/#game/floor</a></div>`:""}<p class="hint" id="floor-net" role="status"></p><button class="btn secondary" data-floor="cancel">Cancel search</button>`);
  }
  async function startLive(p,prior=null) {
    if(p.mode!=="lobby")return;
    p.mode="live";p.token=prior||randomToken();session(p.token);waiting(p,true);
    p.tick=setInterval(()=>paintTime(p),80);
    await poll(p,prior?"state":"join");
  }
  async function poll(p, action="state") {
    if(page!==p||p.mode!=="live"||!p.token)return;
    await remote(p,action);
    if(page===p&&p.mode==="live"&&p.token&&p.view?.status!=="finished")
      p.poll=setTimeout(()=>poll(p,p.view?"state":action),p.view?.status==="waiting"?650:330);
  }
  async function remote(p,action,body={}) {
    const sequence=++p.serial, token=p.token;
    try {
      const view=await api(token,action,body);
      if(page!==p||p.token!==token){if(action==="join")api(token,"leave").catch(()=>{});return}
      if (view.status==="gone") {
        if(sequence<p.applied)return;
        session(null);p.token=null;clearInterval(p.tick);
        p.mode="lobby";lobby(p);$("#availability").textContent="Your previous session ended. Choose Find a player to join again.";return;
      }
      if(sequence>=p.applied){
        p.applied=sequence;accept(p,view);netMessage("");
      }
      if(view.verdict==="wrong"&&p.view?.clue===body.clue){notice("Try again. Your clock is still running.");beep(false)}
      if(view.verdict==="correct") beep();
    } catch {
      if(page===p&&p.token===token) netMessage("Reconnecting to the game server…");
    }
  }
  async function startBot(p) {
    if(p.mode!=="lobby")return;
    p.mode="loading";
    try{
      const response=await fetch("/floor-clues.json");
      if(!response.ok)throw Error("Could not load clues");
      const bank=await response.json();
      if(page!==p)return;
      const now=seconds();
      p.mode="bot";
      p.bot={cards:shuffle(bank),bank:[45,45],correct:[0,0],clue:0,turn:0,anchor:now+3,start:now+3,lock:0,botAt:Infinity,match:randomToken(),winner:null,reason:""};
      updateBot(p);
      p.tick=setInterval(()=>updateBot(p),80);
    }catch{if(page===p){p.mode="lobby";lobby(p);$("#availability").textContent="The clue deck could not be loaded. Try Play a bot again."}}
  }
  function parseNumber(s){
    const v=s.replace(/\s/g,"");
    if(!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(v)&&!/^[+-]?\d+\/[+-]?\d+$/.test(v))return NaN;
    const [a,b="1"]=v.split("/");return Number(b)===0?NaN:Number(a)/Number(b);
  }
  function named(guess,card){
    const v=guess.trim().toLowerCase().replace(/−/g,"-");
    return card.accept.includes(v)||parseNumber(v)===parseNumber(card.answer);
  }
  function nextClue(b) {
    b.clue++;
    if(b.clue>=b.cards.length){b.winner=b.bank[0]===b.bank[1]?-1:Number(b.bank[1]>b.bank[0]);b.reason="deck"}
  }
  function botCorrect(b,when) {
    b.correct[b.turn]++;b.turn=1-b.turn;b.anchor=when;nextClue(b);
    // The opponent spends its own time reading each clue.
    b.botAt=b.turn===1?when+2.4+Math.random()*4.2:Infinity;
  }
  function advanceBot(b,now){
    if(b.winner!==null||now<b.start)return;
    while(b.winner===null&&b.anchor<=now){
      const timeout=b.anchor+b.bank[b.turn];
      const event=Math.min(timeout,b.botAt,now);
      b.bank[b.turn]=Math.max(0,b.bank[b.turn]-(event-b.anchor));b.anchor=event;
      if(timeout<=event){b.winner=1-b.turn;b.reason="time";break}
      if(b.botAt<=event){botCorrect(b,event);continue}
      break;
    }
  }
  function updateBot(p) {
    if(page!==p||p.mode!=="bot")return;
    const b=p.bot,now=seconds();advanceBot(b,now);
    accept(p,{status:b.winner===null?"playing":"finished",you:0,turn:b.turn,clue:b.clue,match:b.match,
      bank:[...b.bank],correct:[...b.correct],winner:b.winner,reason:b.reason,
      starts_in:Math.max(0,b.start-now),pass_in:Math.max(0,b.lock-now),
      card:now>=Math.max(b.start,b.lock)?b.cards[b.clue]:null});
  }
  function botAction(p,action,guess) {
    const b=p.bot,now=seconds();advanceBot(b,now);
    if(b.winner!==null||b.turn!==0||now<Math.max(b.start,b.lock)){updateBot(p);return}
    if(action==="pass"){b.lock=now+3;nextClue(b)}
    else if(named(guess,b.cards[b.clue])){beep();botCorrect(b,now)}
    else{notice("Try again. Your clock is still running.");beep(false)}
    updateBot(p);
  }
  function chart(points){
    const xy=([x,y])=>[140+21*x,97-21*y];
    const [a,b]=points.map(xy);
    const dx=b[0]-a[0],dy=b[1]-a[1];
    const ticks=Array.from({length:9},(_,i)=>i-4);
    const alt="A line through "+points.map(pair=>"("+pair.join(", ")+")").join(" and ");
    return `<svg class="floor-chart" role="img" aria-label="${alt}" viewBox="0 0 280 194"><defs><pattern id="fg" width="21" height="21" x="140" y="97" patternUnits="userSpaceOnUse"><path d="M21 0H0V21" fill="none" stroke="#d6dfe3"/></pattern></defs><rect width="280" height="194" fill="url(#fg)"/><path d="M0 97H280M140 0V194" stroke="#778a93"/><g fill="#586971" font-size="9" font-family="monospace">${ticks.filter(n=>n!==0&&n%2===0).map(n=>`<text x="${140+n*21}" y="109">${n}</text><text x="125" y="${98-n*21}">${n}</text>`).join("")}</g><path d="M${a[0]-8*dx} ${a[1]-8*dy}L${a[0]+8*dx} ${a[1]+8*dy}" stroke="#235d8d" stroke-width="3"/>${[a,b].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="4" fill="#235d8d"/>`).join("")}</svg>`;
  }
  function clockBlock(i,v,other) {
    return `<div class="floor-clock ${i===v.turn?"active":""}" data-seat="${i}"><small>${i===v.you?"You":other}</small><b id="floor-clock-${i}">${remainingLabel(v.bank[i])}</b><span>seconds</span></div>`;
  }
  function duel(p,v){
    const other=p.mode==="bot"?"Bot":"Opponent", mine=v.turn===v.you;
    const intro=v.starts_in>0, penalty=v.pass_in>0&&!intro, card=v.card;
    const visual=card?(card.points?chart(card.points):`<strong class="floor-expression">${escapeHTML(card.text)}</strong>`):"";
    const picks=card?.words?.length?`<div class="floor-words">${card.words.map(w=>`<button class="option" data-floor="word" data-word="${escapeHTML(w)}">${escapeHTML(w)}</button>`).join("")}</div>`:"";
    shell(`<div class="floor-head"><div><span class="game-kicker">${p.mode==="bot"?"Bot duel":"Live duel"}</span><h1>The Floor</h1></div><button class="btn secondary small" data-floor="quit">Leave duel</button></div>
      <div class="floor-clocks">${clockBlock(0,v,other)}<span class="floor-vs">VS</span>${clockBlock(1,v,other)}</div>
      <div class="floor-turn" role="status">${intro?"Both players ready":mine?"Your clock is running":other+" is naming"}</div>
      <div class="floor-card">
        ${card?`<span class="game-kicker">${escapeHTML(card.kind)}</span><h2>${escapeHTML(card.hint)}</h2>${visual}${card.kind==="Two points"?`<span class="floor-coords">${card.points.map(pt=>"("+pt.join(", ")+")").join(" and ")}</span>`:""}`:`<span class="game-kicker">${intro?"Duel starts in":penalty?"Pass penalty":"Next clue"}</span><b class="floor-count" id="floor-count">…</b>`}
      </div>
      ${card&&mine?`${picks}<form id="floor-form"><label class="skip-label" for="floor-guess">Your answer</label><input id="floor-guess" type="text" enterkeyhint="go" maxlength="64" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="${card.words.length?"Type a name":"Type a number or fraction"}"><button class="btn primary">Submit</button></form><button class="floor-pass" data-floor="pass">Pass · 3 seconds</button>`:""}
      <div id="floor-note" class="hint" aria-live="polite">${card&&!mine?"Watch the clue. Your turn begins when the other player answers.":""}</div><div id="floor-net" class="hint" role="status"></div>`);
    if(card&&mine&&matchMedia("(pointer:fine)").matches)$("#floor-guess").focus({preventScroll:true});
  }
  function paintTime(p) {
    const v=p.view;if(v?.status!=="playing")return;
    const elapsed=Math.max(0,seconds()-p.received);
    for(let i=0;i<2;i++){const el=$("#floor-clock-"+i);if(el)el.textContent=remainingLabel(v.bank[i]-(i===v.turn?Math.max(0,elapsed-v.starts_in):0))}
    const count=$("#floor-count");if(count)count.textContent=Math.max(1,Math.ceil(Math.max(v.starts_in,v.pass_in)-elapsed));
  }
  function results(p,v) {
    clearInterval(p.tick);clearTimeout(p.poll);
    const won=v.winner===v.you,score=v.correct[v.you]*10+(won?30:0);
    const old=records.floor;
    if(old?.lastMatch!==v.match){
      records.floor={plays:(old?.plays||0)+1,correct:(old?.correct||0)+v.correct[v.you],best:old?Math.max(old.best,score):score,lastMatch:v.match};
      save("records",records);
    }
    if(p.token){session(null);p.token=null}
    const reasons={time:"The active clock reached zero.",leave:"A player left the duel.",disconnect:"A player lost connection.",deck:"Every clue was used. The remaining clocks decided the result."};
    shell(`<div class="result"><span class="cap">The Floor</span><h1>${v.winner===-1?"It’s a draw":won?"You won the duel!":"Opponent wins"}</h1><p>${reasons[v.reason]||"Duel complete."}</p><div class="scorecards">${scorecard(v.correct[v.you],"Clues named")}${scorecard(remainingLabel(v.bank[v.you])+"s","Your clock")}${scorecard(score,"Score")}</div><div class="actions"><button class="btn primary" data-floor="again">Play again</button><a class="btn secondary" href="#home">Game library</a></div></div>`);
  }
  function accept(p,v) {
    p.view=v;p.received=seconds();
    const key=[v.status,v.match,v.clue,v.turn,!!v.card,v.starts_in>0,v.pass_in>0].join("|");
    if(key!==p.lastKey){
      p.lastKey=key;
      if(v.status==="waiting")waiting(p);
      if(v.status==="playing")duel(p,v);
      if(v.status==="finished")results(p,v);
    }
    paintTime(p);
  }
  async function act(action,guess="") {
    const p=page,v=p?.view;
    if(!v||v.status!=="playing"||v.turn!==v.you||!v.card||p.busy)return;
    if(action==="guess"&&!guess.trim())return;
    if(p.mode==="bot"){botAction(p,action,guess);return}
    p.busy=true;
    try{await remote(p,action,{match:v.match,clue:v.clue,guess})}finally{p.busy=false}
  }
  document.addEventListener("submit", e=>{
    if(e.target.id!=="floor-form")return;
    e.preventDefault();const input=$("#floor-guess");act("guess",input.value);input.select();
  });
  document.addEventListener("click",async e=>{
    const btn=e.target.closest("[data-floor]"),p=page;
    if(!btn||!p||btn.disabled)return;
    switch(btn.dataset.floor){
      case "bot":return startBot(p);
      case "live":if(p.online)return startLive(p);break;
      case "word":return act("guess",btn.dataset.word);
      case "pass":return act("pass");
      case "quit":
        modal("Leave this duel?",'<p>Leaving gives the other player the win.</p><div class="actions"><button class="btn secondary" data-floor="stay">Keep playing</button><button class="btn primary" data-floor="forfeit">Leave duel</button></div>');break;
      case "stay":dialog.close();break;
      case "forfeit":
        dialog.close();
        if(p.mode==="live")return remote(p,"leave");
        advanceBot(p.bot,seconds());if(p.bot.winner===null){p.bot.winner=1;p.bot.reason="leave"}updateBot(p);break;
      case "cancel":case "again":stop();mount();break;
    }
  });
  return {mount,stop};
})();
'''


ARCADE_JS = r'''"use strict";
const $ = (selector) => document.querySelector(selector);
const main = $("#main");
const dialog = $("#dialog");
const escapeHTML = (s) => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const paths = {
 slope:'<path d="M3 3v17h18M6 15l5-4 4 1 6-7"/>',
 duel:'<path d="M3 8h16m-4-4 4 4-4 4M21 16H5m4-4-4 4 4 4"/>',
 list:'<path d="M9 6h12M9 12h12M9 18h12M3 6h1m-1 6h1m-1 6h1"/>',
 pair:'<rect x="3" y="6" width="9" height="14" rx="2"/><path d="M8 4V3h12v14h-5"/>',
 board:'<path d="M8 3v18M16 3v18M3 8h18M3 16h18"/>',
 gamepad:'<path d="M7 4h4v2h2V4h4v2h3v3h2v10h-2v2h-4v-2h-2v-2h-4v2H8v2H4v-2H2V9h2V6h3z" fill="currentColor" stroke="none"/><path d="M6 11h5m-2.5-2.5v5m6.5-1.5h1m1-2h1" stroke="#17201c"/>',
 bars:'<path d="M3 20h18M5 16v-4m6 4V5m6 11V9"/>',
 volume:'<path d="M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8m3-11q7 7 0 14"/>',
 mute:'<path d="M3 9h4l5-4v14l-5-4H3zM16 9l5 6m0-6-5 6"/>',
 grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
 arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',back:'<path d="M20 12H5m6-6-6 6 6 6"/>',
 play:'<path d="m7 4 13 8-13 8z" fill="currentColor" stroke="none"/>',
 help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5m0 2v.5"/>',
 trophy:'<path d="M7 3h10v6a5 5 0 0 1-10 0zM7 5H3v3a4 4 0 0 0 5 4m9-7h4v3a4 4 0 0 1-5 4m-4 2v5m-4 2h8"/>',
 bolt:'<path d="M14 2 4 14h7l-1 8 10-13h-7z"/>'
};
function icon(name) {return `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name]}</svg>`}
const games = [
 {id:"floor",name:"The Floor",category:"Game shows",tag:"Naming duel",color:"#89e1ea",time:"1–2 min",desc:"Name each slope before your clock runs out. Face a bot or a live opponent."},
 {id:"feud",name:"Slope Feud",category:"Game shows",tag:"Game show",color:"#ffb780",time:"3–5 min",desc:"Find the hidden answers before you earn three strikes.",rules:"Pick clues that fit the prompt. Each correct pick reveals an answer on the board and earns 25 points. Reveal all four answers or collect three strikes to end a round. Play three rounds."},
 {id:"jeopardy",name:"Slope Jeopardy",category:"Game shows",tag:"Game show",color:"#c8a4ff",time:"5–8 min",desc:"Choose a category and solve clues for bigger points.",rules:"Pick a category and point value. Correct answers add that value to your score, and missed clues subtract it. Clear all 12 clues to finish the board. The 300-point clues are the toughest."},
 {id:"sprint",name:"Slope Sprint",category:"Quick play",tag:"Speed round",color:"#88e4d2",time:"1 min",desc:"Race the clock and solve as many slopes as you can.",rules:"Solve as many slope questions as you can in 60 seconds. Each correct answer earns 10 points. Choose untimed practice below for a relaxed five-question round."},
 {id:"match",name:"Memory Match",category:"Puzzles",tag:"Card puzzle",color:"#aebfff",time:"2–4 min",desc:"Flip cards to pair each equation with its slope.",rules:"Flip two cards at a time. Match an equation to its slope to keep the pair face up. Find all six pairs. Each pair earns 10 points, with a bonus for finishing in fewer turns."},
 {id:"tictac",name:"Tic-Tac-Slope",category:"Puzzles",tag:"Strategy",color:"#f3b0d1",time:"2–3 min",desc:"Solve for slope to claim a square and get three in a row.",rules:"You are X. Choose an empty square and solve the question to claim it. A missed answer costs your turn. The computer plays O. Make a line of three to win."}
];
const byId = Object.fromEntries(games.map(g=>[g.id,g]));
const shuffle = items => {const result=[...items];for(let i=result.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[result[i],result[j]]=[result[j],result[i]]}return result};
function saved(key,fallback){try{return JSON.parse(localStorage.getItem("slopeArcade."+key))??fallback}catch{return fallback}}
function save(key,value){try{localStorage.setItem("slopeArcade."+key,JSON.stringify(value))}catch{}}
let sound=saved("sound",false), audio, filter="All games", deck, state, timer, serial=0;
const records=saved("records",{});
function audioButton(){
 const btn=$("#sound");btn.innerHTML=icon(sound?"volume":"mute");btn.title=sound?"Mute sound":"Enable sound";btn.setAttribute("aria-label",btn.title);btn.setAttribute("aria-pressed",String(sound));
}
function beep(good=true){
 if(!sound)return;
 try{audio??=new AudioContext();audio.resume().catch(()=>{});const o=audio.createOscillator(),g=audio.createGain();o.type="triangle";o.frequency.setValueAtTime(good?470:190,audio.currentTime);o.frequency.exponentialRampToValueAtTime(good?740:125,audio.currentTime+.12);g.gain.setValueAtTime(.055,audio.currentTime);g.gain.exponentialRampToValueAtTime(.001,audio.currentTime+.14);o.connect(g);g.connect(audio.destination);o.start();o.stop(audio.currentTime+.15)}catch{}
}
$("#sound").onclick=()=>{sound=!sound;save("sound",sound);audioButton();beep()};
$("#brand-icon").innerHTML=icon("slope");
document.querySelectorAll("[data-icon]").forEach(el=>el.innerHTML=icon(el.dataset.icon));audioButton();
function modal(title,html){$("#dialog-content").innerHTML=`<h2 id="dialog-title">${title}</h2>${html}`;dialog.showModal()}
$("#close-dialog").onclick=()=>dialog.close();
dialog.addEventListener("click",e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()}});
function how(){modal("How to play",'<p>Choose a game to see its rules and start a round.</p><ul><li>Use a mouse, tap, or Tab and Enter to choose answers.</li><li>Read the explanation after each round or clue.</li><li>Finish a game to save your score in My stats on this browser.</li></ul><p><b>Slope refresher</b><br>Divide the change in y by the change in x. In y = mx + b, m is the slope.</p>')}
function renderPage(html){main.innerHTML=`<div class="enter">${html}</div>`}
const back='<a class="back" href="#home">'+icon("back")+'All games</a>';
const listIcons = {floor:"duel", feud:"list", jeopardy:"grid", sprint:"clock", match:"pair", tictac:"board"};

function cards() {
  const visible = games.filter(game => filter === "All games" || game.category === filter);
  $("#count").textContent = `${visible.length} ${visible.length===1?"game":"games"}`;
  $("#cards").innerHTML = visible.map(game => `
    <a class="card" href="#game/${game.id}" aria-label="Play ${game.name}">
      <span class="game-icon">${icon(listIcons[game.id])}</span>
      <div><h3>${game.name}</h3><p>${game.desc}</p></div>
      <span class="meta">${game.time}</span>${icon("arrow")}
    </a>`).join("");
  document.querySelectorAll(".chip").forEach(button => {
    const active = button.textContent === filter;
    button.classList.toggle("on", active);
    button.setAttribute("aria-pressed", String(active));
  });
}

function home() {
  const filters = ["All games", "Game shows", "Quick play", "Puzzles"];
  renderPage(`
    <section aria-labelledby="home-title">
      <div class="intro">
        <div><h1 id="home-title">Slope games</h1><p>Grade 8–9 practice with graphs, equations, and rates of change.</p></div>
        <div class="actions">
          <button class="btn primary" data-action="quick">Quick play</button>
          <button class="btn secondary" data-action="help">How to play</button>
        </div>
      </div>
      <div class="directory-tools">
        <div class="filters" role="group" aria-label="Filter games">
          ${filters.map(f => `<button class="chip" data-action="filter">${f}</button>`).join("")}
        </div>
        <span class="gcount" id="count" aria-live="polite"></span>
      </div>
      <div class="cards" id="cards"></div>
    </section>`);
  cards();
}

function scorecard(n,label){return `<div class="metric"><b>${n}</b><small>${label}</small></div>`}
function stats(){
 const values=Object.values(records),played=values.reduce((n,r)=>n+r.plays,0),correct=values.reduce((n,r)=>n+r.correct,0);
 renderPage(`<section class="stats">${back}<h1>My stats</h1><p>Your completed games and personal bests on this browser.</p><div class="scorecards">${scorecard(played,"Games finished")}${scorecard(values.length+" / "+games.length,"Games tried")}${scorecard(correct,"Correct answers & pairs")}</div><div class="pane"><h2>Personal bests</h2>${games.map(g=>`<div class="record" ><b>${g.name}</b><span>${records[g.id]?records[g.id].best+" pts · "+records[g.id].plays+" played":"No games finished"}</span></div>`).join("")}</div></section>`)
}
function intro(g){
 if(g.id==="floor"){Floor.mount();return}
 renderPage(`<section class="stage" >${back}<div class="pane"><span class="game-kicker">${g.tag} · ${g.time}</span><h1>${g.name}</h1><p class="instructions">${g.rules}</p>${g.id==="sprint"?'<label class="settings"><input id="untimed" type="checkbox">Untimed practice · 5 questions</label>':""}<button class="btn primary" data-action="start">${icon("play")}Start game</button></div></section>`)
}
async function data(){
 if(!deck){const response=await fetch("deck.json");if(!response.ok)throw Error("Load failed");deck=await response.json()}
 return deck
}
function stopTimer(){clearInterval(timer);timer=null}
function route(){
 const path=location.hash.slice(1);if(path==="main")return;
 Floor.stop();
 stopTimer();serial++;state=null;
 const g=path.startsWith("game/")?byId[path.slice(5)]:null;
 document.querySelectorAll("[data-nav]").forEach(el=>{const active=el.dataset.nav===(path==="stats"?"stats":"home");el.classList.toggle("active",active);if(active)el.setAttribute("aria-current","page");else el.removeAttribute("aria-current")});
 document.title=(g?g.name+" · ":path==="stats"?"My stats · ":"")+"Slope Arcade";
 if(g)intro(g);else if(path==="stats")stats();else home();
 window.scrollTo({top:0,behavior:"instant"});
}
document.querySelector(".skip").addEventListener("click", e => { e.preventDefault(); main.focus(); });
window.addEventListener("hashchange",route);
function uniqueQuestions(list){return [...new Map(shuffle(list).map(q=>[q.prompt,q])).values()]}
async function start(id){
 const ticket=++serial,untimed=$("#untimed")?.checked??false;
 const b=$('[data-action="start"]');if(b){b.disabled=true;b.textContent="Loading…"}
 try{await data()}catch{if(ticket===serial){intro(byId[id]);modal("Couldn’t load the games","<p>Check your connection, then choose Start game to try again.</p>")}return}
 if(ticket!==serial)return;
 state={id,score:0,correct:0,attempts:0,result:null,feedback:null,questions:shuffle(uniqueQuestions(deck.questions)),index:0};
 const s=state;
 if(id==="feud"){s.rounds=shuffle(deck.feud).slice(0,3);s.round=0;newFeudRound()}
 if(id==="jeopardy"){s.board=[];for(let level=1;level<=3;level++)for(let cat=0;cat<4;cat++)s.board.push(shuffle(deck.questions.filter(q=>q.level===level&&q.category===cat))[0]);s.used=[];s.pick=null}
 if(id==="sprint"){s.untimed=untimed;s.deadline=Date.now()+60000;if(!untimed)timer=setInterval(tick,200)}
 if(id==="match"){const six=shuffle(deck.memory).slice(0,6);s.tiles=shuffle(six.flatMap((p,i)=>[{pair:i,text:p.clue,why:p.why},{pair:i,text:p.match,why:p.why}]));s.open=[];s.matched=[];s.moves=0}
 if(id==="tictac"){s.cells=Array(9).fill("");s.pick=null}
 window.scrollTo({top:0,behavior:"instant"});gameView();
}
function newFeudRound(){const s=state,r=s.rounds[s.round];s.choices=shuffle([...r.correct,...r.wrong]);s.guessed=[];s.strikes=0;s.feedback=null}
function bar(left,right){return `<div class="statebar"><span>${left}</span><b>${right}</b></div>`}
function action(label,act="next"){return `<button class="btn primary" data-action="${act}">${label} ${icon("arrow")}</button>`}
function feedback(){const f=state.feedback;return f?`<div class="feedback" role="status"><strong>${escapeHTML(f.title)}</strong><p>${escapeHTML(f.body)}</p></div>`:""}
function diagram(q){
 if(!q.graph)return "";
 const [[x1,y1],[x2,y2]]=q.graph;const up=y2>y1,ay=up?93:32,by=up?32:93;
 return `<svg class="chart" viewBox="0 0 260 132" role="img" aria-label="Slope triangle. Rise ${y2-y1}, run ${x2-x1}."><defs><pattern id="gr" width="15" height="15" patternUnits="userSpaceOnUse"><path d="M15 0H0V15" fill="none" stroke="#d6dfe3"/></pattern></defs><rect width="260" height="132" fill="url(#gr)"/><path d="M48 ${ay}H198V${by}" fill="none" stroke="#708794" stroke-dasharray="4 4"/><path d="M48 ${ay}L198 ${by}" stroke="#28608c" stroke-width="3"/>${[[48,ay,x1,y1],[198,by,x2,y2]].map(([x,y,a,b])=>`<circle cx="${x}" cy="${y}" r="4" fill="#28608c"/><text x="${x}" y="${y-9}" text-anchor="middle" fill="#28383e" font-size="12">(${a}, ${b})</text>`).join("")}</svg>`
}
function quiz(q,label){
 return `<div class="question"><div class="label">${label}</div><h2>${escapeHTML(q.prompt)}</h2>${diagram(q)}</div><div class="options">${q.options.map((o,i)=>{let cls="";if(state.feedback){if(o===q.answer)cls="good";else if(o===state.chosen)cls="bad"}return `<button class="option ${cls}" data-action="answer" data-i="${i}" ${state.feedback?"disabled":""}>${escapeHTML(o)}</button>`}).join("")}</div>${feedback()}${state.feedback?action(state.id==="jeopardy"?"Return to board":state.id==="tictac"?"Continue turn":"Continue"):""}`
}
function feudView(){
 const s=state,r=s.rounds[s.round],done=feudDone();
 return bar(`Round ${s.round+1} of 3 · Strikes ${s.strikes}/3`,s.score+" pts")+`<h2>${r.prompt}</h2><div class="answer-grid" style="margin:16px 0">${r.correct.map((v,i)=>`<div class="board-slot"><strong>${i+1}</strong>${s.guessed.includes(v)||done?`<span>${escapeHTML(v)}</span>`:'<span class="hidden-line" aria-label="Hidden answer"></span>'}</div>`).join("")}</div><div class="options">${s.choices.map((v,i)=>`<button class="option ${s.guessed.includes(v)?r.correct.includes(v)?"good":"bad":""}" data-action="guess" data-i="${i}" ${done||s.guessed.includes(v)?"disabled":""}>${escapeHTML(v)}</button>`).join("")}</div>${feedback()}${done?action(s.round===2?"See results":"Next round"):""}`
}
function feudDone(){const s=state;return s.strikes===3||s.rounds[s.round].correct.every(v=>s.guessed.includes(v))}
function jeopardyView(){
 const s=state;
 return bar(`${s.used.length} / 12 clues cleared`,s.score+" pts")+(s.pick!==null?quiz(s.board[s.pick],deck.categories[s.pick%4]+" · "+(s.board[s.pick].level*100)+" points"):`<h2>Choose a clue</h2><div class="jeop-board">${deck.categories.map(c=>`<div class="col-title">${c}</div>`).join("")}${s.board.map((q,i)=>`<button class="clue" data-action="clue" data-i="${i}" aria-label="${deck.categories[i%4]}, ${q.level*100} points" ${s.used.includes(i)?"disabled":""}>${s.used.includes(i)?"✓":q.level*100}</button>`).join("")}</div>`)
}
function remaining(){return Math.max(0,Math.ceil((state.deadline-Date.now())/1000))}
function tick(){if(!state||state.result)return;const t=remaining();if(!t){finish("Time’s up!");return}const el=$("#time");if(el){el.textContent=t+"s left";el.classList.toggle("urgent",t<=10)}}
function sprintView(){
 const s=state;return bar(s.untimed?`Question ${s.index+1} of 5`:`<span class="interval">${icon("clock")}<b id="time">${remaining()}s left</b></span>`,s.score+" pts")+quiz(s.questions[s.index],"Slope challenge")
}
function matchView(){
 const s=state;return bar(`${s.matched.length} / 6 pairs · ${s.moves} turns`,s.score+" pts")+`<h2>Match an equation to its slope</h2><div class="tile-board">${s.tiles.map((c,i)=>{const matched=s.matched.includes(c.pair),face=matched||s.open.includes(i);return `<button class="flip ${matched?"matched":face?"revealed":""}" aria-label="${face?escapeHTML(c.text):"Flip card "+(i+1)}" data-action="flip" data-i="${i}" ${matched||face||s.open.length===2?"disabled":""}><span>${face?escapeHTML(c.text):"?"}</span></button>`}).join("")}</div>${feedback()}${s.open.length===2?action(s.matched.length===6?"See results":"Continue"):""}`
}
const lines=[[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
const won=(cells,side)=>lines.some(line=>line.every(i=>cells[i]===side));
function ticView(){
 const s=state;return bar("You play X · Computer plays O",s.score+" pts")+(s.pick!==null?quiz(s.questions[s.index],"Square "+(s.pick+1)):`<h2>Choose an open square</h2><div class="square-board">${s.cells.map((v,i)=>`<button class="square ${v==="O"?"bot":""}" data-action="square" data-i="${i}" aria-label="Square ${i+1}, ${v||"empty"}" ${v?"disabled":""}>${v||"·"}</button>`).join("")}</div>`)
}
const views={feud:feudView,jeopardy:jeopardyView,sprint:sprintView,match:matchView,tictac:ticView};
function gameView(){
 const s=state,g=byId[s.id];if(s.result){resultView();return}
 const shell=()=>`<section class="stage" >${back}<div class="pane"><span class="game-kicker">${g.tag}</span><h1>${g.name}</h1><div id="game-content"></div></div></section>`;
 if(!$("#game-content"))renderPage(shell());
 $("#game-content").innerHTML=views[s.id]();
}
function finish(title){
 const s=state;if(s.result)return;stopTimer();s.result=title;
 const old=records[s.id];records[s.id]={plays:(old?.plays||0)+1,best:old?Math.max(old.best,s.score):s.score,correct:(old?.correct||0)+s.correct};save("records",records);beep();resultView()
}
function resultView(){
 const s=state,g=byId[s.id];
 renderPage(`<section class="stage" >${back}<div class="pane result"><span class="cap">${g.name}</span><h1>${s.result}</h1><div class="scorecards">${scorecard(s.score,"Score")}${scorecard(s.id==="match"?s.moves:s.correct,s.id==="match"?"Turns":"Correct answers")}${scorecard(records[s.id].best,"Personal best")}</div><div class="actions">${action("Play again","replay")}<a class="btn secondary" href="#home">All games</a></div></div></section>`)
}
function answer(i){
 const s=state;if(s.feedback)return;if(s.id==="sprint"&&!s.untimed&&!remaining()){tick();return}
 const q=s.id==="jeopardy"?s.board[s.pick]:s.questions[s.index];s.chosen=q.options[i];const good=s.chosen===q.answer;
 s.attempts++;if(good)s.correct++;
 const value=s.id==="jeopardy"?q.level*100:10;s.score+=good?value:s.id==="jeopardy"?-value:0;
 s.feedback={title:good?"Correct! +"+value+" points":"The answer is "+q.answer+".",body:q.why};beep(good);gameView()
}
function guess(i){
 const s=state,r=s.rounds[s.round],v=s.choices[i];if(feudDone()||s.guessed.includes(v))return;
 s.guessed.push(v);s.attempts++;const good=r.correct.includes(v);if(good){s.correct++;s.score+=25}else s.strikes++;
 s.feedback={title:good?"On the board! +25 points":"Strike "+s.strikes+" of 3",body:r.why[v]};beep(good);gameView()
}
function flip(i){
 const s=state,c=s.tiles[i];if(s.open.length===2||s.matched.includes(c.pair)||s.open.includes(i))return;
 s.open.push(i);if(s.open.length===2){s.moves++;const good=s.tiles[s.open[0]].pair===c.pair;if(good){s.matched.push(c.pair);s.score+=10;s.correct++}s.feedback=good?{title:"Pair found! +10 points",body:c.why}:{title:"Try another pair",body:"In y = mx + b, look for the number multiplying x."};beep(good)}gameView()
}
function bot(cells){
 const empty=shuffle(cells.map((v,i)=>v?null:i).filter(i=>i!==null));
 for(const side of ["O","X"]){for(const i of empty){const test=cells.slice();test[i]=side;if(won(test,side))return i}}
 return empty.includes(4)?4:empty[0];
}
function next(){
 const s=state;
 if(s.id==="feud"){if(!feudDone())return;if(s.round===2){finish("Board complete!");return}s.round++;newFeudRound()}
 if(s.id==="jeopardy"){s.used.push(s.pick);s.pick=null;if(s.used.length===12){finish("Board complete!");return}}
 if(s.id==="sprint"){s.index++;if(s.index===(s.untimed?5:s.questions.length)){finish("Sprint complete!");return}}
 if(s.id==="match"){s.open=[];if(s.matched.length===6){s.score+=Math.max(0,18-s.moves)*2;finish("All pairs matched!");return}}
 if(s.id==="tictac"){
  if(s.chosen===s.questions[s.index].answer)s.cells[s.pick]="X";
  if(won(s.cells,"X")){s.score+=30;finish("Three in a row!");return}
  if(s.cells.every(Boolean)){finish("It’s a draw!");return}
  s.cells[bot(s.cells)]="O";if(won(s.cells,"O")){finish("Computer wins");return}
  if(s.cells.every(Boolean)){finish("It’s a draw!");return}s.pick=null;s.index++
 }
 s.feedback=null;gameView()
}
main.addEventListener("click",e=>{
 const b=e.target.closest("[data-action]");if(!b||b.disabled)return;const i=Number(b.dataset.i);
 switch(b.dataset.action){
 case "help":how();break;
 case "filter":filter=b.textContent;cards();break;
 case "quick":location.hash="game/"+shuffle(games)[0].id;break;
 case "start":start(location.hash.split("/")[1]);break;
 case "replay":intro(byId[state.id]);state=null;break;
 case "guess":guess(i);break;
 case "answer":answer(i);break;
 case "next":next();break;
 case "clue":state.pick=i;gameView();break;
 case "square":state.pick=i;gameView();break;
 case "flip":flip(i);break;
 }
});
route();
'''


ASSETS = {
    "/": ("text/html; charset=utf-8", PAGE.encode("utf-8")),
    "/style.css": ("text/css; charset=utf-8", STYLES.encode("utf-8")),
    "/arcade.js": ("text/javascript; charset=utf-8", ARCADE_JS.encode("utf-8")),
    "/floor.js": ("text/javascript; charset=utf-8", FLOOR_JS.encode("utf-8")),
}
ASSETS["/index.html"] = ASSETS["/"]


floor = FloorQueue()


def lan_urls(port):
    try:
        addresses = socket.getaddrinfo(socket.gethostname(), port, socket.AF_INET)
    except OSError:
        return []
    return sorted({f"http://{addr[4][0]}:{port}" for addr in addresses if not addr[4][0].startswith("127.")})


class ArcadeHandler(BaseHTTPRequestHandler):
    def respond(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, value, status=200):
        data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.respond(data, "application/json; charset=utf-8", status)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        route = urlsplit(self.path).path
        if route in ASSETS:
            content_type, data = ASSETS[route]
            self.respond(data, content_type)
        elif route == "/deck.json":
            self.send_json(make_deck())
        elif route == "/floor-clues.json":
            self.send_json(CLUES)
        elif route == "/api/floor/info":
            local_host = self.client_address[0] == "127.0.0.1"
            shared = self.server.server_address[0] == "0.0.0.0"
            urls = lan_urls(self.server.server_port) if local_host and shared else []
            self.send_json({"available": True, "lan": urls})
        else:
            self.send_json({"error": "Page not found"}, 404)

    def do_POST(self):
        routes = {"/api/floor/" + name: name for name in ("join", "state", "guess", "pass", "leave")}
        action = routes.get(urlsplit(self.path).path)
        if action is None:
            return self.send_json({"error": "Unknown action"}, 404)
        token = self.headers.get("X-Player-Token", "")
        if not re.fullmatch(r"[0-9a-f]{48}", token):
            return self.send_json({"error": "Missing session"}, 400)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 1024:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            if action == "guess" and (not isinstance(body.get("guess"), str) or len(body["guess"]) > 64):
                raise ValueError
        except (ValueError, UnicodeError):
            return self.send_json({"error": "Invalid game action"}, 400)
        self.send_json(floor.request(token, action, body))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve Slope Arcade")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), ArcadeHandler)
    display_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
    print(f"Slope Arcade is ready at http://{display_host}:{server.server_port}", flush=True)
    if args.host == "0.0.0.0":
        for url in lan_urls(server.server_port):
            print(f"Same Wi-Fi: {url}/#game/floor", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
