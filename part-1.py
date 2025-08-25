import time
import random
import pickle
from datetime import datetime
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
from urllib.parse import urlparse

# ==========================
# CONFIG
# ==========================
LINKEDIN_EMAIL = "santoshk@findusonweb.com"
LINKEDIN_PASSWORD = "F@ce2076"
GOOGLE_SHEET_NAME = "LinkedIn Automation"
COOKIES_FILE = "linkedin_cookies.pkl"
DAILY_LIMIT = 14

COL_SENT_DATE = 4
COL_STATUS = 5
COL_NOTE_SENT = 6

# Connection note
CONNECTION_NOTE = """Hi {first_name},
 I came across your profile and wanted to connect. I’m organising the Business Innovation Expo at London Olympia, bringing together business leaders and innovators. Let’s connect and explore if this event could help your business gain exposure, network, and generate leads."""

# ==========================
# GOOGLE SHEETS
# ==========================
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
sheet = client.open(GOOGLE_SHEET_NAME).sheet1

# ==========================
# DRIVER SETUP
# ==========================
def init_driver():
    options = uc.ChromeOptions()
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-notifications")
    driver = uc.Chrome(options=options, headless=True)
    driver.set_page_load_timeout(30)
    return driver

driver = init_driver()

# ==========================
# LOGIN / COOKIE LOAD
# ==========================
def login_or_load_cookies():
    driver.get("https://www.linkedin.com")
    time.sleep(3)
    if os.path.exists(COOKIES_FILE):
        print("🔹 Loading cookies...")
        cookies = pickle.load(open(COOKIES_FILE, "rb"))
        for cookie in cookies:
            if 'sameSite' in cookie:
                cookie['sameSite'] = 'Strict'
            driver.add_cookie(cookie)
        driver.get("https://www.linkedin.com/feed/")
        time.sleep(random.uniform(3,5))
        print("✅ Logged in using cookies")
    else:
        print("🔹 Logging in manually...")
        driver.get("https://www.linkedin.com/login")
        time.sleep(random.uniform(2, 4))
        driver.find_element(By.ID, "username").send_keys(LINKEDIN_EMAIL)
        driver.find_element(By.ID, "password").send_keys(LINKEDIN_PASSWORD)
        driver.find_element(By.ID, "password").send_keys(Keys.RETURN)
        time.sleep(random.uniform(4, 6))
        pickle.dump(driver.get_cookies(), open(COOKIES_FILE, "wb"))
        print("✅ Logged in and cookies saved")

login_or_load_cookies()

# ==========================
# HELPERS
# ==========================
def click_with_fallback(btn):
    try:
        btn.click()
    except:
        driver.execute_script("arguments[0].click();", btn)

def extract_first_name_from_url(profile_url):
    path = urlparse(profile_url).path
    name_part = path.strip("/").split("/")[1] if len(path.strip("/").split("/")) > 1 else ""
    first_name = name_part.split("-")[0] if name_part else ""
    return first_name.capitalize()

# ==========================
# SCROLL
# ==========================
def smooth_human_scroll():
    """Scroll down smoothly like a human, faster and natural."""
    total_height = driver.execute_script("return document.body.scrollHeight")
    scroll_position = 0

    while scroll_position < total_height:
        increment = random.randint(80, 150)
        scroll_position = min(scroll_position + increment, total_height)

        driver.execute_script(f"window.scrollTo(0, {scroll_position});")
        time.sleep(random.uniform(0.05, 0.15))

        if random.random() < 0.05:
            micro_move = random.randint(10, 30)
            driver.execute_script(f"window.scrollBy(0, {-micro_move});")
            time.sleep(random.uniform(0.02, 0.05))


# ==========================
# SEND CONNECTION REQUEST
# ==========================
def send_connection_request(first_name, row_index):
    wait = WebDriverWait(driver, 15)
    smooth_human_scroll()

    # Look for Connect / Invite button
    connect_btn_xpaths = [
        f"//button[contains(@aria-label, 'Invite {first_name} to connect')]",
        f"//button[contains(@aria-label, 'Connect with {first_name}')]",
        "//button[normalize-space()='Connect']",
        "//button[normalize-space()='Follow']",
        "//button[contains(@data-control-name,'connect')]",
    ]

    btn = None
    for xpath in connect_btn_xpaths:
        try:
            btn = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
            if btn:
                break
        except:
            continue

    if not btn:
        print(f"⚠ No connect button found for {first_name}")
        sheet.update_cell(row_index, COL_STATUS, "Connect Button Not Found")
        return False

    click_with_fallback(btn)
    time.sleep(random.uniform(1, 2))

    # Add note if possible
    try:
        add_note_btn = driver.find_element(By.XPATH, "//button[normalize-space()='Add a note']")
        click_with_fallback(add_note_btn)
        time.sleep(0.5)
        note_box = driver.find_element(By.XPATH, "//textarea[@name='message']")
        note_box.send_keys(CONNECTION_NOTE.format(first_name=first_name))
        send_btn = driver.find_element(By.XPATH, "//button[normalize-space()='Send']")
        click_with_fallback(send_btn)
        print(f"✅ Connection request with note sent to {first_name}")
        sheet.update_cell(row_index, COL_SENT_DATE, datetime.now().strftime("%Y-%m-%d"))
        sheet.update_cell(row_index, COL_STATUS, "Pending")
        sheet.update_cell(row_index, COL_NOTE_SENT, "Yes")
        return True
    except:
        # If no note option, just send request
        try:
            send_btn = driver.find_element(By.XPATH, "//button[normalize-space()='Send now']")
            click_with_fallback(send_btn)
            print(f"✅ Connection request sent to {first_name} (no note)")
            sheet.update_cell(row_index, COL_SENT_DATE, datetime.now().strftime("%Y-%m-%d"))
            sheet.update_cell(row_index, COL_STATUS, "Pending")
            return True
        except:
            print(f"⚠ Failed to send request to {first_name}")
            sheet.update_cell(row_index, COL_STATUS, "Failed")
            return False

# ==========================
# MAIN LOOP
# ==========================
rows = sheet.get_all_records()
sent_today = 0

for idx, row in enumerate(rows, start=2):
    if sent_today >= DAILY_LIMIT:
        print(f"✅ Daily limit of {DAILY_LIMIT} reached. Stopping.")
        break

    profile_url = row.get("Profile_URL")
    if not profile_url:
        print(f"⚠ No profile URL for row {idx}, skipping.")
        continue

    first_name = extract_first_name_from_url(profile_url).strip()
    driver.get(profile_url)
    time.sleep(random.uniform(3, 6))
    driver.execute_script("window.scrollBy(0, 300);")
    time.sleep(1)

    success = send_connection_request(first_name, idx)
    if success:
        sent_today += 1
        time.sleep(random.uniform(60, 120))  # human-like delay between requests

print("✅ Script finished for today. Chrome will stay open until you close it manually.")
input("Press Enter to close Chrome...")
