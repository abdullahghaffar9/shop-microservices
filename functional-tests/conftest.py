import base64
import os
import re
from pathlib import Path

import pytest
import pytest_html
from selenium import webdriver

SHOTS = Path("reports/screenshots")


@pytest.fixture(scope="session")
def base_url():
    return os.getenv("BASE_URL", "http://frontend:5000")


@pytest.fixture
def driver():
    browser = webdriver.Remote(os.getenv("SELENIUM_URL", "http://chrome:4444"),
                               options=webdriver.ChromeOptions())
    browser.implicitly_wait(5)
    browser.set_window_size(1280, 900)
    yield browser
    browser.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    browser = item.funcargs.get("driver")
    if report.when == "call" and report.failed and browser:
        SHOTS.mkdir(parents=True, exist_ok=True)
        image = browser.get_screenshot_as_png()
        (SHOTS / (re.sub(r"\W+", "_", item.name) + ".png")).write_bytes(image)
        report.extras = [pytest_html.extras.png(base64.b64encode(image).decode())]
