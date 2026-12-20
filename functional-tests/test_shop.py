"""Browser tests of the running application: every click crosses all the services."""
from selenium.webdriver.common.by import By

LIMITED = "Limited Edition Webcam"


def row(driver, product):
    return driver.find_element(By.CSS_SELECTOR, f'tr[data-product="{product}"]')


def stock(driver, product):
    return int(row(driver, product).find_element(By.CLASS_NAME, "stock").text)


def buy(driver, product, quantity):
    product_row = row(driver, product)
    box = product_row.find_element(By.NAME, "quantity")
    box.clear()
    box.send_keys(str(quantity))
    product_row.find_element(By.TAG_NAME, "button").click()


def notice(driver):
    return driver.find_element(By.ID, "notice").text


def test_product_page_lists_catalogue(driver, base_url):
    driver.get(base_url)
    assert "Products" in driver.title
    assert len(driver.find_elements(By.CSS_SELECTOR, "tr[data-product]")) == 5


def test_navigation_between_pages(driver, base_url):
    driver.get(base_url)
    driver.find_element(By.LINK_TEXT, "Orders").click()
    assert driver.find_element(By.TAG_NAME, "h1").text == "Recent orders"
    driver.find_element(By.LINK_TEXT, "Products").click()
    assert driver.find_element(By.TAG_NAME, "h1").text == "Products"


def test_buying_creates_order_and_reduces_stock(driver, base_url):
    driver.get(base_url)
    before = stock(driver, "Wireless Mouse")
    buy(driver, "Wireless Mouse", 3)
    assert "placed" in notice(driver)
    order = driver.find_element(By.CSS_SELECTOR, "tr[data-order]").text
    assert "Wireless Mouse" in order and "Rs 9,600" in order
    driver.get(base_url)
    assert stock(driver, "Wireless Mouse") == before - 3


def test_order_larger_than_stock_is_refused(driver, base_url):
    driver.get(base_url)
    before = stock(driver, LIMITED)
    buy(driver, LIMITED, before + 1)
    assert notice(driver) == "not enough stock"
    driver.get(base_url)
    assert stock(driver, LIMITED) == before


def test_browser_blocks_zero_quantity(driver, base_url):
    driver.get(base_url)
    buy(driver, LIMITED, 0)
    assert driver.find_element(By.TAG_NAME, "h1").text == "Products"
