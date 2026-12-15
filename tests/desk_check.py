import os, sys, tempfile, subprocess, time
from playwright.sync_api import sync_playwright

temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = "sqlite:///" + temp.name.replace(chr(92), "/") + "/test.db"
server = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--port",
        "8160",
        "--no-access-log",
    ],
    cwd="BOBA",
)
try:
    time.sleep(3)
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True)
        p = b.new_page(viewport={"width": 1160, "height": 800})
        p.set_default_timeout(6000)
        p.on("pageerror", lambda e: print(e, flush=True))
        p.context.route("**/chat/models", lambda route: route.fulfill(json=[]))
        p.goto("http://127.0.0.1:8160")
        p.fill("[name=email]", "student@example.com")
        p.fill("[name=password]", "example-only")
        p.click(".primary")
        p.select_option("header select", "demo")
        p.click(".deskButton")
        p.fill(".deskTask", "Finish my Python assignment")
        p.click(".startTimer")
        p.wait_for_timeout(1200)
        p.click(".startTimer")
        assert p.inner_text(".digits").startswith("24:")
        p.click(".startTimer")

        p.click(".pet")
        assert "Purr" in p.inner_text(".deskHero")
        p.click(".deskTabs button:last-child")
        p.fill(".chatLine input", "Hello")
        p.click(".chatLine button")
        p.wait_for_function(
            "document.querySelector('.lastReply').textContent.includes('start small')"
        )
        p.click(".deskTabs button:first-child")
        if p.get_by_text("Float", exact=True).count():
            p.get_by_text("Float", exact=True).click()
            p.wait_for_timeout(1200)
            print(
                "floating",
                p.evaluate("!!window.documentPictureInPicture.window"),
                flush=True,
            )
            print(
                p.evaluate(
                    "window.documentPictureInPicture.window?.document.body.innerText"
                ),
                flush=True,
            )
            if p.evaluate("!!window.documentPictureInPicture.window"):
                print(
                    p.evaluate(
                        """()=>{const w=window.documentPictureInPicture.window;return [w.getComputedStyle(w.document.querySelector('.digits')).fontSize, w.document.querySelector('img').naturalWidth]}"""
                    ),
                    flush=True,
                )
                p.wait_for_function(
                    """()=>{let w=window.documentPictureInPicture.window;return w.getComputedStyle(w.document.querySelector('.digits')).fontSize==='46px' && w.document.querySelector('img').naturalWidth>0}"""
                )
                p.evaluate(
                    "window.documentPictureInPicture.window.document.querySelector('.startTimer').click()"
                )
                p.wait_for_timeout(300)
                assert (
                    p.evaluate(
                        "window.documentPictureInPicture.window.document.querySelector('.startTimer').innerText"
                    )
                    == "Resume"
                )
                p.evaluate(
                    "window.documentPictureInPicture.window.document.querySelector('.deskTop button').click()"
                )
                p.wait_for_selector(".deskDialog[open]")
                p.click(".startTimer")
        p.reload()
        p.click(".deskButton")
        assert p.inner_text(".digits").startswith("24:")
        p.evaluate("""()=>{const orig=Date.now;Date.now=()=>orig()+1550000}""")
        p.wait_for_selector("text=1 focus session today")
        p.click(".choices button:last-child")
        p.click(".startTimer")
        p.evaluate("""()=>{const orig=Date.now;Date.now=()=>orig()+305000}""")
        p.wait_for_timeout(1100)
        assert p.inner_text(
            ".digits"
        ) == "00:00" and "1 focus session today" in p.inner_text(".desk")
        p.set_viewport_size({"width": 375, "height": 730})

        p.click('[aria-label="Close desk buddy"]')
        assert p.evaluate("document.body.scrollWidth <= innerWidth")
        print("PASS", flush=True)
        b.close()
finally:
    server.terminate()
    server.wait()
    temp.cleanup()
