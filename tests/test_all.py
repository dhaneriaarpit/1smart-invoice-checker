import json, threading
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import pandas as pd, pytest
from src import llm
from src.chat import Message, find_price, find_start, parse_chat
from src.checker import check
from src.model import load, predict
from src.timeline import Store, read_deals

M = load(); D = date(2026, 3, 5)
say = lambda d, who, t: Message(datetime(2026, 3, d, 10), who, t)
deals = lambda msgs, items=("Steel Bolt",), **k: read_deals("V", msgs, list(items), lambda a, b: predict(M, a, b, items), **k)
def inv(day, qty=600, price=100, no="1"):
    return pd.DataFrame([dict(invoice_no=no, vendor="V", item="Steel Bolt", invoice_date=day, quantity=qty, unit_price=price, amount=qty * price)])

@pytest.mark.parametrize("t,p", [("₹1,250 per unit", 1250), ("Rs. 95 ok", 95), ("95/- final", 95), ("from ₹100 to ₹95", 95), ("₹95 instead of ₹100", 95), ("Send 500 pieces", None)])
def test_price(t, p): assert find_price(t)[0] == p
def test_two_prices_are_unclear(): assert find_price("₹95 or ₹98")[1] is False
@pytest.mark.parametrize("t,d", [("from 10 March", date(2026, 3, 10)), ("from March 10th", date(2026, 3, 10)), ("effective 10/03", date(2026, 3, 10)), ("from next month", date(2026, 4, 1)), ("ok", D)])
def test_start(t, d): assert find_start(t, D) == (d, True)
def test_year_rolls_over(): assert find_start("from 1 January", date(2026, 12, 20))[0] == date(2027, 1, 1)
def test_unreadable_start_is_flagged(): assert find_start("from Monday", D)[1] is False
def test_chat_formats():
    t = "05/03/2026, 10:15 am - Apex: Hello\nsecond line\n[05/03/26, 22:16:01] Me: Hi\nbroken"
    m = parse_chat(t); assert [x.sender for x in m] == ["Apex", "Me"] and "second line" in m[0].text and m[1].when.hour == 22

TALK = [say(1, "V", "As agreed, Steel Bolt will be ₹100."), say(5, "V", "OK, ₹95 is final for Steel Bolt from 10 March."),
        say(15, "Me", "Can you do ₹90 for Steel Bolt?"), say(15, "V", "Let me check and get back to you.")]
def test_example_from_the_plan():
    s = Store(); s.add(deals(TALK))
    assert s.price_on("V", "Steel Bolt", date(2026, 3, 9))["price"] == 100
    r = check(inv("2026-03-20"), s).iloc[0]
    assert (r.result, r.correct_amount, r.difference) == ("Overcharged", 57000, 3000)
def test_counter_offer():
    d = deals([say(1, "Me", "Can you do ₹90 for Steel Bolt?"), say(1, "V", "No, we cannot do that. Best I can do is ₹96."), say(2, "Me", "OK, done.")])
    assert [(x.price, x.status == "agreed") for x in d] == [(90, False), (96, True)]
def test_later_yes_wins():
    d = deals([say(1, "Me", "Is ₹90 possible for Steel Bolt?"), say(1, "V", "Let me check and get back to you."), say(3, "V", "Yes, confirmed.")])
    assert d[0].status == "agreed"
def test_big_change_needs_person():
    assert deals([TALK[0], say(5, "Me", "Can you do ₹50 for Steel Bolt?"), say(5, "V", "Yes, confirmed.")])[1].status == "review"
def test_unknown_item_needs_person():
    assert deals([say(1, "Me", "Can you do ₹50?"), say(1, "V", "Yes, confirmed.")], ("Steel Bolt", "Hinge"))[0].status == "review"
def test_waiting_then_person_decision_survives_reupload():
    msgs = [TALK[0], say(5, "Me", "Can you do ₹50 for Steel Bolt?"), say(5, "V", "Yes, confirmed.")]
    s = Store(); s.add(deals(msgs)); assert check(inv("2026-03-20"), s).result[0] == "Needs approval first"
    d = s.rows("review")[0]; s.decide(d["id"], True, "Steel Bolt", 50, d["start"]); s.add(deals(msgs))
    assert not s.rows("review") and check(inv("2026-03-20"), s).difference[0] == 30000
def test_duplicate_and_unknown():
    s = Store(); s.add(deals(TALK))
    assert list(check(pd.concat([inv("2026-03-20")] * 2), s).result) == ["Overcharged", "Duplicate"]
    assert check(inv("2026-02-01"), s).result[0] == "No agreed price found"
def test_sql_injection_is_only_text():
    s = Store(); s.add(deals(TALK)); assert s.price_on("V' OR '1'='1", "Steel Bolt", D) is None and len(s.rows()) == 3
def test_bad_invoice_file():
    with pytest.raises(ValueError): check(pd.DataFrame({"a": [1]}), Store())
def test_llm_price_always_needs_person():
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({"response": '{"price": 95}'}).encode())
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    read = lambda t: llm.read_price(t, url=f"http://127.0.0.1:{srv.server_port}/") if llm.looks_like_price(t) else None
    d = deals([say(1, "V", "Steel Bolt will be ninety five rupees each"), say(1, "Me", "Yes, confirmed.")], read_words=read)
    srv.shutdown(); assert d[0].price == 95 and d[0].status == "review"
def test_llm_off_is_safe(): assert llm.read_price("ninety rupees", url="http://127.0.0.1:9/") is None
def test_game_is_fair():
    from src.game import ROUNDS, new_game, scores
    wins = []
    for seed in range(40):
        g = new_game(M, seed)
        assert len(g) == ROUNDS and len({r["reply"] for r in g}) == ROUNDS and {r["truth"] for r in g} == {True, False}
        for r in g: r["you"] = r["truth"]
        s = scores(g); assert s["you"] == ROUNDS; wins.append(s["ai"])
    assert min(wins) < ROUNDS      # the AI is allowed to be wrong
    print("average AI score", sum(wins) / len(wins))
def test_colours_and_excel():
    from io import BytesIO
    from openpyxl import load_workbook
    from src.checker import to_excel
    s = Store(); s.add(deals(TALK))          # agreed price on 20 March is ₹95
    rows = [inv("2026-03-20", 600, 100, "big%"), inv("2026-03-20", 1000, 97, "small"), inv("2026-03-20", 5000, 96, "bigmoney"),
            inv("2026-03-20", 10, 95, "ok"), inv("2026-03-20", 10, 95, "ok"), inv("2026-02-01", 1, 9, "=1+1"), inv("2026-03-20", 10, 90, "less")]
    r = check(pd.concat(rows), s)
    assert list(r.risk) == ["Red", "Yellow", "Red", "Green", "Red", "Yellow", "Yellow"]
    ws = load_workbook(BytesIO(to_excel(r))).active
    assert ws["A2"].fill.fgColor.rgb.endswith("F8C9D3") and ws["A7"].value == "'=1+1" and ws["A7"].data_type == "s"
def test_batch_model_gives_same_deals():
    from src.model import predict_many
    from src.timeline import read_deals_fast
    items = ["Steel Bolt"]
    strip = lambda ds: [(d.price, d.start, d.status, round(d.confidence, 6), d.reply) for d in ds]
    assert strip(read_deals_fast("V", TALK, items, lambda p: predict_many(M, p, items))) == strip(deals(TALK))
def test_late_yes_is_ignored():
    late = Message(datetime(2026, 5, 20, 10), "V", "Yes, confirmed.")
    assert deals([say(1, "Me", "Is ₹90 possible for Steel Bolt?"), late])[0].status != "agreed"
def test_two_lakh_invoices_fast_and_correct():
    import time
    from src.evaluate import run
    from src.make_big import big
    store, _ = run(lambda a, b: predict(M, a, b), person=True)
    df, extra = big(200_000)
    t = time.time(); r = check(df, store); took = time.time() - t
    assert ((r.result == "Overcharged") == (extra > 0)).all() and (r.difference.clip(lower=0) - extra).abs().max() < .01
    assert took < 20

def test_indian_dates():
    from src.checker import read_dates
    d = read_dates(pd.Series(["05/04/2026", "2026-04-05", "5-4-26", "05.04.2026", "5 Apr 2026", "2026-04-05 00:00:00", "04/25/2026", "hello", "46117"]))
    assert list(d[:6] == pd.Timestamp("2026-04-05")) == [True] * 6 and d[6:].isna().all()
def test_repeated_bill_money_and_multi_item_bill():
    s = Store(); s.add(deals(TALK))
    same = pd.concat([inv("20/03/2026", 100, 95, "A")] * 2)
    r = check(same, s); assert list(r.claim) == [0, 9500] and r.risk[1] == "Red"
    two = pd.concat([inv("20/03/2026", 100, 95, "A"), inv("20/03/2026", 100, 95, "A").assign(item="Hinge")])
    assert "Duplicate" not in set(check(two, s).result)
def test_visitors_do_not_share_data():
    from streamlit.testing.v1 import AppTest
    a, b = AppTest.from_file("../app.py", default_timeout=60).run(), AppTest.from_file("../app.py", default_timeout=60).run()
    assert not a.exception and not b.exception and len(a.session_state.bills) == 200
    next(x for x in a.button if x.label == "Delete all data in the app").click().run()
    b.run(); assert not a.exception and a.session_state.bills is None and len(b.session_state.bills) == 200
