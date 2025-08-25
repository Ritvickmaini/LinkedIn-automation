import time
import random
import pickle
from datetime import datetime
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException
)
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from urllib.parse import urlparse
import os

# ==========================
# CONFIG
# ==========================
LINKEDIN_EMAIL = "santoshk@findusonweb.com"
LINKEDIN_PASSWORD = "F@ce2076"
GOOGLE_SHEET_NAME = "LinkedIn Automation"
COOKIES_FILE = "linkedin_cookies.pkl"

COL_SENT_DATE = 4
COL_STATUS = 5
COL_INVITE_SENT_DATE = 6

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
    try:
        driver = uc.Chrome(options=options, headless=False)
        driver.set_page_load_timeout(30)
        return driver
    except WebDriverException as e:
        print(f"❌ Failed to start Chrome: {e}")
        exit()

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
# SEND MESSAGE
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

def send_linkedin_message(first_name, row_index):
    wait = WebDriverWait(driver, 30)
    message_text = f"Hi {first_name}, thanks for connecting! I’d love to invite you to our event."

    try:
        # Perform human-like scrolling to trigger message button
        smooth_human_scroll()

        # Click Message button
        message_btn = wait.until(EC.element_to_be_clickable((
            By.XPATH, "//button[starts-with(@aria-label, 'Message')]"
        )))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", message_btn)
        driver.execute_script("arguments[0].click();", message_btn)
        print(f"💬 Message button clicked for {first_name}")
    except TimeoutException:
        print(f"⚠ Could not find Message button for {first_name}")
        sheet.update_cell(row_index, COL_STATUS, "Message Button Not Found")
        return

    try:
        # Wait for chat box
        message_box = wait.until(EC.presence_of_element_located((
            By.XPATH, "//div[contains(@class,'msg-form__contenteditable') and @role='textbox']"
        )))
        driver.execute_script("arguments[0].focus();", message_box)
        time.sleep(1)
        message_box.send_keys(message_text)

        send_btn = wait.until(EC.element_to_be_clickable((
            By.XPATH, "//button[contains(@class,'msg-form__send-button')]"
        )))
        driver.execute_script("arguments[0].click();", send_btn)

        today = datetime.now().strftime("%Y-%m-%d")
        sheet.update_cell(row_index, COL_INVITE_SENT_DATE, today)
        sheet.update_cell(row_index, COL_STATUS, "Invite Sent")
        print(f"✅ Message sent to {first_name}")

        # Close the chat overlay
        try:
            close_btn = wait.until(EC.element_to_be_clickable((
                "//button[.//span[contains(text(),'®')]] | //button[.//svg[@data-test-icon='close-small']]"
            )))
            driver.execute_script("arguments[0].click();", close_btn)
            time.sleep(1)
            print("❌ Chat overlay closed")
        except TimeoutException:
            print("⚠ Could not find chat close button, continuing...")

    except Exception as e:
        print(f"⚠ Could not send message to {first_name}: {e}")
        sheet.update_cell(row_index, COL_STATUS, "Message Failed")

# ==========================
# HANDLE MAIN BUTTON
# ==========================
def handle_main_button(row_index, first_name):
    wait = WebDriverWait(driver, 10)

    # Scroll to ensure buttons are loaded
    smooth_human_scroll()

    # 1️⃣ Check if already connected (Message button exists)
    try:
        message_btn = wait.until(EC.presence_of_element_located((
            By.XPATH, f"//button[contains(@aria-label,'Message {first_name}')]"
        )))
        if message_btn:
            print(f"💬 Already connected — sending message to {first_name}")
            send_linkedin_message(first_name, row_index)
            return  # stop here, don't click connect
    except TimeoutException:
        pass

    # 2️⃣ Look for Connect / Invite buttons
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
            btn = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
            if btn:
                break
        except TimeoutException:
            continue

    if not btn:
        print(f"⚠ No main button found for {first_name}")
        sheet.update_cell(row_index, COL_STATUS, "Unknown")
        return

    # Scroll to button
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
    driver.execute_script("window.scrollBy(0, -50);")
    time.sleep(0.5)

    aria_label = (btn.get_attribute("aria-label") or "").lower()

    if "connect" in aria_label or "invite" in aria_label:
        print(f"🔹 Sending connection request to {first_name}")
        click_with_fallback(btn)
        time.sleep(random.uniform(1, 2))

        # Send button XPaths
        send_btn_xpaths = [
            "//button[@aria-label='Send now']",
            "//button[normalize-space()='Send without a note']",
            "//button[contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'send')]",
            "//button[contains(text(),'Send invitation')]",
            "//button[contains(@data-control-name,'send_invite')]"
        ]

        send_btn = None
        for xpath in send_btn_xpaths:
            try:
                send_btn = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
                if send_btn:
                    click_with_fallback(send_btn)
                    break
            except TimeoutException:
                continue

        if not send_btn:
            print(f"⚠ No final send button found for {first_name}")

        today = datetime.now().strftime("%Y-%m-%d")
        sheet.update_cell(row_index, COL_SENT_DATE, today)
        sheet.update_cell(row_index, COL_STATUS, "Pending")

    else:
        print(f"⚠ Button found but aria-label unclear for {first_name}")
        sheet.update_cell(row_index, COL_STATUS, "Unknown")

# ==========================
# CONNECTION STATUS
# ==========================
def check_connection_status(first_name):
    wait = WebDriverWait(driver, 5)
    try:
        wait.until(EC.presence_of_element_located((
            By.XPATH,
            f"//button[contains(@aria-label,'Message {first_name}')]"
        )))
        return "Accepted"
    except TimeoutException:
        pass

    try:
        driver.find_element(By.XPATH, "//button[.//span[normalize-space()='Pending']]")
        return "Pending"
    except NoSuchElementException:
        pass

    try:
        driver.find_element(By.XPATH, "//button[.//span[normalize-space()='Connect']]")
        return "Not Connected"
    except NoSuchElementException:
        try:
            driver.find_element(By.XPATH,
                f"//button[contains(@aria-label,'Invite {first_name} to connect')]"
            )
            return "Not Connected"
        except NoSuchElementException:
            return "Unknown"

# ==========================
# MAIN LOOP
# ==========================
rows = sheet.get_all_records()

for idx, row in enumerate(rows, start=2):
    profile_url = row.get("Profile_URL")
    if not profile_url:
        print(f"⚠ No profile URL for row {idx}, skipping.")
        continue

    first_name = extract_first_name_from_url(profile_url).strip()  # <-- add .strip()
# OR, if you read from the sheet:
# first_name = row.get("First_Name", "").strip()
    driver.get(profile_url)
    time.sleep(random.uniform(3, 6))

    # Small scroll to trigger lazy-load
    driver.execute_script("window.scrollBy(0, 300);")
    time.sleep(1)

    status = check_connection_status(first_name)
    sheet.update_cell(idx, COL_STATUS, status)

    if status == "Not Connected":
        handle_main_button(idx, first_name)
    elif status == "Accepted":
        print(f"✅ Already connected with {first_name}, skipping...")
        send_linkedin_message(first_name, idx)
    elif status == "Pending":
        print(f"⏳ Connection request to {first_name} still pending.")
    else:
        print(f"⚠ Unknown status for {first_name}")
print("✅ Script finished. Chrome will stay open until you close it manually.")
input("Press Enter to close...")
