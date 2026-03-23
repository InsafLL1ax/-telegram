import os
import time
import json
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BASE_PATH = r"C:\Downloads\Telegram Desktop\ChatExport_2026"
PROGRESS_FILE = "progress.json"
LOG_FILE = "log.txt"

def log(text):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            return json.load(f).get("index", 0)
    return 0

def save_progress(index):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"index": index}, f)

def parse_posts():
    with open(os.path.join(BASE_PATH, "messages.html"), "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "lxml")

    messages = soup.find_all("div", class_="message")
    posts = []
    current_post = None

    for msg in messages:
        classes = msg.get("class", [])

        if "service" in classes:
            continue

        text_block = msg.find("div", class_="text")
        if text_block:
            for r in text_block.find_all("span", class_="reactions"):
                r.decompose()
            for c in text_block.find_all("div", class_="comments"):
                c.decompose()
            text = text_block.get_text("\n").strip()
        else:
            text = ""

        date = None
        date_tag = msg.find("div", class_="pull_right date details")
        if date_tag and date_tag.has_attr("title"):
            date_raw = date_tag["title"]  # пример: 13.09.2022 21:42:54 UTC+03:00
            date = ".".join(date_raw.split()[0].split(".")[:3])  # сокращённо: 13.09.202
        else:
            service_date = msg.find("div", class_="body details")
            if service_date:
                date_raw = service_date.get_text(strip=True)
                date = ".".join(date_raw.split()[0].split(".")[:3]) if "." in date_raw else None

        media = []
        for a in msg.find_all("a"):
            href = a.get("href")
            if href:
                full_path = os.path.join(BASE_PATH, href)
                if os.path.exists(full_path):
                    media.append(full_path)

        if "joined" not in classes:
            if current_post:
                posts.append(current_post)
            full_text = text + f"\nДата: {date}" if date else text
            current_post = {"text": full_text, "media": media}
        else:
            if current_post:
                current_post["media"].extend(media)

    if current_post:
        posts.append(current_post)

    return posts

#POST TO MAX
def post_to_max(page, post):
    text = post["text"]
    media = post["media"]

    try:
        page.wait_for_selector("div[contenteditable]", timeout=15000)
        editor = page.locator("div[contenteditable]").first
        editor.click()

        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")

        full_text = post["text"]
        editor.fill(full_text)

        if media:
            upload_btn = page.locator("button[aria-label='Загрузить файл']").first
            upload_btn.wait_for(state="visible", timeout=5000)
            upload_btn.click()
            time.sleep(0.5)

            first_menu_btn = page.locator("div[role='dialog'] button").first
            first_menu_btn.wait_for(state="visible", timeout=5000)
            first_menu_btn.click()
            time.sleep(0.5)

            file_input = page.locator("input[type='file']").first
            file_input.wait_for(state="attached", timeout=5000)
            file_input.set_input_files(media)
            log(f"📎 Загружаю файлов: {len(media)}")

            attaches = page.locator(".attaches .attach")
            for i in range(attaches.count()):
                attach = attaches.nth(i)
                if attach.locator(".progress").count():
                    attach.locator(".progress").wait_for(state="hidden", timeout=180000)

                file_path = media[i].lower()
                if file_path.endswith((".jpg", ".jpeg", ".png", ".gif")):
                    attach.locator("img").wait_for(state="attached", timeout=15000)
                elif file_path.endswith((".mp4", ".mov", ".avi")):
                    if attach.locator("video").count():
                        attach.locator("video").wait_for(state="attached", timeout=15000)
                    else:
                        attach.locator("img").wait_for(state="attached", timeout=15000)

        send_button = page.locator("button[aria-label='Отправить сообщение']").first
        send_button.wait_for(state="visible", timeout=10000)
        send_button.click()

        log(f"✅ Отправлено: {text[:30]}... | файлов: {len(media)}")

    except Exception as e:
        log(f"❌ Ошибка: {e}")


#MAIN
def main():
    log("🚀 Старт программы")
    posts = parse_posts()
    log(f"Найдено постов: {len(posts)}")
    start_index = load_progress()
    log(f"Продолжаем с: {start_index}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://max.ru")
        input("👉 Войди в MAX и нажми Enter...")

        for i in range(start_index, len(posts)):
            post = posts[i]

            if not post["text"] and not post["media"]:
                save_progress(i)
                continue

            log(f"📤 Пост {i+1}/{len(posts)}")
            post_to_max(page, post)
            save_progress(i)
            time.sleep(2)

        log("🎉 Все посты обработаны. Скрипт ждёт, браузер открыт.")
        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            log("🛑 Принудительное завершение пользователем")

if __name__ == "__main__":
    main()