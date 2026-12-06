"""Optional real-browser workflow. Install Playwright and its Chromium to run."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import expect,sync_playwright
from waitress import create_server

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import create_app
from demo import CANDIDATE,RECRUITER,seed_demo


def login(page,base,email,password):
    page.goto(base+"/login")
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password",exact=True).fill(password)
    page.get_by_role("button",name="Sign in").click()


def exercise(base,passwords):
    with sync_playwright() as tool:
        opts={"headless":True}
        if os.getenv("BROWSER_EXECUTABLE"):
            opts["executable_path"]=os.environ["BROWSER_EXECUTABLE"]
        browser=tool.chromium.launch(**opts)
        try:
            desktop=browser.new_context(viewport={"width":1440,"height":1000},color_scheme="light")
            page=desktop.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            login(page,base,RECRUITER,passwords[RECRUITER])
            expect(page.get_by_role("heading",name="Recruitment overview")).to_be_visible()
            page.get_by_role("button",name="Theme").click()
            page.reload()
            expect(page.locator("html")).to_have_attribute("data-theme","dark")
            page.get_by_label("Opening",exact=True).select_option(label="Java Backend Developer")
            page.get_by_role("button",name="Apply filters").click()
            expect(page.locator(".metric").nth(1)).to_contain_text("4")
            page.get_by_role("link",name="New opening").click()
            page.get_by_label("Job title").fill("Browser test developer")
            page.get_by_label("Job description").fill("Build Java and SQL web services and review changes with Git.")
            page.locator("#required-skills").fill("java, sql, git")
            page.get_by_role("button",name="Publish opening").click()
            opening=page.url
            page.locator("#resumes").set_input_files([ROOT/"samples"/"Java_API.pdf",ROOT/"samples"/"Data_Reporting.docx"])
            expect(page.locator(".file-row")).to_have_count(2)
            page.get_by_role("button",name="Import and analyze").click()
            expect(page.locator("tbody tr")).to_have_count(2)
            for item in page.get_by_role("checkbox").all():
                item.check()
            page.get_by_role("button",name="Compare selected").click()
            expect(page.get_by_role("heading",name="Compare applications")).to_be_visible()
            page.goto(opening)
            page.locator("tbody tr").first.get_by_role("link").first.click()
            page.get_by_label("Review stage",exact=True).select_option("Shortlisted")
            page.get_by_label("Private review note").fill("Reviewed the project evidence.")
            page.get_by_role("button",name="Save review").click()
            expect(page.locator(".entry")).to_contain_text("Shortlisted")
            page.goto(opening)
            page.get_by_label("Stage",exact=True).select_option("Shortlisted")
            page.get_by_role("button",name="Filter",exact=True).click()
            expect(page.locator("tbody tr")).to_have_count(1)
            page.locator("summary").filter(has_text="Export").click()
            for label,suffix in [("PDF report",".pdf"),("Excel workbook",".xlsx")]:
                with page.expect_download() as download:
                    page.get_by_role("link",name=label).click()
                assert download.value.suggested_filename.endswith(suffix)
                assert download.value.failure() is None
            mobile=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
            phone=mobile.new_page()
            phone.on("pageerror",lambda e:errors.append(str(e)))
            login(phone,base,CANDIDATE,passwords[CANDIDATE])
            expect(phone.get_by_role("heading",name="My applications")).to_be_visible()
            phone.get_by_role("button",name="Menu").click()
            phone.locator("#sidebar").get_by_role("link",name="Browse openings").click()
            phone.get_by_role("link",name="Browser test developer",exact=True).click()
            phone.get_by_label("Resume file").set_input_files(ROOT/"samples"/"Java_Graduate.docx")
            phone.get_by_role("button",name="Submit application").click()
            expect(phone.get_by_role("heading",name="Resume recommendations")).to_be_visible()
            assert phone.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            phone.locator("summary").filter(has_text="Withdraw application").click()
            phone.get_by_role("checkbox").check()
            phone.get_by_role("button",name="Withdraw application").click()
            expect(phone.get_by_role("heading",name="My applications")).to_be_visible()
            assert not errors,errors
        finally:
            browser.close()


def main():
    with TemporaryDirectory() as directory:
        app=create_app({"TESTING":True,"INSTANCE_DIR":directory,"SECRET_KEY":"browser-test-secret"})
        with app.app_context():
            passwords=seed_demo()
        server=create_server(app,host="127.0.0.1",port=0,threads=4)
        worker=Thread(target=server.run,daemon=True)
        worker.start()
        try:
            exercise(f"http://127.0.0.1:{server.effective_port}",passwords)
        finally:
            server.task_dispatcher.shutdown()
            server.close()
            worker.join(timeout=2)
    print("Desktop and mobile browser scenarios passed.")


if __name__=="__main__":
    main()
