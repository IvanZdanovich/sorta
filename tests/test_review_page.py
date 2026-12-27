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

from sorta import analyze, faces, folder_job, llama, llm, names, organize, safety, scan, server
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
        self.page.goto(self.url + path)
        self.page.wait_for_selector("#nav button", state="attached")
        return self.page

    def button(self, name, within=None):
        return (within or self.page).get_by_role("button", name=name, exact=True)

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
        box = self.button("Undo last").bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.click(x, y)
        page.wait_for_timeout(300)
        page.mouse.click(x, y)
        page.wait_for_timeout(1000)
        self.assertEqual(self.statuses(), {"Invoice 000": "applied", "Invoice 001": "analyzed"})
        self.button("Undo last").click()  # a deliberate second undo still works
        self.expect_text("#msg", "1 ")
        page.wait_for_selector("#undo:disabled")
        page.wait_for_timeout(200)
        self.assertEqual(self.count("applied"), 0)

    def test_buttons_send_nothing_while_their_request_runs(self):
        self.add(2, status="approved")
        page = self.open()
        sent = []
        page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
        page.route("**/api/apply", lambda route: (page.wait_for_timeout(400), route.continue_()))
        page.evaluate("document.getElementById('apply').click();document.getElementById('apply').click()")
        self.assertTrue(self.button("File approved").is_disabled())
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
        self.assertTrue(self.button("Undo last").is_enabled())

    def test_unsaved_title_is_kept_unless_the_user_agrees(self):
        self.add(3)
        self.db.execute("UPDATE files SET status='approved' WHERE title='Invoice 002'")
        self.db.commit()
        page = self.open()
        self.select("Invoice 000")
        for name in ("File approved", "Approve confident"):
            page.locator("#f-title").fill("My own title")
            self.answer(accept=False)
            self.button(name).click()
            self.assertEqual(len(self.asked), 1, name)
            self.expect_title("My own title")
        self.assertEqual(self.count("applied"), 0)
        self.answer(accept=True)
        self.button("File approved").click()
        self.expect_text("#msg", "1 copied")
        self.expect_title("Invoice 000")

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
                    self.button("Filters").click()
                page.locator("#nav button", has_text="Groups").click()
                self.expect_text("#people", "New group")
                self.button("Approve confident").click()
                self.expect_text("#msg", "approved")
                page.wait_for_timeout(1000)
                self.assertFalse(self.button("Show more").is_visible())
                self.db.execute("UPDATE files SET status='analyzed'")
                self.db.commit()

    def test_reload_keeps_queue_search_and_order_without_the_token(self):
        self.add(3, status="approved")
        for size in (WIDE, NARROW):
            with self.subTest(size=size):
                page = self.open(size)
                if size is NARROW:
                    self.button("Filters").click()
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
                page.goto(self.url.split("?")[0] + "?queue=names")
                self.expect_text("#people", "File names")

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
        self.button("Filters").click()
        for name in ("Start", "People (faces)", "Groups", "File names"):
            page.locator("#nav button", has_text=name).click()
            page.wait_for_selector("#people h3")
            page.wait_for_timeout(100)
            fits(name)


class FeedbackTest(PageTest):
    def pane(self, name, heading):
        self.page.locator("#nav button", has_text=name).click()
        self.expect_text("#people h3:first-child", heading)

    def test_filing_shows_a_count_until_it_ends(self):
        self.add(12, status="approved")
        from playwright.sync_api import expect
        copy = safety.copy

        def slow_copy(*args):
            time.sleep(0.15)
            return copy(*args)
        page = self.open()
        page.clock.install()
        page.reload()
        with mock.patch.object(safety, "copy", slow_copy):
            self.button("File approved").click()
            expect(page.locator("#msg")).to_have_text(re.compile(r"^Filing [1-9]\d* of 12$"))
            page.clock.fast_forward(7000)  # ordinary messages are gone by then
            self.assertRegex(page.locator("#msg").text_content(), r"^Filing \d+ of 12$")
            page.reload()  # the work goes on, and so does the count
            self.expect_text("#msg", "of 12")
            expect(page.locator("#msg")).not_to_contain_text("of 12")
        self.assertEqual(self.count("applied"), 12)
        self.expect_text("#nav button:has-text('Filed')", "12")

    def test_undo_refreshes_the_open_pane_and_keeps_typed_text(self):
        self.add(2, status="approved")
        organize.apply(self.db, self.lib)
        names.save_pattern(self.db, "document", "{title}")
        self.open()
        self.pane("File names", "Folders")
        self.button("Rename all 2").click()
        self.expect_text("#people", "All filed items follow the patterns")
        self.page.locator("#p-media").fill("{yyyy}_{who}")
        self.button("Undo last").click()
        self.expect_text("#msg", "2 old names restored")
        self.expect_text("#people", "Rename all 2")
        self.assertEqual(self.page.locator("#p-media").input_value(), "{yyyy}_{who}")

    def test_undo_refreshes_groups_and_set_aside(self):
        self.add(1, issue="damaged", issue_note="Cut short")
        self.add(1, "Letter", proposed="Health", proposed_note="Fits")
        organize.triage(self.db, self.lib)
        self.open()
        self.pane("Set aside", "Set aside (1)")
        self.button("Undo last").click()
        self.expect_text("#msg", "1 moved back")
        self.expect_text("#people h3", "Set aside (0)")
        self.db.execute("UPDATE files SET status='approved' WHERE title LIKE 'Letter%'")
        self.db.commit()
        organize.apply(self.db, self.lib)
        self.pane("Groups", "Suggested moves")
        self.button("Move").click()
        self.expect_text("#people", "No suggestions")
        built_in = self.page.locator("#people details", has_text="Built-in document groups")
        built_in.locator("summary").click()
        health = built_in.locator(".group", has=self.page.get_by_text("Health", exact=True))
        self.assertIn("1 item", health.text_content())
        self.button("Undo last").click()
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


class ReviewFlowTest(PageTest):
    def test_edit_approve_file_and_undo(self):
        self.add(2)
        self.open()
        self.select("Invoice 000")
        self.page.locator("#f-title").fill("Hosting March")
        self.page.locator("#f-category").select_option("Health")
        self.button("Approve").click()
        self.expect_title("Invoice 001")
        self.button("File approved").click()
        self.expect_text("#msg", "1 copied into the library")
        f = self.row("Invoice 000")
        self.assertEqual((f["title"], f["status"], Path(f["library_path"]).parent), ("Hosting March", "applied", self.lib / "Health"))
        self.assertTrue(Path(f["library_path"]).is_file())
        self.page.wait_for_selector("#undo:enabled")
        self.button("Undo last").click()
        self.expect_text("#msg", "1 taken out of the library. The copies are in _To Verify/Undone Copies")
        self.assertEqual(self.count("analyzed"), 2)
        self.assertEqual(len(list((self.lib / organize.VERIFY / "Undone Copies").iterdir())), 1)
        self.assertEqual(len(list(self.src.iterdir())), 2)

    def test_set_aside_and_put_back(self):
        self.add(1, issue="damaged", issue_note="Cut short")
        original = self.src / "Invoice 000.txt"
        page = self.open()
        self.button("Set aside…").click()
        dialog = page.get_by_role("dialog")
        self.assertIn("Cut short", dialog.text_content())
        page.keyboard.press("Escape")
        self.assertTrue(original.exists())
        self.assertEqual(page.evaluate("document.activeElement.id"), "triage")
        self.button("Set aside…").click()
        self.button("Move them", dialog).click()
        self.expect_text("#msg", "1 set aside for checking")
        self.assertFalse(original.exists())
        page.locator("#nav button", has_text="Set aside").click()
        self.button("Put back").click()
        self.expect_text("#msg", "Back in its original place")
        self.assertTrue(original.exists())

    def test_hints_show_on_hover_and_keyboard_focus(self):
        self.add(1)
        page = self.open()
        page.locator("#confident").hover()
        self.expect_text("#tip:popover-open", "No files move yet")
        page.mouse.move(640, 700)
        page.wait_for_selector("#tip", state="hidden")
        page.locator("#order").focus()
        page.keyboard.press("Tab")
        self.expect_text("#tip:popover-open", "No files move yet")
        self.select("Invoice 000")
        unexplained = page.evaluate("[...document.querySelectorAll('header button,header select,aside button')]"
                                    ".filter(n=>!n.dataset.hint||n.getAttribute('aria-description')!==n.dataset.hint).map(n=>n.textContent)")
        self.assertEqual(unexplained, [])


class DropdownTest(PageTest):
    def box(self, selector):
        return self.page.locator(selector).bounding_box()

    def test_the_list_opens_beside_the_box_and_a_click_chooses(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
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
        page.locator("#order").click()
        page.locator("#menu").get_by_role("option", name="Oldest").click()
        self.assertEqual(page.locator("#order").input_value(), "oldest")
        self.expect_text(".card:first-child", "Invoice 001")

    def test_the_keyboard_chooses_and_letters_are_no_shortcuts(self):
        self.add(2)
        page = self.open()
        self.select("Invoice 000")
        page.locator("#f-category").focus()
        page.keyboard.press("Enter")
        page.wait_for_selector("#menu:popover-open")
        page.keyboard.type("heal")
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
        self.button("Start", self.page.locator("#people")).click()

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
        for summary in page.locator(".task > div > details > summary").all():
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
        self.button("Undo last").click()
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
        self.button("Start", page.locator("#people")).click()
        self.expect_text("#msg", "Unknown part {nope}")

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
        self.button("Start", page.locator("#people")).click()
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
            self.button("Start", self.page.locator("#people")).click()
            self.expect_text("#r-notes", "Ollama is not reachable")

    def test_support_link(self):
        link = self.open().get_by_role("link", name="Buy me a coffee")
        self.assertEqual(link.get_attribute("href"), "https://buymeacoffee.com/IvanZdanovich")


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
        self.button("Set aside…").click()
        page.wait_for_selector("dialog[open]")
        self.scan("dialog")
        self.button("Close").click()
        for name in ("Start", "People (faces)", "Groups", "File names"):
            page.locator("#nav button", has_text=name).click()
            page.wait_for_selector("#people h3")
            page.wait_for_timeout(100)
            self.scan(name)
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
