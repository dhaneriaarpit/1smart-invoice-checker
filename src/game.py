"""You vs AI: guess if the price was agreed. Uses test chats the model never saw in training."""
import random
import pandas as pd
import streamlit as st
from . import ui
from .evaluate import keyword
from .generate_data import DATA
from .model import predict

ROUNDS = 5

def new_game(model, seed=None):
    """Pick chats at random, not by whether the AI gets them right, so the match is fair."""
    rng = random.Random(seed)
    t = pd.read_csv(DATA / "messages_test.csv", keep_default_na=False)
    t = t[t.reply.str.len() > 8].sample(frac=1, random_state=rng.randrange(10**6)).drop_duplicates("reply")
    yes = rng.choice([2, 3])
    pick = pd.concat([t[t.label == "agreed"].head(yes), t[t.label != "agreed"].head(ROUNDS - yes)]).to_dict("records")
    rng.shuffle(pick)
    for r in pick:
        label, conf = predict(model, r["price_message"], r["reply"])
        r.update(truth=r["label"] == "agreed", ai=label == "agreed", conf=conf, words=keyword(r["price_message"], r["reply"])[0] == "agreed", you=None)
    return pick

def scores(game):
    done = [r for r in game if r["you"] is not None]
    return {k: sum(r[k] == r["truth"] for r in done) for k in ("you", "ai", "words")}

def board(s):
    box = lambda c, n, v: f'<div class="card" style="background:{c}"><span>{n}</span><b>{v}</b></div>'
    return '<div class="cards three">' + box("#C8234F", "You", s["you"]) + box("#2F4BC7", "AI model", s["ai"]) + box("#5F698C", "Keyword search", s["words"]) + "</div>"

@st.fragment
def play(model):
    if "game" not in st.session_state:
        st.session_state.game, st.session_state.turn = new_game(model), 0
    game, turn = st.session_state.game, st.session_state.turn
    if turn >= ROUNDS:
        s = scores(game)
        st.subheader("You beat the AI!" if s["you"] > s["ai"] else "It's a tie!" if s["you"] == s["ai"] else "The AI wins this time")
        st.html(board(s))
        st.write(f"You read {ROUNDS} chats. A business can have hundreds every month, and one wrong price repeats on every bill after it.")
        if st.button("Play again", type="primary"):
            del st.session_state.game; st.rerun(scope="fragment")
        return
    r = game[turn]
    st.subheader("Was this price agreed?")
    st.caption(f"Chat {turn + 1} of {ROUNDS}. Can you read a deal better than the AI?")
    a, b = st.columns([3, 2], gap="large")
    a.html(f'<div class="chat big">{ui.bubbles(r["price_message"], r["reply"])}</div>')
    with b:
        if r["you"] is None:
            for text, value in (("Yes, it is a deal", True), ("No, not agreed yet", False)):
                if st.button(text, key=f"g{turn}{value}", width="stretch", type="primary" if value else "secondary"):
                    r["you"] = value; st.rerun(scope="fragment")
        else:
            say = lambda v: "Deal" if v else "Not agreed"
            line = lambda n, v, extra="": f'<div class="ans {"ok" if v == r["truth"] else "no"}"><b>{n}</b><span>{say(v)}{extra}</span><i>{"✓ Right" if v == r["truth"] else "✕ Wrong"}</i></div>'
            st.html(f'<div class="head">Correct answer: {say(r["truth"])}</div>' + line("You", r["you"]) + line("AI model", r["ai"], f", {r['conf']:.0%} sure") + line("Keyword search", r["words"]))
            if r["conf"] < .75: st.caption("The AI was not sure here. In real use it would ask a person.")
            if st.button("See the result" if turn == ROUNDS - 1 else "Next chat", type="primary", width="stretch"):
                st.session_state.turn += 1; st.rerun(scope="fragment")
    if any(x["you"] is not None for x in game): st.html(board(scores(game)))
