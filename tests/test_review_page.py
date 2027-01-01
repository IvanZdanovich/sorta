"""The review page in a real browser. Needs the "dev" extra and a Chromium: playwright install chromium

PYTHONPATH=src uv run --no-project --with '.[dev]' python -m unittest tests.test_review_page
"""
import importlib.util
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from sorta import analyze, extract, faces, folder_job, llama, llm, names, organize, rules, safety, scan, server
from sorta import db as store

HAVE_PLAYWRIGHT = all(importlib.util.find_spec(name) for name in ("playwright", "axe_playwright_python"))
WIDE, NARROW = {"width": 1280, "height": 800}, {"width": 390, "height": 800}


@unittest.skipUnless(HAVE_PLAYWRIGHT, 'needs the "dev" extra')
class PageTest(unittest.TestCase):
    """Each test gets its own library, analyzed with rules only, its own server and its own browser window."""

    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        running = sync_playwright().start()
        cls.addClassCleanup(running.stop)
        # SORTA_TEST_BROWSER=chrome uses the installed Chrome instead of Playwright's own Chromium
        cls.browser = running.chromium.launch(channel=os.environ.get("SORTA_TEST_BROWSER"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src, self.lib = self.root / "in", self.root / "lib"
        self.src.mkdir()
        self.db = store.connect(self.lib / ".sorta")
        self.addCleanup(self.db.close)
        off = mock.patch.object(faces, "ready", return_value=False)
        off.start()
        self.addCleanup(off.stop)

    def add(self, count, word="Invoice", **fields):
        """Files with a known order: 'Invoice 000' is the newest, so it comes first."""
        for n in range(count):
            (self.src / f"{word} {n:03}.txt").write_text(f"{word} number {n:03} ACME GmbH, 420 EUR")
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        for n in range(count):
            file_id = self.row(f"{word} {n:03}")["id"]
            day = str(date(2024, 12, 31) - timedelta(days=n))
            store.update(self.db, file_id, **{"date": day, "title": f"{word} {n:03}", **fields})
            store.reindex(self.db, file_id)
        self.db.commit()

    def open(self, size=WIDE, path="", **context):
        srv, self.url = server.make_server(self.lib)
        self.server = srv
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        window = self.browser.new_context(viewport=size, **context)
        self.addCleanup(window.close)
        window.set_default_timeout(5000)
        self.page = window.new_page()
        self.problems = []
        self.page.on("pageerror", lambda e: self.problems.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.problems, []))
        self.page.goto(self.url)
        if path:  # the link with the token always opens the first page
            self.page.goto(self.url.split("?")[0] + "?" + path)
        self.page.wait_for_selector("#nav button", state="attached")
        return self.page

    def button(self, name, within=None):
        return (within or self.page).get_by_role("button", name=name, exact=True)

    def list(self, name):
        self.page.locator("#nav button", has_text=name).first.click()
        self.expect_text("#view-title", name)

    def list_pane(self, name):
        self.page.locator("#nav button", has_text=name).first.click()
        self.expect_text("#nav button[aria-current=page]", name)

    def side(self, name):
        """Open a setup panel from the sidebar."""
        self.page.locator("#nav button", has_text=name).first.click()
        self.expect_text("#side-title", name.split(" (")[0])

    def approve_confident(self):
        self.page.locator("#confident").click()
        self.page.locator("dialog button.main").click()

    def select(self, title):
        """Open an item, and wait until its details are the ones shown."""
        self.page.locator(".card", has_text=title).click()
        self.expect_title(title)

    def expect_title(self, title):
        from playwright.sync_api import expect
        expect(self.page.locator("#f-title")).to_have_value(title)

    def expect_text(self, selector, text):
        from playwright.sync_api import expect
        expect(self.page.locator(selector)).to_contain_text(text)

    def statuses(self):
        return {r["name"][:-4]: r["status"] for r in self.db.execute("SELECT name, status FROM files")}

    def count(self, status):
        return list(self.statuses().values()).count(status)

    def row(self, title):
        return self.db.execute("SELECT * FROM files WHERE name=?", (title + ".txt",)).fetchone()

    def answer(self, accept):
        """Answer the next question of the page, and keep what it asked."""
        self.asked = []

        def reply(dialog):
            self.asked.append(dialog.message)
            dialog.accept() if accept else dialog.dismiss()
        self.page.once("dialog", reply)


class LostWorkTest(PageTest):
    def file_two_batches(self):
        self.add(2)
        for title in ("Invoice 000", "Invoice 001"):
            self.db.execute("UPDATE files SET status='approved' WHERE title=?", (title,))
            self.db.commit()
            organize.apply(self.db, self.lib)

    def test_double_click_on_undo_reverses_one_operation(self):
        self.file_two_batches()
        page = self.open()
        box = self.page.locator("#undo").bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.click(x, y)
        page.wait_for_timeout(300)
        page.mouse.click(x, y)
        page.wait_for_timeout(1000)
        self.assertEqual(self.statuses(), {"Invoice 000": "applied", "Invoice 001": "approved"})
        self.page.locator("#undo").click()  # a deliberate second undo still works
        self.expect_text("#msg", "1 ")
        page.wait_for_selector("#undo:disabled")
        page.wait_for_timeout(200)
        self.assertEqual(self.count("applied"), 0)

    def test_buttons_send_nothing_while_their_request_runs(self):
        self.add(2, status="approved")
        page = self.open(path="queue=approved")
        self.button("Copy 2 items to library").wait_for()
        sent = []
        page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
        page.route("**/api/apply", lambda route: (page.wait_for_timeout(400), route.continue_()))
        page.evaluate("document.getElementById('apply').click();document.getElementById('apply').click()")
        self.assertTrue(page.locator("#apply").is_disabled())
        self.expect_text("#msg", "2 copied")
        self.assertEqual(len(sent), 1)

    def test_undo_during_another_change_waits_without_a_stuck_message(self):
        self.file_two_batches()
        self.add(1, "Letter")
        page = self.open()
        self.select("Letter 000")
        page.route(re.compile(r"/api/files/\d+$"), lambda route: (time.sleep(0.4), route.continue_()))
        page.evaluate("document.getElementById('approve').click();document.getElementById('undo').click()")
        page.wait_for_timeout(1500)
        self.assertEqual(page.locator("#msg").text_content(), "")
        self.assertEqual((self.count("applied"), self.count("approved")), (2, 1))
        self.assertTrue(self.page.locator("#undo").is_enabled())

    def test_unsaved_title_is_kept_unless_the_user_agrees(self):
        self.add(3, confidence="high")
        self.db.execute("UPDATE files SET status='approved' WHERE title='Invoice 002'")
        self.db.commit()
        page = self.open()
        self.select("Invoice 000")
        for name in ("#confident", "#next button"):
            page.locator("#f-title").fill("My own title")
            self.answer(accept=False)
            page.locator(name).click()
            self.assertEqual(len(self.asked), 1, name)
            self.expect_title("My own title")
        self.assertEqual(self.count("approved"), 1)
        self.answer(accept=True)
        page.locator("#next button").click()
        self.expect_text("#view-title", "Approved")
        self.select("Invoice 002")
        page.locator("#f-title").fill("My own title")
        self.answer(accept=False)
        self.button("Copy 1 item to library").click()
        self.expect_title("My own title")
        self.assertEqual(self.count("applied"), 0)
        self.answer(accept=True)
        self.button("Copy 1 item to library").click()
        self.expect_text("#msg", "1 copied")
        self.assertEqual(self.count("applied"), 1)

    def test_reload_warns_only_while_there_are_edits(self):
        self.add(1)
        page = self.open()
        self.select("Invoice 000")
        page.reload()  # would stop at a question that nobody answers
        self.select("Invoice 000")
        page.locator("#f-title").fill("My own title")
        kinds = []
        page.once("dialog", lambda d: (kinds.append(d.type), d.accept()))
        page.reload()
        self.assertEqual(kinds, ["beforeunload"])

    def test_typed_tag_is_stored_on_approve_and_counts_as_an_edit(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-newtag").press_sequentially("org:big co")
        self.answer(accept=False)
        page.locator(".card", has_text="Invoice 001").click()
        self.assertEqual(len(self.asked), 1)
        self.button("Approve").click()
        self.expect_title("Invoice 001")
        self.assertIn(("org", "big-co"), store.get_tags(self.db, self.row("Invoice 000")["id"]))
        self.assertEqual(self.row("Invoice 000")["status"], "approved")

    def test_holding_a_key_approves_one_item_but_steps_through_many(self):
        self.add(5)
        page = self.open()
        self.select("Invoice 000")
        page.locator(".card.on").focus()
        for _ in range(6):
            page.keyboard.down("a")
            page.wait_for_timeout(60)
        page.keyboard.up("a")
        self.expect_title("Invoice 001")
        self.assertEqual(self.count("approved"), 1)
        for _ in range(3):
            page.keyboard.down("j")
            page.wait_for_timeout(60)
        page.keyboard.up("j")
        self.expect_title("Invoice 004")

    def test_a_double_click_on_approve_decides_about_one_item(self):
        self.add(4)
        page = self.open()
        self.select("Invoice 000")
        box = page.locator("#approve").bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.click(x, y)
        page.wait_for_timeout(300)
        page.mouse.click(x, y)
        page.wait_for_timeout(700)
        self.assertEqual(self.count("approved"), 1)
        self.expect_title("Invoice 001")
        self.assertEqual(page.evaluate("document.activeElement.id"), "approve")
        page.mouse.click(x, y)  # a deliberate second approval still works
        self.expect_title("Invoice 002")
        self.assertEqual(self.count("approved"), 2)


class NavigationTest(PageTest):
    def focused(self):
        return self.page.evaluate("(document.activeElement.querySelector('strong')||document.activeElement).textContent")

    def shown(self):
        return self.page.locator(".card").count()

    def expect_shown(self, count):
        from playwright.sync_api import expect
        expect(self.page.locator(".card")).to_have_count(count)

    def test_search_offers_matches_from_other_queues(self):
        self.add(2)
        self.add(1, "Zebra", status="approved")
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size)
                page.locator("#q").fill("zebra")
                self.expect_text("#grid", "Nothing in To review. 1 match in all items")
                self.button("Show all matches").click()
                self.expect_shown(1)
                self.expect_text(".card", "Zebra 000")
                page.locator("#q").fill("walrus")
                self.expect_text("#grid", "Nothing matches")
                self.assertEqual(self.button("Show all matches").count(), 0)

    def test_narrow_details_open_over_the_list_and_back_returns_to_the_card(self):
        self.add(60)
        page = self.open(NARROW)
        card = page.locator(".card", has_text="Invoice 040")
        card.scroll_into_view_if_needed()
        before = page.evaluate("scrollY")
        self.assertGreater(before, 1000)
        card.click()
        self.expect_title("Invoice 040")
        self.assertTrue(page.evaluate("(() => {const r=document.getElementById('detail').getBoundingClientRect();"
                                      "return r.top===0&&r.height===innerHeight&&r.width===innerWidth})()"))
        self.assertTrue(page.evaluate("document.getElementById('detail').contains(document.activeElement)"))
        for _ in range(40):  # focus never reaches the covered list
            page.keyboard.press("Tab")
            self.assertFalse(page.evaluate("!!document.activeElement.closest('header,nav,main')"))
        page.locator("#f-title").fill("Changed")
        self.answer(accept=False)
        self.button("Back").click()
        self.assertEqual(len(self.asked), 1)
        self.answer(accept=True)
        self.button("Back").click()
        self.assertFalse(page.locator("#detail").is_visible())
        self.assertEqual((page.evaluate("scrollY"), self.focused()), (before, "Invoice 040"))
        card.click()
        self.expect_title("Invoice 040")
        self.button("Approve").click()
        self.expect_title("Invoice 041")
        self.assertTrue(page.locator("#detail").is_visible())
        page.set_viewport_size(WIDE)  # turning a tablet must not leave the list dead
        page.locator(".card", has_text="Invoice 042").click()
        self.expect_title("Invoice 042")

    def test_narrow_last_item_returns_to_the_list(self):
        self.add(1)
        page = self.open(NARROW)
        self.select("Invoice 000")
        self.button("Approve").click()
        self.expect_text("#grid", "Nothing left to review")
        self.assertFalse(page.locator("#detail").is_visible())
        page.locator("#q").fill("x")

    def test_long_list_keeps_its_place_after_an_action(self):
        self.add(130)
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size)
                self.button("Show more").click()
                self.expect_shown(120)
                first, second = ("Invoice 090", "Invoice 091") if size is WIDE else ("Invoice 091", "Invoice 092")
                self.select(first)
                where = "document.querySelector('main').scrollTop+scrollY"
                before = page.evaluate(where)
                self.button("Approve").click()
                self.expect_title(second)
                self.expect_shown(120)
                self.assertLess(abs(page.evaluate(where) - before), 250)
                self.expect_text(".card.on", second)

    def test_opening_a_card_by_keyboard_keeps_focus_on_it(self):
        self.add(4)
        page = self.open()
        page.locator(".card", has_text="Invoice 001").focus()
        page.evaluate("window.sameCard=document.activeElement")
        page.keyboard.press("Enter")
        self.expect_title("Invoice 001")
        self.assertTrue(page.evaluate("document.activeElement===window.sameCard"))
        self.assertEqual(page.locator(".card[aria-pressed=true]").count(), 1)
        page.keyboard.press("a")
        self.expect_title("Invoice 002")
        self.assertEqual(self.focused(), "Invoice 002")
        page.keyboard.press("j")
        self.expect_title("Invoice 003")
        self.assertEqual(self.focused(), "Invoice 003")

    def test_approving_with_the_button_keeps_focus_on_the_button(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
        self.button("Approve").focus()
        page.keyboard.press("Enter")
        self.expect_title("Invoice 001")
        self.assertEqual(self.focused(), "Approve")

    def test_show_more_stays_hidden_while_a_pane_is_open(self):
        self.add(70, confidence="high")
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size)
                self.assertTrue(self.button("Show more").is_visible())
                if size is NARROW:
                    self.button("Menu").click()
                page.locator("#nav button", has_text="Start").click()
                self.expect_text("#people", "Choose a folder")
                page.evaluate("refresh()")
                page.wait_for_timeout(300)
                self.assertFalse(self.button("Show more").is_visible())
                self.db.execute("UPDATE files SET status='analyzed'")
                self.db.commit()

    def test_reload_keeps_queue_search_and_order_without_the_token(self):
        self.add(3, status="approved")
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size)
                if size is NARROW:
                    self.button("Menu").click()
                page.locator("#nav button", has_text="Approved").click()
                self.expect_shown(3)
                page.locator("#order").select_option("name")
                page.locator("#q").fill("invoice 002 &x=1")
                page.wait_for_url("**q=invoice+002*")
                self.expect_shown(3)
                self.assertNotIn(self.url.split("t=")[1], page.url)
                page.reload()
                self.expect_shown(3)
                self.assertEqual((page.locator("#q").input_value(), page.locator("#order").input_value()), ("invoice 002 &x=1", "name"))
                self.expect_text("#nav button[aria-current=page]", "Approved")
                page.goto(self.url.split("?")[0] + "?queue=nonsense&order=nonsense")
                self.expect_text("#nav button[aria-current=page]", "To review")
                page.goto(self.url.split("?")[0] + "?queue=names")  # a bookmark from before the panel
                self.expect_text("#side-title", "File names")
                self.expect_text("#view-title", "To review")

    def test_nothing_scrolls_sideways_at_320_px(self):
        self.add(3, title="A-very-long-name-without-any-place-to-break-it-in-the-middle-of-the-line")
        page = self.open({"width": 320, "height": 640})

        def fits(what):
            self.assertLessEqual(page.evaluate("Math.max(document.documentElement.scrollWidth,document.getElementById('detail').scrollWidth)"), 320, what)
        fits("list")
        page.locator(".card").first.click()
        page.wait_for_selector("#f-title")
        fits("details")
        self.button("Back").click()
        self.button("Menu").click()
        for name in ("People (faces)", "Groups", "File names", "Workflows"):
            self.side(name)
            page.wait_for_selector("#side-body h3")
            page.wait_for_timeout(100)
            fits(name)
            self.assertLessEqual(page.evaluate("document.getElementById('side').scrollWidth"), 320, name)
            self.button("Done").click()
        self.list_pane("Start")
        page.wait_for_selector("#people h3")
        fits("Start")

    def test_a_list_that_waits_or_fails_never_shows_the_items_of_the_one_before(self):
        self.add(2)
        self.add(1, "Letter", status="approved")
        page = self.open()
        self.expect_shown(2)
        waiting = []
        page.route(re.compile(r"/api/files\?.*approved"), waiting.append)
        page.locator("#nav button", has_text="Approved").click()
        self.expect_text("#grid", "Loading")
        self.expect_shown(0)
        self.assertFalse(page.locator("#apply").is_visible())
        waiting.pop().fulfill(status=500, json={"error": "The disk is full"})
        self.expect_text("#grid", "This list could not be loaded")
        self.expect_text("#msg", "The disk is full")
        self.expect_shown(0)
        self.assertFalse(page.locator("#apply").is_visible())
        page.unroute_all()
        self.button("Try again").click()
        self.expect_text(".card", "Letter 000")
        self.button("Copy 1 item to library").wait_for()

    def test_the_menu_closes_after_a_list_was_chosen_in_a_narrow_window(self):
        self.add(1)
        self.add(1, "Letter", status="approved")
        page = self.open(NARROW)
        for name, text in (("Approved", "Letter 000"), ("All items", "Invoice 000")):
            page.locator("#nav-toggle").click()
            page.locator("#nav button", has_text=name).click()
            self.expect_text("#grid", text)
            self.assertFalse(page.locator("#nav").is_visible())
            self.assertEqual(page.locator("#nav-toggle").get_attribute("aria-expanded"), "false")
            self.assertEqual(page.evaluate("document.activeElement.id"), "nav-toggle")

    def test_the_back_button_of_the_browser_returns_to_the_list_before(self):
        self.add(2)
        self.add(1, "Letter", status="approved")
        page = self.open()
        page.locator("#q").fill("invoice")
        self.expect_text("#view-text", "only the items you see here")
        self.list("Approved")
        self.list_pane("Start")
        self.expect_text("#people", "1. Choose a folder")
        page.go_back()
        self.expect_text("#view-title", "Approved")
        page.go_back()
        self.expect_text("#view-title", "To review")
        self.expect_shown(2)
        self.assertEqual(page.locator("#q").input_value(), "invoice")
        page.go_forward()
        self.expect_text("#view-title", "Approved")
        page.go_back()
        self.select("Invoice 000")
        page.locator("#f-title").fill("My own title")
        page.once("dialog", lambda d: d.dismiss())
        page.evaluate("history.forward()")
        page.wait_for_timeout(400)
        self.expect_title("My own title")  # unsaved text stays, and so does its list
        self.expect_text("#view-title", "To review")
        self.assertNotIn("approved", page.url)
        page.locator("#f-title").fill("Invoice 000")
        self.answer(accept=True)
        self.list("Approved")

    def test_back_in_a_narrow_window_first_closes_the_details(self):
        self.add(1)
        self.add(1, "Letter", status="approved")
        page = self.open(NARROW)
        page.locator("#nav-toggle").click()
        page.locator("#nav button", has_text="Approved").click()
        self.select("Letter 000")
        page.go_back()
        page.locator("#detail").wait_for(state="hidden")
        self.expect_text("#view-title", "Approved")
        page.go_back()
        self.expect_text("#view-title", "To review")
        self.expect_text("#grid", "Invoice 000")


class CardTest(PageTest):
    def test_a_document_shows_its_first_lines_and_is_named_by_its_title(self):
        (self.src / "Empty.txt").write_text("")
        self.add(1)
        store.update(self.db, self.row("Invoice 000")["id"], body="  ACME GmbH \n\n  <b>Total</b> 420 EUR\n" + "x" * 900)
        self.db.commit()
        page = self.open(path="queue=all")
        card = page.locator(".card", has_text="Invoice 000")
        self.assertTrue(card.locator(".sheet p").text_content().startswith("ACME GmbH\n<b>Total</b> 420 EUR\nx"))
        self.assertEqual(len(card.locator(".sheet p").text_content()), 240)
        self.assertEqual(card.locator(".sheet").get_attribute("aria-hidden"), "true")
        empty = page.locator(".card", has_text="Empty")  # no text, so only its type
        self.assertEqual((empty.locator(".sheet").count(), empty.locator(".thumb").text_content()), (0, "TXT"))


class ViewTest(PageTest):
    def test_one_at_a_time_opens_the_first_item_large_and_goes_on(self):
        self.add(3)
        page = self.open()
        self.expect_title("Invoice 000")
        self.expect_text("#stage .sheet", "Invoice number 000 ACME GmbH")
        self.assertEqual(page.locator("#detail #picture").count(), 0)
        self.button("Approve").click()
        self.expect_title("Invoice 001")
        self.expect_text("#stage .sheet", "Invoice number 001")

    def test_the_list_shows_old_and_new_names_and_approves_a_row(self):
        from playwright.sync_api import expect
        self.add(3)
        page = self.open()
        self.expect_title("Invoice 000")
        self.button("List").click()
        row = page.locator(".cell", has_text="Invoice 001")
        expect(row.locator(".info .dim").first).to_have_text("in/Invoice 001.txt")
        expect(row.locator(".goes")).to_have_text("Finance - Invoices/2024_12_Invoice_001_invoice.txt")
        self.button("Back").click()
        self.assertFalse(page.locator("#detail").is_visible())
        self.button("Approve Invoice 001").click()
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000", "Invoice 002"])
        self.assertEqual(self.count("approved"), 1)
        page.reload()
        expect(page.locator("#view-list")).to_have_attribute("aria-pressed", "true")
        page.locator("#nav button", has_text="Approved").click()
        expect(page.locator("#grid strong")).to_have_text(["Invoice 001"])
        self.assertEqual(page.locator(".ok").count(), 0)

    def test_typed_text_survives_another_view_a_narrow_window_and_a_second_click(self):
        self.add(2)
        page = self.open()
        self.expect_title("Invoice 000")
        page.locator("#f-title").fill("My own title")
        self.button("List").click()
        self.expect_title("My own title")
        self.assertEqual((page.locator("#detail #picture").count(), page.locator("#stage #picture").count()), (1, 0))
        page.set_viewport_size(NARROW)
        page.set_viewport_size(WIDE)
        self.button("One at a time").click()
        self.assertEqual((page.locator("#detail #picture").count(), page.locator("#stage #picture").count()), (0, 1))
        self.expect_title("My own title")
        page.locator("#f-title").fill("Invoice 000")
        page.reload()
        page.once("dialog", lambda d: d.accept())
        self.expect_title("Invoice 000")
        page.route(re.compile(r"/api/files/\d+$"), lambda route: (time.sleep(0.3), route.continue_()))
        page.locator(".card.on").click()
        page.locator("#f-title").fill("Typed meanwhile")
        page.wait_for_timeout(600)
        self.expect_title("Typed meanwhile")

    def test_a_late_answer_to_a_click_keeps_text_typed_in_the_item_that_opened_by_itself(self):
        self.add(2)
        page, held = self.open(path="view=list"), []
        page.route(re.compile(r"/api/files/\d+$"), lambda route: held.append(route))
        page.goto(page.url.replace("&view=list", "").replace("view=list", ""))
        page.wait_for_selector(".card")
        page.wait_for_timeout(100)
        page.locator(".card").first.click()
        page.wait_for_timeout(100)
        self.assertEqual(len(held), 2)
        held[0].continue_()
        self.expect_title("Invoice 000")
        page.locator("#f-title").fill("Typed meanwhile")
        held[1].continue_()
        page.wait_for_timeout(300)
        self.expect_title("Typed meanwhile")

    def test_a_click_on_the_open_item_leaves_its_buttons_in_place(self):
        self.add(2)
        page = self.open()
        self.expect_title("Invoice 000")
        page.evaluate("window.sameButton=document.getElementById('approve')")
        with page.expect_response(re.compile(r"/api/files/\d+$")):
            page.locator(".card.on").click()
        page.wait_for_timeout(100)
        self.assertTrue(page.evaluate("document.getElementById('approve')===window.sameButton"))

    def test_the_details_show_the_place_in_the_library(self):
        folder = self.lib / "Finance - Invoices"
        folder.mkdir(parents=True)
        (self.lib / "Art").mkdir()
        for name in ("2024_01_A.txt", "2025_01_B.txt"):
            (folder / name).write_text("x")
        self.add(1)
        page = self.open()
        self.expect_title("Invoice 000")
        lines = [" ".join(t.split()) for t in page.locator("#f-place li").all_text_contents()]
        self.assertEqual(lines, ["Art0", "Finance - Invoices2", "2024_01_A.txt", "2024_12_Invoice_000_invoice.txt", "2025_01_B.txt"])

    def test_the_font_comes_from_sorta_itself(self):
        self.add(1)
        page = self.open()
        self.expect_title("Invoice 000")
        self.assertTrue(page.evaluate("document.fonts.ready.then(()=>[...document.fonts].some(f=>f.status==='loaded'))"))


class CombinedFilterTest(PageTest):
    def test_filters_are_chosen_from_one_list_and_shown_as_chips(self):
        from playwright.sync_api import expect
        self.add(3)
        self.db.execute("DELETE FROM tags")
        for n, tags in enumerate((("type:invoice", "org:acme"), ("type:contract", "org:beta"), ("type:letter", "place:warszawa"))):
            self.db.executemany("INSERT INTO tags(file_id, facet, name) VALUES(?,?,?)", [(self.row(f"Invoice {n:03}")["id"], *t.split(":")) for t in tags])
        self.db.commit()
        page = self.open()
        self.assertEqual(page.locator("#nav").get_by_text("warszawa").count(), 0)
        page.locator("#filter").click()
        self.assertEqual(page.locator(".group-name").all_text_contents(), ["Type", "Organization", "Place"])
        page.keyboard.type("type inv")  # the heading counts too
        expect(page.locator("#menu [role=option]")).to_have_text(["invoice1"])
        page.keyboard.press("Enter")
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000"])
        page.locator("#filter").select_option("type:contract")
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000", "Invoice 001"])  # either of them
        self.assertEqual((page.locator("#q").input_value(), page.locator("#chips button").all_text_contents()),
                         ("", ["Type: invoice ×", "Type: contract ×", "Clear filters"]))
        self.expect_text("#view-title", "To review")
        page.reload()
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000", "Invoice 001"])
        self.button("Remove the filter Type: invoice").click()
        expect(page.locator("#grid strong")).to_have_text(["Invoice 001"])
        self.list("Approved")
        self.expect_text("#grid", "Nothing in Approved. 1 match in all items")
        self.button("Remove the filter Type: contract").click()
        self.expect_text("#grid", "Nothing is approved")
        self.assertTrue(page.locator("#filter").is_disabled() or not page.locator("#filter").is_visible())

    def test_the_work_stands_above_set_up(self):
        self.add(1)
        page = self.open()
        names = page.evaluate("[...document.querySelectorAll('#queues > *')].map(n=>(n.firstElementChild||n).textContent)")
        self.assertEqual(names, ["Start", "To review", "Approved", "In library", "Problems", "All items",
                                 "Set up", "Groups", "File names", "Workflows", "People (faces)"])


class FeedbackTest(PageTest):
    def pane(self, name, heading):
        self.side(name)
        self.expect_text("#side-body h3:first-child", heading)

    def test_filing_shows_a_count_until_it_ends(self):
        self.add(12, status="approved")
        from playwright.sync_api import expect
        copy = safety.copy

        def slow_copy(*args):
            time.sleep(0.15)
            return copy(*args)
        page = self.open(path="queue=approved")
        page.clock.install()
        page.reload()
        with mock.patch.object(safety, "copy", slow_copy):
            self.button("Copy 12 items to library").click()
            expect(page.locator("#msg")).to_have_text(re.compile(r"^Adding to library: [1-9]\d* of 12$"))
            page.clock.fast_forward(7000)  # ordinary messages are gone by then
            self.assertRegex(page.locator("#msg").text_content(), r"^Adding to library: \d+ of 12$")
            page.reload()  # the work goes on, and so does the count
            self.expect_text("#msg", "of 12")
            expect(page.locator("#msg")).not_to_contain_text("of 12")
        self.assertEqual(self.count("applied"), 12)
        self.expect_text("#nav button:has-text('In library')", "12")

    def test_undo_refreshes_the_open_pane_and_keeps_typed_text(self):
        self.add(2, status="approved")
        organize.apply(self.db, self.lib)
        names.save_pattern(self.db, "document", "{title}")
        self.open()
        self.pane("File names", "Folders")
        self.button("Rename all 2").click()
        self.expect_text("#side", "All filed items follow the patterns")
        self.page.locator("#p-media").fill("{yyyy}_{who}")
        self.page.locator("#undo").click()
        self.expect_text("#msg", "2 old names restored")
        self.expect_text("#side", "Rename all 2")
        self.assertEqual(self.page.locator("#p-media").input_value(), "{yyyy}_{who}")

    def test_undo_refreshes_groups_and_set_aside(self):
        self.add(1, issue="damaged", issue_note="Cut short")
        self.add(1, "Letter", proposed="Health", proposed_note="Fits")
        organize.triage(self.db, self.lib)
        self.open()
        self.list_pane("Set aside")
        self.expect_text("#people h3:first-child", "Set aside (1)")
        self.page.locator("#undo").click()
        self.expect_text("#msg", "1 moved back")
        self.expect_text("#people h3", "Set aside (0)")
        self.db.execute("UPDATE files SET status='approved' WHERE title LIKE 'Letter%'")
        self.db.commit()
        organize.apply(self.db, self.lib)
        self.pane("Groups", "Suggested moves")
        self.button("Move").click()
        self.expect_text("#side", "No suggestions")
        built_in = self.page.locator("#side details", has_text="Built-in document groups")
        built_in.locator("summary").click()
        health = built_in.locator(".group", has=self.page.get_by_text("Health", exact=True))
        self.assertIn("1 item", health.text_content())
        self.page.locator("#undo").click()
        self.expect_text("#msg", "moved back to the previous group")
        self.page.wait_for_timeout(200)
        self.assertIn("0 items", health.text_content())

    def test_a_stopped_server_is_explained(self):
        self.add(1)
        page = self.open()
        self.server.shutdown()
        self.server.server_close()
        page.locator(".card").click()
        self.expect_text("#msg", "Sorta is not running. Start it again with: sorta review")

    def test_two_libraries_can_be_open_in_one_browser(self):
        self.add(1)
        page = self.open()
        other, url = server.make_server(self.root / "other")
        threading.Thread(target=other.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(other.server_close)
        self.addCleanup(other.shutdown)
        second = page.context.new_page()
        second.goto(url)
        second.wait_for_selector("#nav button")
        page.reload()
        self.select("Invoice 000")

    def test_words_a_newcomer_understands(self):
        self.add(1, date_source="modified")
        page = self.open()
        self.select("Invoice 000")
        self.expect_text("#detail", "Date (from the file's change date)")
        self.assertEqual(self.button("Show in Finder" if sys.platform == "darwin" else "Show in folder").count(), 1)
        self.pane("File names", "Folders")
        self.assertEqual(page.locator("#layout-axis option").all_text_contents(), ["One per group", "One per year", "One per month", "One per type, such as Contract", "One per person", "One per place"])
        page.locator("#layout-axis").select_option("year")
        self.button("Save folders").click()
        self.expect_text("#msg", "one per year")
        text = page.evaluate("document.body.innerText+[...document.querySelectorAll('[data-hint]')].map(n=>n.dataset.hint).join()")
        self.assertNotRegex(text, r"(?i)categor|axis|parameter")
        self.assertEqual(page.get_by_role("heading", level=1).all_text_contents(), ["Sorta"])

    def test_an_item_opened_from_a_pane_can_be_approved(self):
        self.add(1)
        self.add(1, "Letter", status="approved", proposed="Health", proposed_note="Fits")
        page = self.open()  # with To review behind the pane, where this item is not listed
        self.pane("Groups", "Suggested moves")
        self.button("Letter 000").click()
        self.expect_title("Letter 000")
        self.button("Skip").click()
        page.wait_for_timeout(300)
        self.assertEqual(self.row("Letter 000")["status"], "skipped")


class SideTest(PageTest):
    """Setup opens beside the work, from the places where it is used."""

    def new_group(self, name, about="Lease and rent"):
        from playwright.sync_api import expect
        self.page.locator("#menu .new").click()
        self.expect_text("#side-title", "New group")
        expect(self.page.locator("#g-name")).to_have_value(name)
        self.page.locator("#g-about").fill(about)
        self.button("Add and use here").click()
        expect(self.page.locator("#side")).to_be_hidden()

    def test_a_group_is_made_in_the_list_of_groups_of_an_item(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-title").fill("Flat in March")
        page.locator("#f-category").click()
        page.keyboard.type("Rental Flat")
        self.expect_text("#menu .new", "New group “Rental Flat”…")
        self.new_group("Rental Flat")
        self.assertEqual((page.locator("#f-category").input_value(), page.locator("#f-title").input_value(),
                          page.evaluate("document.activeElement.id")), ("Rental Flat", "Flat in March", "f-category"))
        self.assertEqual(self.row("Invoice 000")["category"], "Finance/Invoices")  # nothing is kept before Approve
        self.button("Approve").click()
        self.expect_title("Invoice 001")
        row = self.row("Invoice 000")
        self.assertEqual((row["title"], row["category"], row["status"]), ("Flat in March", "Rental Flat", "approved"))

    def test_a_group_is_made_for_a_selection(self):
        self.add(2)
        page = self.open()
        page.locator("#pick-all").click()
        page.locator("#p-group").click()
        page.keyboard.type("Rental Flat")
        self.new_group("Rental Flat")
        self.expect_text("#msg", "2 items now in Rental Flat")
        self.assertEqual({r["category"] for r in self.db.execute("SELECT category FROM files")}, {"Rental Flat"})

    def test_a_name_that_exists_is_used_and_a_missing_description_is_explained(self):
        self.add(1)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-category").click()
        page.locator("#menu .new").click()
        page.locator("#g-name").fill("Rental Flat")
        self.button("Add and use here").click()
        self.expect_text("#msg", "escri")
        self.assertTrue(page.locator("#side").is_visible())
        page.locator("#g-name").fill("health")
        self.button("Add and use here").click()
        self.assertEqual(page.locator("#f-category").input_value(), "Health")

    def test_a_pattern_changed_beside_an_item_changes_its_name_and_keeps_typed_text(self):
        self.add(1)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-title").fill("Typed")
        self.button("Name patterns…").click()
        page.locator("#p-document").fill("{title}")
        page.locator("#p-document").press("Enter")
        self.expect_text("#msg", "Pattern saved")
        page.wait_for_timeout(400)
        page.keyboard.press("Escape")
        self.assertEqual((page.locator("#side").is_visible(), page.locator("#f-title").input_value(),
                          page.evaluate("document.activeElement.textContent")), (False, "Typed", "Name patterns…"))
        self.assertEqual(page.locator("#f-file").input_value(), "Invoice_000")  # follows the pattern, as it was not typed
        self.button("Save").click()
        self.expect_text("#f-target", "/Typed.txt")

    def test_a_rule_starts_from_the_item(self):
        self.add(1)
        self.db.execute("DELETE FROM tags")
        self.db.executemany("INSERT INTO tags(file_id, facet, name) SELECT id, ?, ? FROM files", [("type", "invoice"), ("org", "acme")])
        self.db.commit()
        page = self.open()
        self.select("Invoice 000")
        self.button("Make a rule…").click()
        from playwright.sync_api import expect
        expect(page.locator("#rule-when")).to_have_value(re.compile("^(type:invoice org:acme|org:acme type:invoice)$"))
        page.locator("#rule-folder").fill("Flat")
        self.button("Add rule").click()
        self.expect_text("#rules-now", "My rules (1)")
        self.expect_text("#detail", "Flat/")

    def test_the_panel_survives_a_reload_and_covers_a_narrow_window(self):
        self.add(1)
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size, path="queue=approved&setup=groups")
                self.expect_text("#side-title", "Groups")
                self.expect_text("#view-title", "Approved")
                page.reload()
                self.expect_text("#side-title", "Groups")
                self.assertEqual(page.evaluate("document.querySelector('main').inert"), size is NARROW)
                self.button("Done").click()
                self.assertEqual((page.evaluate("document.querySelector('main').inert"), "setup" in page.url), (False, False))

class FaceSetupTest(PageTest):
    def turn_on(self, **changes):
        """A setup that needs everything, with stand-ins for what it installs, downloads and looks at."""
        self.go, state = threading.Event(), {"ready": False}

        def models():
            state["ready"] = True

        def look(db, folder, helper, engine, progress):
            progress(1, 2)
            self.go.wait(5)
            return 2
        stand_ins = dict(ready=lambda: state["ready"], has_package=lambda: False, installer=lambda: ["uv"], install=lambda: None, setup=models,
                         Engine=lambda: None, scan_missing=look, overview=lambda db: {"ready": True, "ask": [], "groups": [], "people": []}) | changes
        for name, value in stand_ins.items():
            self.enterContext(mock.patch.object(faces, name, value))

    def test_face_recognition_is_turned_on_in_the_people_panel(self):
        self.turn_on()
        self.add(1)
        page = self.open()
        self.side("People (faces)")
        self.expect_text("#side-body", "Face recognition is off")
        self.expect_text("#side-body", "OpenCV")
        self.button("Turn on").click()
        self.expect_text("#side-body", "1 of 2")
        self.assertEqual(self.button("Turn on").count(), 0)
        AccessibilityTest.scan(self, "turning on faces")
        self.button("Done", page.locator("#side")).click()  # the work goes on, and the panel shows it again
        self.side("People (faces)")
        self.expect_text("#side-body", "1 of 2")
        self.go.set()
        self.expect_text("#msg", "Face recognition is on")
        self.expect_text("#side-body", "Who is this?")

    def test_a_setup_that_fails_says_why_and_can_be_tried_again(self):
        self.turn_on(install=mock.create_autospec(faces.install, side_effect=faces.ExtractError("OpenCV could not be installed: No network")))
        self.open()
        self.side("People (faces)")
        self.button("Turn on").click()
        self.expect_text("#side-body", "No network")
        self.button("Turn on").wait_for()

    def test_without_an_installer_the_panel_shows_the_command(self):
        self.turn_on(installer=lambda: None)
        self.open()
        self.side("People (faces)")
        self.expect_text("#side-body", 'uv tool install ".[faces]" --force')
        self.assertEqual(self.button("Turn on").count(), 0)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "needs numpy")
class RenamePersonTest(PageTest):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(faces, "ready", return_value=True))
        names.save_pattern(self.db, "document", "{yyyy}_{who}_{title}")
        self.enterContext(mock.patch.object(faces, "Engine", side_effect=AssertionError("no models in this test")))

    def known(self, title, person, *vector):
        import numpy as np
        v = np.zeros(128, "float32")
        v[:len(vector)] = vector
        file_id = self.row(title)["id"]
        self.db.execute("INSERT INTO faces(file_id,vector,person,label) VALUES(?,?,?,'user')", (file_id, (v / np.linalg.norm(v)).tobytes(), person))
        store.set_tags(self.db, file_id, [*store.get_tags(self.db, file_id), ("person", person.lower())])
        store.reindex(self.db, file_id)
        self.db.commit()

    def prepare(self):
        with mock.patch.object(faces, "ready", return_value=False):
            self.add(2)
        self.known("Invoice 000", "Anna", 1)
        self.known("Invoice 001", "Ben", 0, 1)

    def start(self, person, new):
        self.button(f"Rename {person}").click()
        field = self.page.get_by_label(f"New name for {person}")
        self.assertEqual(field.input_value(), person)
        field.fill(new)
        field.press("Enter")

    def people(self):
        return [r[0] for r in self.db.execute("SELECT DISTINCT person FROM faces ORDER BY 1")]

    def test_a_person_and_the_files_named_after_them_are_renamed(self):
        self.prepare()
        store.update(self.db, self.row("Invoice 000")["id"], status="approved")
        self.db.commit()
        organize.apply(self.db, self.lib)
        before = Path(self.row("Invoice 000")["library_path"])
        self.open()
        self.side("People (faces)")
        self.start("Anna", "Maria")
        self.expect_text("#plan", "Rename Anna to Maria?")
        self.expect_text("#plan", before.name.replace("Anna", "Maria"))
        AccessibilityTest.scan(self, "renaming a person")
        self.assertEqual((before.is_file(), self.people()), (True, ["Anna", "Ben"]))  # nothing happens before the answer
        self.button("Rename", self.page.locator("#plan")).click()
        self.expect_text("#msg", "Anna is now Maria. 1 file renamed")
        self.expect_text("#side-body", "Maria")
        self.assertEqual((before.exists(), self.people()), (False, ["Ben", "Maria"]))
        self.assertTrue(Path(self.row("Invoice 000")["library_path"]).is_file())

    def test_files_keep_their_names_if_the_box_is_not_ticked(self):
        self.prepare()
        store.update(self.db, self.row("Invoice 000")["id"], status="approved")
        self.db.commit()
        organize.apply(self.db, self.lib)
        self.open()
        self.side("People (faces)")
        self.start("Anna", "Maria")
        self.page.locator("#n-files").uncheck()
        self.button("Rename", self.page.locator("#plan")).click()
        self.expect_text("#msg", "Anna is now Maria")
        self.assertIn("Anna", self.row("Invoice 000")["library_path"])

    def test_without_files_no_question_is_asked_and_a_mistake_is_explained(self):
        self.prepare()
        self.open()
        self.side("People (faces)")
        self.start("Anna", "!!")
        self.expect_text("#msg", "Type a name first")
        field = self.page.get_by_label("New name for Anna")
        field.fill("Maria")
        self.button("Save name", field.locator("xpath=..")).click()
        self.expect_text("#msg", "Anna is now Maria")
        self.assertEqual(self.people(), ["Ben", "Maria"])

    def test_an_example_is_taken_out_under_the_person(self):
        import numpy as np
        self.prepare()
        store.add_example(self.db, self.lib / ".sorta", "Carl", np.eye(1, 128, 5, dtype="float32").tobytes(), "folder", crop=b"\xff\xd8jpeg")
        self.db.commit()
        self.open()
        self.side("People (faces)")
        self.page.locator("#side-body details", has=self.page.locator("[aria-label='Take out this example of Carl']")).locator("summary").click()
        example = self.button("Take out this example of Carl")
        source = example.locator("img").get_attribute("src")
        self.assertRegex(source, r"^/api/people/\d+/crop")
        self.assertEqual(self.page.evaluate("u=>fetch(u).then(r=>r.status)", source), 200)
        example.click()
        self.expect_text("#side-body", "Anna")
        example.wait_for(state="detached")
        self.assertEqual(self.db.execute("SELECT count(*) FROM people WHERE name='Carl'").fetchone()[0], 0)

    def test_joining_two_people_is_asked_first(self):
        self.prepare()
        self.open()
        self.side("People (faces)")
        self.start("Anna", "ben")
        self.expect_text("#plan", "cannot be undone")
        self.button("Cancel", self.page.locator("#plan")).click()
        self.assertEqual(self.people(), ["Anna", "Ben"])
        self.page.get_by_label("New name for Anna").press("Enter")
        self.button("Join", self.page.locator("#plan")).click()
        self.expect_text("#msg", "Anna is now Ben")
        self.assertEqual(self.people(), ["Ben"])

    def test_cancel_leaves_the_name_alone(self):
        self.prepare()
        self.open()
        self.side("People (faces)")
        self.button("Rename Anna").click()
        self.button("Cancel", self.page.locator("#side-body")).click()
        self.assertEqual(self.page.get_by_label("New name for Anna").count(), 0)
        self.assertTrue(self.button("Rename Anna").evaluate("n=>n===document.activeElement"))


class ReviewFlowTest(PageTest):
    def test_edit_approve_file_and_undo(self):
        self.add(2)
        self.open()
        self.select("Invoice 000")
        self.page.locator("#f-title").fill("Hosting March")
        self.page.locator("#f-category").select_option("Health")
        self.button("Approve").click()
        self.expect_title("Invoice 001")
        self.button("Go to Approved").click()
        self.button("Copy 1 item to library").click()
        self.expect_text("#msg", "1 copied into the library")
        f = self.row("Invoice 000")
        self.assertEqual((f["title"], f["status"], Path(f["library_path"]).parent), ("Hosting March", "applied", self.lib / "Health"))
        self.assertTrue(Path(f["library_path"]).is_file())
        self.page.wait_for_selector("#undo:enabled")
        self.page.locator("#undo").click()
        self.expect_text("#msg", "1 taken out of the library. The copies are in _To Verify/Undone Copies")
        self.assertEqual(self.count("approved"), 1)
        self.expect_text("#undo", "Undo approving 1 item")
        self.page.wait_for_selector("#undo:enabled")
        self.page.locator("#undo").click()
        self.expect_text("#msg", "1 item is as it was before")
        f = self.row("Invoice 000")
        self.assertEqual((f["title"], f["category"] == "Health", self.count("analyzed")), ("Invoice 000", False, 2))
        self.assertEqual(len(list((self.lib / organize.VERIFY / "Undone Copies").iterdir())), 1)
        self.assertEqual(len(list(self.src.iterdir())), 2)

    def test_each_action_covers_what_the_list_shows(self):
        self.add(3, confidence="high")
        self.add(2, "Letter", confidence="high")
        self.add(1, "Note", confidence="low")
        page = self.open()
        self.expect_text("#confident", "Approve 5 the AI is sure about…")
        page.locator("#q").fill("letter")
        self.expect_text("#confident", "Approve 2 the AI is sure about…")
        self.expect_text("#view-text", "only the items you see here")
        page.locator("#confident").click()
        dialog = page.get_by_role("dialog")
        self.expect_text("#plan-title", "Approve 2 items?")
        self.assertEqual(dialog.locator(".list b").all_text_contents(), ["Letter 000", "Letter 001"])
        self.button("Cancel", dialog).click()
        self.assertEqual(self.count("approved"), 0)
        self.approve_confident()
        self.expect_text("#msg", "2 approved")
        self.assertEqual({n for n, s in self.statuses().items() if s == "approved"}, {"Letter 000", "Letter 001"})
        self.button("Go to Approved").click()
        page.locator("#q").fill("001")
        self.button("Copy 1 item to library").wait_for()
        page.locator("#apply-mode").select_option("move")
        self.button("Move 1 item to library").click()
        self.expect_text("#msg", "1 moved into the library")
        self.assertEqual({n: s for n, s in self.statuses().items() if n.startswith("Letter")}, {"Letter 000": "approved", "Letter 001": "applied"})
        self.expect_text("#undo", "Undo moving 1 item")

    def test_only_the_actions_of_the_open_list_are_shown(self):
        self.add(1, confidence="high")
        self.add(1, "Letter", status="approved")
        self.add(1, "Photo", issue="damaged", issue_note="Cut short")
        page = self.open()
        expected = {"To review": ["confident"], "Approved": ["apply-mode", "apply"], "Problems": ["triage"], "In library": [], "All items": []}
        shown = {}
        for name in expected:
            self.list(name)
            page.wait_for_timeout(150)
            shown[name] = page.evaluate("[...document.querySelectorAll('#actions > *')].filter(n=>n.checkVisibility()).map(n=>n.id)")
        self.assertEqual(shown, expected)
        page.locator("#nav button", has_text="Start").click()
        self.expect_text("#people", "Choose a folder")
        self.assertFalse(page.locator("#view").is_visible() or page.locator("#detail").is_visible())

    def test_an_approval_can_be_taken_back(self):
        self.add(1, status="approved")
        self.open(path="queue=approved")
        self.select("Invoice 000")
        self.button("Back to review").click()
        self.expect_text("#grid", "Nothing is approved")
        self.assertEqual(self.statuses(), {"Invoice 000": "analyzed"})

    def test_set_aside_and_put_back(self):
        self.add(1, issue="damaged", issue_note="Cut short")
        original = self.src / "Invoice 000.txt"
        page = self.open()
        self.list("Problems")
        self.button("Set aside problems and copies…").click()
        dialog = page.get_by_role("dialog")
        self.assertIn("Cut short", dialog.text_content())
        page.keyboard.press("Escape")
        self.assertTrue(original.exists())
        self.assertEqual(page.evaluate("document.activeElement.id"), "triage")
        self.button("Set aside problems and copies…").click()
        self.button("Set aside 1 item", dialog).click()
        self.expect_text("#msg", "1 set aside for checking")
        self.assertFalse(original.exists())
        page.locator("#nav button", has_text="Set aside").click()
        self.button("Put back").click()
        self.expect_text("#msg", "Back in its original place")
        self.assertTrue(original.exists())

    def test_hints_show_on_hover_and_keyboard_focus(self):
        self.add(1, confidence="high")
        page = self.open()
        page.locator("#confident").hover()
        self.expect_text("#tip:popover-open", "No files move yet")
        page.mouse.move(640, 700)
        page.wait_for_selector("#tip", state="hidden")
        page.locator("#pick-all").focus()
        page.keyboard.press("Shift+Tab")
        self.expect_text("#tip:popover-open", "No files move yet")
        self.select("Invoice 000")
        unexplained = page.evaluate("[...document.querySelectorAll('header button,#view button,#view select,#order,aside button')]"
                                    ".filter(n=>!n.dataset.hint||n.getAttribute('aria-description')!==n.dataset.hint).map(n=>n.textContent)")
        self.assertEqual(unexplained, [])


class DropdownTest(PageTest):
    def box(self, selector):
        return self.page.locator(selector).bounding_box()

    def test_the_list_opens_beside_the_box_and_a_click_chooses(self):
        self.add(2)
        self.add(1, "Letter", status="approved")
        page = self.open(path="queue=approved")
        self.select("Letter 000")
        for selector in ("#order", "#apply-mode", "#f-category"):
            with self.subTest(selector):
                page.locator(selector).click()
                page.wait_for_selector("#menu:popover-open")
                control, choices = self.box(selector), self.box("#menu")
                self.assertTrue(choices["y"] >= control["y"] + control["height"] or choices["y"] + choices["height"] <= control["y"])
                self.assertAlmostEqual(choices["x"], control["x"], delta=1)
                self.assertGreaterEqual(choices["width"], control["width"] - 1)
                self.assertLessEqual(choices["y"] + choices["height"], WIDE["height"])
                page.locator(selector).click()  # a second click closes it
                page.wait_for_selector("#menu", state="hidden")
        self.list("To review")
        page.locator("#order").click()
        page.locator("#menu").get_by_role("option", name="Oldest").click()
        self.assertEqual(page.locator("#order").input_value(), "oldest")
        self.expect_text(".cell:first-child", "Invoice 001")

    def test_only_long_lists_have_a_search_field_and_it_fits_a_small_screen(self):
        self.add(1)
        page = self.open({"width": 320, "height": 560})
        page.locator("#order").click()
        page.wait_for_selector("#menu:popover-open")
        self.assertFalse(page.locator("#menu-q").is_visible())
        page.keyboard.press("Escape")
        self.select("Invoice 000")
        page.locator("#f-category").click()
        self.assertTrue(page.locator("#menu-q").is_visible())
        page.locator("#menu-q").fill("heal")
        menu = self.box("#menu")
        self.assertTrue(menu["x"] >= 0 and menu["x"] + menu["width"] <= 320 and menu["y"] >= 0 and menu["y"] + menu["height"] <= 560, menu)
        page.locator("#menu").get_by_role("option", name="Health").click()
        self.assertEqual(page.locator("#f-category").input_value(), "Health")

    def test_the_keyboard_chooses_and_letters_are_no_shortcuts(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-category").focus()
        page.keyboard.press("Enter")
        page.wait_for_selector("#menu:popover-open")
        self.assertEqual(page.evaluate("document.activeElement.id"), "menu-q")
        page.keyboard.type("nothing like this")
        self.expect_text("#menu-none", "No match for “nothing like this”")
        page.keyboard.press("Enter")  # offers to make such a group, and makes nothing yet
        self.button("Cancel").click()
        self.assertEqual(page.evaluate("document.activeElement.id"), "f-category")
        page.keyboard.press("Enter")
        page.locator("#menu-q").fill("INSUR")
        self.assertEqual({"insur" in t.lower() for t in page.locator("#menu [role=option]:not(.new)").all_text_contents()}, {True})
        page.locator("#menu-q").fill("heal")
        page.keyboard.press("Enter")
        self.assertEqual(page.locator("#f-category").input_value(), "Health")
        self.assertEqual(page.evaluate("document.activeElement.id"), "f-category")
        page.keyboard.press("ArrowDown")
        page.keyboard.type("a")
        page.keyboard.press("Escape")
        self.assertEqual(page.locator("#f-category").input_value(), "Health")
        self.assertEqual(self.count("approved"), 0)
        self.answer(accept=False)  # the choice counts as an edit
        page.locator(".card", has_text="Invoice 001").click()
        self.assertEqual(len(self.asked), 1)


class StartTest(PageTest):
    """Folder, then task, with an invented model that knows what each file is."""

    def setUp(self):
        super().setUp()
        self.addCleanup(llm.configure, None)

        def reply(system, prompt, images, schema):
            return {"title": "Web hosting", "summary": "Hosting", "category": "Finance/Invoices", "type": "invoice", "topics": [],
                    "organizations": ["ACME"], "people": [], "places": [], "date": "2024-03-12", "keywords": [], "confidence": "high"}
        for name, value in (("check", None), ("ask", reply)):
            patch = mock.patch.object(llm, name, value or (lambda: None))
            patch.start()
            self.addCleanup(patch.stop)

    def files(self, *names):
        for n, name in enumerate(names):
            (self.src / name).write_text(f"Invoice 2024-03-12 ACME number {n}")

    def begin(self, *tasks):
        self.page.locator("#s-folder").fill(str(self.src))
        for box in self.page.locator(".task > label input").all():
            box.uncheck()
        for task in tasks:
            self.page.get_by_role("checkbox", name=task).check()
        self.button("Read this folder").click()

    def in_folder(self):
        return sorted(p.name for p in self.src.iterdir())

    def expect_value(self, label, value):
        from playwright.sync_api import expect
        expect(self.page.get_by_label(label)).to_have_value(value)

    def test_several_tasks_in_one_run_each_have_their_list(self):
        self.files("a.txt", "b.txt")
        (self.src / "a copy.txt").write_bytes((self.src / "a.txt").read_bytes())
        page = self.open()
        self.expect_text("#people", "1. Choose a folder")
        self.begin("Sort into folders", "Rename files", "Find duplicates", "Tag for search")
        self.expect_text("#r-tabs", "Sort into folders (2)")
        self.assertEqual(page.locator("#r-tabs button").all_text_contents(),
                         ["Sort into folders (2)", "Rename files (3)", "Find duplicates and bad files (1)", "Tag for search (2)"])
        for summary in page.locator(".tasks .task > div > details > summary").all():
            summary.click()
        for tab in page.locator("#r-tabs button").all():
            tab.click()
            AccessibilityTest.scan(self, tab.text_content())
        self.button("Find duplicates and bad files (1)").click()
        self.button("Set 1 file aside").click()
        self.expect_text("#msg", "1 set aside")
        self.assertEqual(self.in_folder(), ["a.txt", "b.txt"])
        self.button("Rename files (2)").click()
        self.button("Rename 2 files").click()
        self.expect_text("#msg", "2 renamed")
        self.button("Sort into folders (2)").click()
        self.button("Copy 2 files into the library").click()
        self.expect_text("#msg", "2 copied")
        self.expect_text("#r-list", "Nothing left to sort")
        self.assertEqual(len(list((self.lib / "Finance - Invoices").iterdir())), 2)

    def test_renaming_in_place_and_undo(self):
        self.files("a.txt", "b.txt")
        page = self.open()
        self.begin("Rename files")
        self.expect_text("#r-tabs", "Rename files (2)")
        page.get_by_label("Include b.txt").uncheck()
        self.button("Rename 1 file").click()
        self.expect_text("#msg", "1 renamed")
        self.assertEqual(self.in_folder(), ["2024_03_Web_hosting_invoice.txt", "b.txt"])
        self.expect_text("#r-tabs", "Rename files (1)")
        page.wait_for_selector("#undo:enabled")
        self.page.locator("#undo").click()
        self.expect_text("#msg", "1 old name restored")
        self.assertEqual(self.in_folder(), ["a.txt", "b.txt"])

    def test_a_proposal_can_be_looked_into_and_changed(self):
        self.files("a.txt")
        page = self.open()
        self.begin("Sort into folders", "Rename files")
        self.expect_value("New name of a.txt", "2024_03_Web_hosting_invoice")
        self.button("a.txt").click()
        self.expect_title("Web hosting")
        self.expect_text("#detail", "Invoice 2024-03-12 ACME number 0")
        page.locator("#f-title").fill("Serwer w Krakowie")  # a change in the details reaches the list
        self.button("Save").click()
        self.expect_value("New name of a.txt", "2024_03_Serwer_w_Krakowie_invoice")
        page.get_by_label("Group of a.txt").click()
        page.locator("#menu").get_by_role("option", name="Health").click()
        self.expect_text("#r-list", "Goes to Health")
        page.get_by_label("New name of a.txt").fill("Moja nazwa.txt")
        self.button("Copy 1 file into the library").click()  # the typed name counts without leaving the field first
        self.expect_text("#msg", "1 copied")
        self.assertEqual([p.name for p in (self.lib / "Health").iterdir()], ["Moja nazwa.txt"])

    def test_settings_change_the_proposals(self):
        self.files("a.txt")
        page = self.open()
        self.begin("Sort into folders", "Rename files")
        self.expect_text("#r-list", "Goes to Finance - Invoices")
        page.locator("#settings-sort summary").first.click()
        page.locator("#c-layout").click()
        page.locator("#menu").get_by_role("option", name="One per month").click()
        self.expect_text("#r-list", "Goes to 2024-03")
        page.locator("#settings-rename summary").first.click()
        page.locator("#rename-document").fill("{title}_{yyyy}")
        page.locator("#rename-document").press("Tab")
        self.expect_value("New name of a.txt", "Web_hosting_2024")
        self.assertEqual(page.locator("#sort-document").input_value(), "{title}_{yyyy}")
        page.get_by_label("Name of the new group").fill("Servers")
        page.get_by_label("What belongs in the new group").fill("Hosting and domains")
        self.button("Add group").click()
        self.expect_text("#settings-sort", "Servers (Documents): Hosting and domains")
        self.expect_text("#r-notes", "The groups have changed since 1 file was read")
        page.locator("#rename-document").fill("{nope}")
        self.button("Read this folder").click()
        self.expect_text("#msg", "Unknown part {nope}")

    def test_a_rule_is_written_tried_and_used(self):
        self.files("a.txt")
        page = self.open()
        self.begin("Sort into folders")
        self.expect_text(".proposal", "Goes to")
        self.side("Workflows")
        page.locator("#rule-when").fill("org:acme")
        page.locator("#rule-folder").fill("Flat/{nope}")
        self.expect_text("#rule-try", "Unknown part {nope}")
        page.locator("#rule-folder").fill("Flat/{yyyy}")
        page.locator("#rule-name").fill("{yyyy}-{mm} {org}")
        self.expect_text("#rule-try", "a.txt → Flat/2024/2024-03 acme.txt")
        AccessibilityTest.scan(self, "rules")
        self.button("Add rule").click()
        self.expect_text("#rules-now", "My rules (1)")
        self.button("Done").click()
        self.expect_text("#s-rules", "1 rule of your own also applies")
        self.expect_text(".proposal", "Goes to Flat/2024")
        self.expect_text(".proposal", "Your rule: org:acme")
        self.button("Copy 1 file into the library").click()
        self.expect_text("#msg", "1 copied")
        self.assertTrue((self.lib / "Flat/2024/2024-03 acme.txt").is_file())
        self.button("See rules…").click()
        self.button("Learn from in").wait_for()
        self.button("Remove org:acme").click()
        self.expect_text("#rules-now", "My rules (0)")

    def test_a_group_is_made_for_a_proposal_and_settings_open_beside_it(self):
        self.files("a.txt")
        page = self.open()
        self.begin("Sort into folders")
        page.locator(".proposal select").click()
        page.keyboard.type("Rental Flat")
        page.locator("#menu .new").click()
        page.locator("#g-about").fill("Lease and rent")
        self.button("Add and use here").click()
        self.expect_text(".proposal", "Goes to Rental Flat")
        page.locator("#settings-sort summary", has_text="Settings").click()
        self.expect_text("#settings-sort", "Rental Flat (Documents): Lease and rent")
        page.locator("#settings-sort").get_by_role("button", name="Name patterns…").click()
        page.locator("#side #p-document").fill("{title}")
        page.locator("#side #p-document").press("Enter")
        self.expect_text("#msg", "Pattern saved")
        from playwright.sync_api import expect
        expect(page.locator("#sort-document")).to_have_value("{title}")

    def test_names_typed_twice_are_suggested_as_a_rule(self):
        self.files("a.txt", "b.txt", "c.txt")
        self.open()
        self.begin("Rename files")
        for name, typed in (("a.txt", "ACME 2024-03"), ("b.txt", "Acme  2024-03")):
            self.page.get_by_label(f"New name of {name}").fill(typed)
            self.page.get_by_label(f"New name of {name}").press("Enter")
        self.expect_text("#r-notes", "Sorta noticed how you name")
        self.button("See the suggested rules").click()
        self.expect_text(".rule.tip", "name {org} {yyyy}-{mm}")
        self.button("Add type:invoice").click()
        self.expect_text("#rules-now", "My rules (1)")
        self.button("Done").click()
        self.expect_text(".proposal:has(.link:text-is('c.txt'))", "Your rule: type:invoice")

    def test_a_workflow_is_saved_and_loaded(self):
        rules.save(self.db, [{"when": "org:acme", "folder": "Flat"}])
        page = self.open()
        self.side("Workflows")
        with page.expect_download() as saved:
            page.locator("#flow-save").click()
        packed = self.root / "work.json"
        saved.value.save_as(packed)
        self.button("Remove org:acme").click()
        self.expect_text("#rules-now", "My rules (0)")
        page.locator("#rules-form input[type=file]").set_input_files(packed)
        self.expect_text("#rules-now", "My rules (1)")
        self.expect_text("#msg", "Added 1 new rules")
        packed.write_text("no json")
        page.locator("#rules-form input[type=file]").set_input_files(packed)
        self.expect_text("#msg", "not a Sorta workflow file")
        self.assertEqual(len(rules.load(self.db)), 1)

    def test_naming_conflicts_are_highlighted(self):
        self.files("a.txt", "b.txt")
        (self.src / "sub").mkdir()
        (self.src / "sub" / "a.txt").write_text("Entirely different words are written in this one")
        page = self.open()
        self.begin("Rename files", "Find duplicates")
        self.expect_text("#r-list", "2 files with a naming conflict")
        self.expect_text(".proposal:has(.link:text-is('b.txt'))", "Wants the same new name as a.txt. A code keeps the names apart")
        self.button("Show only these").click()
        self.assertEqual(page.locator(".proposal").count(), 2)
        self.button("Find duplicates and bad files (1)").click()
        self.expect_text(".proposal .clash", "Same name as")
        self.button("Tick all").click()  # only shown, so there is nothing to set aside
        self.assertTrue(self.button("Set 0 files aside").is_disabled())

    def test_the_model_can_be_chosen(self):
        page = self.open()
        with mock.patch.object(llm, "models", return_value=[llama.MODEL, "tiny:latest"]), mock.patch.object(llm, "sees_pictures", return_value=False):
            page.locator("#ai-now").click()
            self.button("Check again").click()
            self.expect_text("#ai-now", f"AI model: {llama.MODEL} (llama.cpp)")
            page.locator("#ai-model").select_option("tiny:latest")
            self.expect_text("#ai-now", "AI model: tiny:latest (llama.cpp)")
            self.expect_text("#ai-form", "cannot see pictures")
            page.locator("#ai-url").fill("http://example.com")
            page.locator("#ai-url").press("Tab")
            self.expect_text("#msg", "Give an address on this computer")
            self.assertEqual(store.setting(self.db, "ai")["model"], "tiny:latest")

    def test_the_folder_window_fills_the_field_and_mistakes_are_explained(self):
        with mock.patch.object(folder_job, "can_choose", return_value=False):
            page = self.open()
            page.locator("#s-folder").wait_for()
            self.assertEqual(self.button("Choose…").count(), 0)  # as on a computer without a folder window
        self.enterContext(mock.patch.object(folder_job, "can_choose", return_value=True))
        page.reload()
        with mock.patch.object(folder_job, "choose", return_value=str(self.src)):
            self.button("Choose…").click()
            from playwright.sync_api import expect
            expect(page.locator("#s-folder")).to_have_value(str(self.src))
        page.locator("#s-folder").fill("/no/such/folder")
        self.button("Read this folder").click()
        self.expect_text("#msg", "There is no folder at /no/such/folder")

    def test_reading_can_be_stopped_and_a_missing_model_is_explained(self):
        self.files(*(f"{n}.txt" for n in range(8)))
        ask = llm.ask
        with mock.patch.object(llm, "ask", lambda *a: (time.sleep(0.4), ask(*a))[1]):
            self.open()
            self.begin("Tag for search")
            self.expect_text("#w-title", "of 8")
            self.button("Stop").click()
            self.expect_text("#r-notes", "You stopped the reading")
        self.assertGreater(self.count("pending"), 0)
        with mock.patch.object(llm, "check", side_effect=llm.LLMUnavailable("Ollama is not reachable")):
            self.button("Read this folder").click()
            self.expect_text("#r-notes", "Ollama is not reachable")

    def slow_ai(self):
        """An AI that finishes one file each time the gate is released."""
        gate = threading.Semaphore(0)
        self.addCleanup(gate.release, 50)
        ask = llm.ask
        self.enterContext(mock.patch.object(llm, "ask", lambda *a: (gate.acquire(timeout=10), ask(*a))[1]))
        self.enterContext(mock.patch.object(analyze, "extract", lambda *a: extract.Extracted(text="Invoice 2024-03-12 ACME")))
        return gate

    def test_file_types_are_planned_put_off_and_read_later(self):
        from playwright.sync_api import expect
        gate = self.slow_ai()
        self.files("a.txt", "b.txt", "c.jpg", "d.jpg", "e.mp4", "f.mp4", "g.heic")
        page = self.open()
        plan = page.locator("#s-kinds")
        expect(plan).to_contain_text("Choose a folder first")
        page.locator("#s-folder").fill(str(self.src))
        page.locator("#s-folder").press("Tab")
        expect(plan).to_contain_text("MP42")  # listed before anything is read
        self.assertEqual(self.count("pending"), 0)
        AccessibilityTest.scan(self, "plan by type")
        plan.get_by_role("checkbox", name="Photos").uncheck()  # all photos at once
        expect(plan.get_by_role("checkbox", name="JPG")).not_to_be_checked()
        plan.get_by_role("checkbox", name="JPG").check()
        self.assertTrue(plan.get_by_role("checkbox", name="Photos").evaluate("b=>b.indeterminate"))
        plan.get_by_role("checkbox", name="MP4").uncheck()
        self.begin("Tag for search")
        self.expect_text("#w-title", "Reading TXT files: 0 of 2")
        expect(plan.get_by_role("checkbox", name="JPG")).to_be_disabled()  # the boxes beside the progress count now
        now = page.locator("#w-kinds")
        self.assertEqual(now.locator("label").all_inner_texts(),
                         ["TXT\n0 of 2 read", "JPG\n2 found, next", "HEIC\n1 found, for later", "MP4\n2 found, for later"])
        AccessibilityTest.scan(self, "reading by type")
        now.get_by_role("checkbox", name="JPG").uncheck()  # put off while the documents are read
        expect(now).to_contain_text("JPG2 found, for later")
        gate.release(2)
        later = page.locator("#r-later")
        expect(later.get_by_role("button")).to_have_text(["JPG (2)", "HEIC (1)", "MP4 (2)"])
        self.expect_text("#msg", "Sorta has read the types you chose")
        self.expect_text("#r-tabs", "Tag for search (2)")
        expect(plan).to_contain_text("TXT2, all read")
        gate.release(2)
        self.button("JPG (2)").click()
        self.expect_text("#r-tabs", "Tag for search (4)")
        expect(later.get_by_role("button")).to_have_text(["HEIC (1)", "MP4 (2)"])
        expect(plan.get_by_role("checkbox", name="JPG")).to_be_checked()
        page.reload()
        expect(plan.get_by_role("checkbox", name="MP4")).not_to_be_checked()  # still waits
        expect(plan.get_by_role("checkbox", name="JPG")).to_be_checked()

    def test_a_type_can_be_taken_back_and_at_least_one_is_needed(self):
        from playwright.sync_api import expect
        gate = self.slow_ai()
        self.files("a.txt", "b.jpg")
        page = self.open(size=NARROW)
        plan = page.locator("#s-kinds")
        page.locator("#s-folder").fill(str(self.src))
        page.locator("#s-folder").press("Tab")
        for name in ("TXT", "JPG"):
            plan.get_by_role("checkbox", name=name).uncheck()
        self.begin("Tag for search")
        self.expect_text("#msg", "Choose at least one type of file to read")
        plan.get_by_role("checkbox", name="TXT").check()
        self.button("Read this folder").click()
        self.expect_text("#w-kinds", "JPG1 found, for later")
        page.locator("#w-kinds").get_by_role("checkbox", name="JPG").check()
        self.expect_text("#w-kinds", "JPG1 found, next")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), page.viewport_size["width"])
        gate.release(2)
        self.expect_text("#r-tabs", "Tag for search (2)")
        self.assertEqual(self.count("pending"), 0)
        page.locator("#s-folder").fill("/no/such/folder")
        page.locator("#s-folder").press("Tab")
        expect(plan).to_contain_text("There is no folder at /no/such/folder")

    def test_support_link(self):
        link = self.open().get_by_role("link", name="Buy me a coffee")
        self.assertEqual(link.get_attribute("href"), "https://buymeacoffee.com/IvanZdanovich")


class SelectionTest(PageTest):
    def setUp(self):
        super().setUp()
        self.bin = self.root / "Trash"
        self.bin.mkdir()

        def discard(src):
            return src.rename(self.bin / src.name)
        patch = mock.patch.object(safety, "to_trash", autospec=True, side_effect=discard)
        patch.start()
        self.addCleanup(patch.stop)

    def pick(self, *titles):
        for title in titles:
            self.page.get_by_role("checkbox", name=f"Select {title}").click()

    def test_a_selection_is_tagged_grouped_and_copied(self):
        self.add(4)
        page = self.open()
        self.pick("Invoice 000")
        page.get_by_role("checkbox", name="Select Invoice 002").click(modifiers=["Shift"])
        self.expect_text("#total", "3 of 4 items selected")
        page.locator("#p-tag").fill("topic:garden")
        page.keyboard.press("Enter")
        self.expect_text("#msg", "Tag added to 3 items")
        page.locator("#p-group").click()
        page.keyboard.type("health")
        page.keyboard.press("Enter")
        self.expect_text("#msg", "3 items now in Health")
        self.button("Copy 3 to library").click()
        self.expect_text("#msg", "3 copied into the library")
        self.expect_text("#total", "Select all 1 item")
        self.assertEqual(len(list((self.lib / "Health").iterdir())), 3)
        self.assertEqual(self.statuses(), {"Invoice 000": "applied", "Invoice 001": "applied", "Invoice 002": "applied", "Invoice 003": "analyzed"})

    def test_a_slow_count_never_leaves_actions_for_the_selection_before(self):
        self.add(3)
        page = self.open()
        self.pick("Invoice 000")
        self.button("Approve 1").wait_for()
        page.route("**/api/selection", lambda route: (page.wait_for_timeout(500), route.continue_()))
        self.pick("Invoice 001")
        self.assertEqual(page.evaluate("[...document.querySelectorAll('#selection button')].filter(b=>!b.disabled).length"), 0)
        page.locator("#p-tag").fill("topic:garden")
        page.locator("#p-tag").press("Enter")
        self.expect_text("#msg", "Tag added to 2 items")
        self.button("Approve 2").wait_for()

    def test_all_pages_can_be_selected_and_another_list_clears_it(self):
        self.add(70)
        page = self.open()
        page.locator("#pick-all").click()
        self.expect_text("#total", "70 of 70 items selected")
        self.button("Skip 70").click()
        self.expect_text("#msg", "70 skipped")
        self.list("Skipped")
        self.pick("Invoice 001")
        self.expect_text("#total", "1 of 70")
        page.locator("#q").fill("002")
        self.expect_text("#total", "Select all 1 item")
        self.assertFalse(page.locator("#selection").is_visible())

    def test_a_removed_item_leaves_all_items_at_once(self):
        from playwright.sync_api import expect
        self.add(2)
        page = self.open(path="queue=all")
        self.select("Invoice 000")
        self.button("Original to Trash…").click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("checkbox").check()
        self.button("Move 1 file to Trash", dialog).click()
        self.expect_text("#msg", "1 file moved to the Trash")
        expect(page.locator("#grid strong")).to_have_text(["Invoice 001"])
        everything = page.locator("#nav button", has_text="All items")
        expect(everything).to_have_text("All items1")
        self.list("In Trash")
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000"])
        page.locator("#undo").click()
        expect(everything).to_have_text("All items2")

    def test_originals_go_to_the_trash_and_come_back(self):
        self.add(2, status="approved")
        organize.apply(self.db, self.lib)
        self.add(1, "Letter")
        page = self.open(path="queue=all")
        page.locator("#pick-all").click()
        self.button("Move originals of 3 to Trash…").click()
        dialog = page.get_by_role("dialog")
        self.expect_text("#plan", "2 files with another copy")
        self.expect_text("#plan", "1 file without another copy")
        self.assertEqual(page.evaluate("document.activeElement.textContent"), "Cancel")
        self.button("Move 2 files to Trash", dialog).wait_for()
        dialog.get_by_role("checkbox").check()
        self.button("Move 3 files to Trash", dialog).wait_for()
        dialog.get_by_role("checkbox").uncheck()
        self.button("Move 2 files to Trash", dialog).click()
        self.expect_text("#msg", "2 files moved to the Trash")
        self.assertEqual([p.name for p in self.src.iterdir()], ["Letter 000.txt"])
        page.wait_for_selector("#undo:enabled")
        page.locator("#undo").click()
        self.expect_text("#msg", "2 put back from the Trash")
        self.assertEqual(len(list(self.src.iterdir())), 3)

    def test_undo_waits_until_it_knows_the_latest_action(self):
        self.add(2)
        page = self.open()
        self.expect_title("Invoice 000")
        page.locator("#pick-all").click()
        self.button("Approve 2").click()
        page.wait_for_selector("#undo:enabled")
        page.route(re.compile(r"/api/files/\d+$"), lambda route: (time.sleep(0.5), route.continue_()))
        page.locator("#nav button", has_text="Approved").click()
        self.expect_title("Invoice 000")
        page.locator("#pick-all").click()
        self.button("Copy 2 to library").click()
        self.expect_text("#msg", "2 copied into the library")
        self.assertTrue(page.locator("#undo").is_disabled())
        page.locator("#undo").click()
        page.locator("#nav button", has_text="Approved2").wait_for()
        self.assertEqual((self.count("approved"), self.count("applied")), (2, 0))

    def copies(self):
        """One item with two identical files, one of them in another folder."""
        self.add(2)
        (self.src / "Old").mkdir()
        (self.src / "Old" / "Invoice 000.txt").write_bytes((self.src / "Invoice 000.txt").read_bytes())
        scan.scan(self.db, [self.src], self.lib)

    def files(self):
        return sorted(str(p.relative_to(self.src)) for p in self.src.rglob("*.txt"))

    def test_details_move_one_particular_file_to_the_trash(self):
        self.copies()
        page = self.open()
        self.select("Invoice 000")
        self.assertEqual(self.button("Original to Trash…").count(), 0)  # with two files it would not say which
        button = page.get_by_role("button", name=f"Move {self.src}/Old/Invoice 000.txt to Trash…")
        path = page.locator(".copy .path", has_text="/Old/")
        self.assertLessEqual(path.bounding_box()["x"] + path.bounding_box()["width"], button.bounding_box()["x"])
        button.click()
        self.expect_text("#plan", "1 file with another copy")
        self.expect_text("#plan", f"Stays: {self.src}/Invoice 000.txt")
        self.assertEqual(page.locator("#plan input").count(), 0)
        self.button("Move 1 file to Trash").click()
        self.expect_text("#msg", "1 file moved to the Trash")
        self.assertEqual(self.files(), ["Invoice 000.txt", "Invoice 001.txt"])
        self.button("Original to Trash…").wait_for()

    def test_identical_copies_of_the_selection_stay_unless_ticked(self):
        self.copies()
        page = self.open()
        self.pick("Invoice 000")
        self.button("Move originals of 1 to Trash…").click()
        self.button("Move 1 file to Trash").wait_for()
        page.locator("#t-copies").check()
        self.expect_text("#plan", "nothing remains")
        self.button("Move 2 files to Trash").wait_for()
        page.locator("#t-copies").uncheck()
        self.button("Move 1 file to Trash").click()
        self.expect_text("#msg", "1 file moved to the Trash")
        self.assertEqual(self.files(), ["Invoice 001.txt", "Old/Invoice 000.txt"])
        page.wait_for_timeout(900)  # the button rests after its work, against double clicks
        self.pick("Invoice 001")  # the other one is still ticked
        self.button("Move originals of 2 to Trash…").click()
        page.locator("#t-alone").check()
        self.button("Move 2 files to Trash").click()
        self.expect_text("#msg", "2 files moved to the Trash")
        self.assertEqual(self.files(), [])

    def test_files_deleted_outside_leave_the_list_when_the_user_returns(self):
        from playwright.sync_api import expect
        self.add(3)
        page = self.open()
        self.select("Invoice 001")
        kept = (self.src / "Invoice 001.txt").rename(self.root / "elsewhere.txt")
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(page.locator("#grid strong")).to_have_text(["Invoice 000", "Invoice 002"])
        self.expect_title("Invoice 000")  # the next one opens
        expect(page.locator("#nav button", has_text="All items")).to_have_text("All items2")
        self.list("Not found")
        self.select("Invoice 001")
        self.expect_text("#f-target", str(self.src / "Invoice 001.txt"))
        self.assertEqual(self.button("Approve").count() + self.button("Show in Finder").count(), 0)
        kept.rename(self.src / "Invoice 001.txt")
        self.list("To review")
        expect(page.locator(".card")).to_have_count(3)

    def test_only_files_stay_unless_the_box_is_ticked(self):
        self.add(1)
        page = self.open()
        self.select("Invoice 000")
        self.button("Original to Trash…").click()
        self.assertTrue(page.locator("#t-go").is_disabled())
        page.locator("#t-alone").check()
        self.button("Move 1 file to Trash").click()
        self.expect_text("#msg", "1 file moved to the Trash")
        self.list("In Trash")
        self.expect_text("#grid", "Invoice 000")

    def test_set_aside_files_can_be_thrown_away_together(self):
        self.add(2)
        page = self.open()
        page.locator("#pick-all").click()
        self.button("Set aside 2").click()
        self.expect_text("#msg", "2 set aside")
        page.locator("#nav button", has_text="Set aside").click()
        self.button("Move all 2 to Trash…").click()
        page.locator("#t-alone").check()
        self.button("Move 2 files to Trash").click()
        self.expect_text("#people h3", "Set aside (0)")
        self.assertEqual(len(list(self.bin.iterdir())), 2)

    def test_new_names_are_shown_before_renaming(self):
        self.add(2)
        self.open()
        self.pick("Invoice 000")
        self.button("Rename 1…").click()
        self.expect_text("#plan", "Now Invoice 000.txt")
        self.button("Rename 1 file").click()
        self.expect_text("#msg", "1 renamed")
        self.assertEqual(sorted(p.name for p in self.src.iterdir())[1], "Invoice 001.txt")

    def test_decisions_are_undone_step_by_step(self):
        self.add(3)
        page = self.open()
        page.locator("#pick-all").click()
        self.button("Approve 3").click()
        self.expect_text("#undo", "Undo approving 3 items")
        self.list("Approved")
        self.select("Invoice 000")
        page.locator("#f-title").fill("My title")
        self.button("Save").click()
        self.expect_text("#undo", "Undo changes to 1 item")
        page.locator("#f-title").press("ControlOrMeta+z")  # undoes typing, not the step
        self.expect_text("#undo", "Undo changes to 1 item")
        page.reload()
        self.select("My title")
        page.locator("#view-title").click()
        page.keyboard.press("ControlOrMeta+z")
        self.expect_text("#msg", "1 item is as it was before")
        self.expect_title("Invoice 000")
        page.wait_for_selector("#undo:enabled")
        page.locator("#undo").click()
        self.expect_text("#msg", "3 items are as they were before")
        self.assertEqual(self.count("analyzed"), 3)

    def test_the_keyboard_selects_and_clears(self):
        self.add(2)
        page = self.open()
        self.expect_title("Invoice 000")  # opened by itself
        page.keyboard.press("j")
        self.expect_title("Invoice 001")
        page.keyboard.press("k")
        self.expect_title("Invoice 000")
        page.keyboard.press("x")
        self.expect_text("#total", "1 of 2 items selected")
        page.keyboard.press("Escape")
        self.expect_text("#total", "Select all 2 items")


class AccessibilityTest(PageTest):
    def scan(self, what):
        from axe_playwright_python.sync_playwright import Axe
        found = Axe().run(self.page).response
        for item in found["incomplete"]:  # what axe could not decide; read it in the test output
            print(f"axe undecided, {what}: {item['id']} on {len(item['nodes'])} elements")
        self.assertEqual([(v["id"], [n["target"] for n in v["nodes"]]) for v in found["violations"]], [], what)

    def check(self, scheme):
        self.add(3)
        self.add(1, "Letter", issue="damaged", issue_note="Cut short", proposed="Health", proposed_note="Fits")
        page = self.open(color_scheme=scheme)
        self.scan("list")
        self.select("Letter 000")
        self.scan("details")
        page.locator("#f-category").click()
        self.scan("list with a search field")
        page.keyboard.press("Escape")
        page.locator("#pick-all").click()
        page.wait_for_selector("#p-trash")
        self.scan("selection")
        page.locator("#p-trash").click()
        page.wait_for_selector("dialog[open]")
        self.scan("Trash question")
        page.keyboard.press("Escape")
        self.list("Problems")
        self.scan("problems")
        self.button("Set aside problems and copies…").click()
        page.wait_for_selector("dialog[open]")
        self.scan("dialog")
        self.button("Cancel").click()
        self.list_pane("Start")
        page.wait_for_selector("#people h3")
        self.scan("Start")
        for name in ("People (faces)", "Groups", "File names", "Workflows"):
            self.side(name)
            page.wait_for_selector("#side-body h3")
            page.wait_for_timeout(100)
            self.scan(name)
        self.list("To review")
        page.locator("#order").click()
        page.wait_for_selector("#menu:popover-open")
        self.scan("open list")
        page.keyboard.press("Escape")
        page = self.open(NARROW, color_scheme=scheme)
        self.scan("narrow list")
        self.select("Invoice 000")
        self.scan("narrow details")

    def test_axe_finds_nothing_in_light(self):
        self.check("light")

    def test_axe_finds_nothing_in_dark(self):
        self.check("dark")


if __name__ == "__main__":
    unittest.main()
