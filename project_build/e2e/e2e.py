"""End-to-end bug test against the running app in stub mode (typed voice). Each scenario = fresh guest."""
import os, re, sys, traceback
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("E2E_BASE", "http://localhost:5173")
results = []


class Run:
    def __init__(self, browser, name):
        self.name = name
        self.ctx = browser.new_context(viewport={"width": 420, "height": 860})
        self.page = self.ctx.new_page()
        self.reqs = []
        self.errors = []
        self.page.on("request", lambda r: self.reqs.append((r.method, r.url.split(BASE)[-1])) if "/api/" in r.url else None)
        self.page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        self.page.on("console", lambda m: self.errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)

    def count(self, method, path_re):
        return sum(1 for m, p in self.reqs if m == method and re.search(path_re, p))

    def start(self):
        p = self.page
        p.goto(BASE)
        p.get_by_role("button", name="English").click()
        p.get_by_role("button", name="Not now, use buttons").click()
        expect(p.get_by_role("button", name="Tap and talk").first).to_be_visible()
        return p

    def say(self, text):
        """In stub mode the mic is a text box. Opens it if needed."""
        p = self.page
        p.wait_for_timeout(450)
        box = p.get_by_label("Type what you would say (test mode)")
        if not box.is_visible():
            p.locator(".overlay").get_by_role("button", name="Tap and talk").click()
        box.fill(text)
        p.get_by_role("button", name="Send").click()

    def reply(self):
        r = self.page.locator(".reply")
        expect(r).to_have_text(re.compile(r"^(?!⏳)\S"), timeout=10000)  # a real reply, not empty or "One moment"
        self.page.wait_for_timeout(450)  # a human reads before tapping (and the 400 ms double-tap guard)
        return r.inner_text()


def scenario(fn):
    def wrapped(browser):
        run = Run(browser, fn.__name__)
        try:
            fn(run)
            ok = not run.errors
            results.append((fn.__name__, "PASS" if ok else "FAIL", "; ".join(run.errors)[:400]))
        except Exception as e:
            shot = f"fail_{fn.__name__}.png"
            try: run.page.screenshot(path=shot)
            except Exception: pass
            results.append((fn.__name__, "FAIL", f"{type(e).__name__}: {(str(e).splitlines() or [repr(e)])[0][:300]} | errors={run.errors[:3]} | shot={shot}"))
        finally:
            run.ctx.close()
    return wrapped


@scenario
def first_launch_double_tap_makes_one_guest(run):
    p = run.page
    p.goto(BASE)
    p.get_by_role("button", name="English").dblclick()
    p.get_by_role("button", name="Not now, use buttons").click()
    p.wait_for_timeout(500)
    assert run.count("POST", r"/api/guest$") == 1, run.reqs


@scenario
def voice_save_no_autolisten_then_double_undo(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 200 for milk")
    r = run.reply()
    assert "200" in r and "save" in r.lower(), r
    p.wait_for_timeout(300)
    assert not p.get_by_label("Type what you would say (test mode)").is_visible(), "mic auto-opened at confirm"
    p.get_by_role("button", name="YES, SAVE").dblclick()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.wait_for_timeout(500)
    assert not p.get_by_label("Type what you would say (test mode)").is_visible(), "mic auto-opened after save"
    assert run.count("POST", r"/api/expenses$") == 1, run.reqs
    p.get_by_role("button", name="UNDO").dblclick()
    expect(p.locator(".reply")).to_have_text("Removed. Nothing was saved.")
    assert run.count("DELETE", r"/api/expenses/") == 1, run.reqs


@scenario
def correction_at_confirm(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 200 for milk")
    run.reply()
    run.say("No, I paid 500 for milk")
    r = run.reply()
    assert "500" in r and "200" not in r, r


@scenario
def big_amount_double_yes_saves_once(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 20000 for rent")
    run.reply()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".reply")).to_contain_text("Is that right", timeout=5000)
    p.get_by_role("button", name="YES, SAVE").dblclick()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.wait_for_timeout(500)
    assert run.count("POST", r"/api/expenses$") == 1, run.reqs
    assert not p.get_by_label("Type what you would say (test mode)").is_visible(), "mic open after big save"


@scenario
def question_mid_entry_keeps_draft(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I bought groceries")
    assert "How much" in run.reply(), run.reply()
    run.say("How much did I spend this month?")
    run.reply()
    run.say("500")
    r = run.reply()
    assert "500" in r and "save" in r.lower(), r


@scenario
def two_failures_open_touch_form(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("blah blah blah")
    run.reply()
    run.say("blah blah blah")
    expect(p.get_by_label("How much was it?")).to_be_visible(timeout=5000)


@scenario
def voice_settleup_change_prefills_people(run):
    p = run.start()
    p.get_by_role("button", name="People").click()
    p.get_by_label("Add a person").fill("Ravi")
    p.get_by_role("button", name="Add").click()
    expect(p.get_by_text("Ravi").first).to_be_visible()
    p.get_by_role("button", name="Home").click()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("Ravi paid me back 200")
    r = run.reply()
    assert "200" in r, r
    p.get_by_role("button", name="NO, CHANGE IT").click()
    expect(p.get_by_role("heading", name=re.compile("Ravi"))).to_be_visible()
    assert p.get_by_label("How much was it?").input_value() == "200"
    p.get_by_role("button", name="Save").dblclick()
    p.wait_for_timeout(800)
    assert run.count("POST", r"/api/settlements$") == 1, run.reqs


@scenario
def touch_form_double_save_once(run):
    p = run.start()
    p.get_by_role("button", name="Use buttons instead").click()
    p.get_by_label("How much was it?").fill("300")
    p.get_by_role("button", name="Next").click()
    p.get_by_role("button", name="Food").click()
    p.get_by_role("button", name="Just me").click()
    p.get_by_role("button", name="YES, SAVE").dblclick()
    expect(p.get_by_role("status")).to_have_text("Saved.")
    expect(p.locator(".overlay")).to_have_count(0, timeout=5000)
    assert run.count("POST", r"/api/expenses$") == 1, run.reqs


@scenario
def touch_form_category_change_drops_spoken_item(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 200 for milk")
    run.reply()
    p.get_by_role("button", name="NO, CHANGE IT").click()
    p.get_by_role("button", name="Next").click()
    p.get_by_role("button", name="Bills").click()
    p.get_by_role("button", name="Just me").click()
    t = p.locator(".summary").inner_text()
    assert "milk" not in t.lower(), t


@scenario
def history_double_delete_no_error(run):
    p = run.start()
    p.get_by_role("button", name="Use buttons instead").click()
    p.get_by_label("How much was it?").fill("50")
    p.get_by_role("button", name="Next").click()
    p.get_by_role("button", name="Travel").click()
    p.get_by_role("button", name="Just me").click()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".overlay")).to_have_count(0, timeout=5000)
    p.get_by_role("button", name="History").click()
    p.get_by_role("button", name="Delete").first.click()
    p.get_by_role("button", name="Yes, delete").dblclick()
    expect(p.get_by_text("Nothing saved yet.")).to_be_visible()
    assert run.count("DELETE", r"/api/expenses/") == 1, run.reqs
    assert p.locator(".error").count() == 0, p.locator(".error").all_inner_texts()


@scenario
def settings_rapid_language_last_wins(run):
    p = run.start()
    p.get_by_role("button", name="Settings").click()
    p.get_by_role("button", name="हिन्दी").click()
    p.get_by_role("button", name="English").click()
    p.wait_for_timeout(1500)
    expect(p.get_by_role("heading", name="Settings")).to_be_visible()
    p.reload()
    expect(p.get_by_role("heading", name="Settings").or_(p.get_by_role("button", name="Settings"))).to_be_visible()
    assert p.evaluate("JSON.parse(localStorage.vm_settings).language") == "en-IN"


@scenario
def family_link_create_view_revoke(run):
    p = run.start()
    p.get_by_role("button", name="Settings").click()
    p.get_by_role("button", name="Make a link").click()
    url = p.locator(".url").inner_text()
    v = run.ctx.new_page()
    v.goto(url)
    expect(v.get_by_role("heading", name=re.compile("Money records"))).to_be_visible()
    p.get_by_role("button", name="Turn off the link").click()
    expect(p.get_by_role("button", name="Make a link")).to_be_visible()
    v.reload()
    expect(v.get_by_text("This link is not working.")).to_be_visible()


@scenario
def offline_save_then_flush_once(run):
    p = run.start()
    run.ctx.set_offline(True)
    p.get_by_role("button", name="Use buttons instead").click()
    p.get_by_label("How much was it?").fill("75")
    p.get_by_role("button", name="Next").click()
    p.get_by_role("button", name="Health").click()
    p.get_by_role("button", name="Just me").click()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.get_by_role("status").filter(has_text="Saved on this phone")).to_be_visible()
    expect(p.locator(".overlay")).to_have_count(0, timeout=5000)
    run.ctx.set_offline(False)
    p.wait_for_timeout(2000)
    assert p.evaluate("JSON.parse(localStorage.vm_queue || '[]').length") == 0
    p.get_by_role("button", name="History").click()
    expect(p.locator(".entry")).to_have_count(1)
    run.errors[:] = [e for e in run.errors if "ERR_INTERNET_DISCONNECTED" not in e and "Failed to load resource" not in e]


@scenario
def offline_tap_and_talk_opens_form(run):
    p = run.start()
    run.ctx.set_offline(True)
    p.wait_for_timeout(300)
    p.get_by_role("button", name="Tap and talk").click()
    expect(p.get_by_label("How much was it?")).to_be_visible()
    run.errors[:] = [e for e in run.errors if "Failed to load resource" not in e]


@scenario
def close_while_thinking_no_errors(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 200 for milk")
    p.get_by_role("button", name="Close").click()
    p.wait_for_timeout(1500)
    expect(p.locator(".overlay")).to_have_count(0)


@scenario
def bad_token_goes_to_first_launch(run):
    p = run.start()
    p.evaluate("localStorage.vm_token = 'garbage'; localStorage.removeItem('vm_settings')")
    p.reload()
    expect(p.get_by_role("button", name="English")).to_be_visible(timeout=5000)
    run.errors[:] = [e for e in run.errors if "401" not in e]


@scenario
def empty_send_does_nothing(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    p.get_by_role("button", name="Send").click()
    p.wait_for_timeout(300)
    assert run.count("POST", r"/api/voice$") == 0


@scenario
def mic_tap_twice_on_home_one_dialog(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").dblclick()
    p.wait_for_timeout(300)
    expect(p.locator(".overlay")).to_have_count(1)


@scenario
def touch_amount_validation(run):
    p = run.start()
    p.get_by_role("button", name="Use buttons instead").click()
    box = p.get_by_label("How much was it?")
    box.fill("12.345abc")
    assert box.input_value() == "12.34", box.input_value()
    box.fill("0")
    p.get_by_role("button", name="Next").click()
    expect(p.get_by_role("alert")).to_contain_text("more than")


@scenario
def shared_expense_balance_shows_on_people(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 500 for groceries with Ravi")
    r = run.reply()
    assert "Ravi owes you 250" in r, r
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.get_by_role("button", name="Close").click()
    p.get_by_role("button", name="People").click()
    expect(p.get_by_text("owes you ₹250")).to_be_visible()


@scenario
def home_sentence_updates_after_save(run):
    p = run.start()
    before = p.locator("h1.sentence").inner_text()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 200 for milk")
    run.reply()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.get_by_role("button", name="Close").click()
    expect(p.locator("h1.sentence")).not_to_have_text(before)
    expect(p.locator(".entries .entry")).to_have_count(1)


def add_touch(p, amount, cat):
    p.get_by_role("button", name="Use buttons instead").click()
    p.get_by_label("How much was it?").fill(amount)
    p.get_by_role("button", name="Next").click()
    p.get_by_role("button", name=cat).click()
    p.get_by_role("button", name="Just me").click()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".overlay")).to_have_count(0, timeout=5000)


@scenario
def double_tap_next_does_not_pick_category(run):
    p = run.start()
    p.get_by_role("button", name="Use buttons instead").click()
    p.get_by_label("How much was it?").fill("40")
    p.get_by_role("button", name="Next").dblclick()
    expect(p.get_by_role("heading", name="What was it for?")).to_be_visible()


@scenario
def history_double_tap_delete_still_asks(run):
    p = run.start()
    for a in ("10", "20", "30"):
        add_touch(p, a, "Food")
    p.get_by_role("button", name="History").click()
    for i in range(3):
        btns = p.get_by_role("button", name="Delete")
        if btns.count() > i:
            btns.nth(i).dblclick()
            p.wait_for_timeout(300)
            if p.get_by_role("button", name="No, keep it").is_visible():
                p.get_by_role("button", name="No, keep it").click()
    assert run.count("DELETE", r"/api/") == 0, run.reqs


@scenario
def people_double_tap_paid_back_still_asks(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("I paid 500 for groceries with Ravi")
    run.reply()
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.get_by_role("button", name="Close").click()
    p.get_by_role("button", name="People").click()
    p.get_by_role("button", name="Paid back").dblclick()
    p.wait_for_timeout(500)
    assert run.count("POST", r"/api/settlements$") == 0, run.reqs


@scenario
def settle_reason_shows_on_person_details(run):
    p = run.start()
    p.get_by_role("button", name="Tap and talk").click()
    run.say("Ravi paid me back 300 for dinner")
    expect(p.locator(".reply")).to_contain_text("for dinner", timeout=8000)
    p.get_by_role("button", name="YES, SAVE").click()
    expect(p.locator(".reply")).to_have_text("Saved.")
    p.get_by_role("button", name="Close").click()
    p.get_by_role("button", name="People").click()
    p.get_by_role("button", name="Details").click()
    expect(p.get_by_text("“dinner”")).to_be_visible()
    p.get_by_role("button", name="⬅️ Back", exact=True).click()
    p.get_by_role("button", name="Paid back").click()
    p.get_by_label("What was it for?").fill("movie tickets")
    p.get_by_label("How much").fill("100")
    p.get_by_role("button", name="Save").click()
    p.get_by_role("button", name="Details").click()
    expect(p.get_by_text("“movie tickets”")).to_be_visible()
    assert run.count("GET", r"/api/history\?person_id=") >= 2, run.reqs


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", slow_mo=450)
    only = sys.argv[1:]
    for name, fn in list(globals().items()):
        if callable(fn) and getattr(fn, "__name__", "") == "wrapped" and (not only or name in only):
            fn(browser)
    browser.close()

for name, status, info in results:
    print(f"{status}  {name}  {info}")
print(f"\n{sum(s == 'PASS' for _, s, _ in results)}/{len(results)} passed")
