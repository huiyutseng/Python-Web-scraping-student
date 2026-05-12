from selenium.webdriver.support.ui import WebDriverWait
from bs4 import BeautifulSoup as bs
import pandas as pd

# TODO 1：匯入 Selenium 基礎套件
# 提示：需要 webdriver、Options、By
# --- 請在此填寫 ---
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

# TODO 2：匯入顯式等待相關模組
# 提示：WebDriverWait 來自 selenium.webdriver.support.ui
#       EC (expected_conditions) 來自 selenium.webdriver.support
#       TimeoutException 來自 selenium.common.exceptions
# --- 請在此填寫 ---
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    TimeoutException,
    ElementNotInteractableException,
    NoSuchElementException,
)
from selenium.webdriver.support import expected_conditions as EC

# TODO 3：匯入 time 模組（用於 time.sleep()）
# --- 請在此填寫 ---
import time
import os


# 建立瀏覽器
def create_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")  # Chrome 瀏覽器在啟動時最大化視窗
    options.add_argument("--incognito")  # 無痕模式
    options.add_argument("--disable-popup-blocking")  # 停用 Chrome 的彈窗阻擋功能。
    # 反偵測
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    )
    options.add_argument(
        "--disable-blink-features=AutomationControlled"
    )  
    # 不要讓 Chrome 的 Blink 引擎暴露是 Selenium 自動控制的
    driver = webdriver.Chrome(options=options)

    return driver

def open_book_page(driver, wait):
    driver.get("https://www.mangaz.com/book/detail/157901")
    print("Pge title : " , driver.title)

    button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.open-viewer.book-begin.ga")))
    button.click()
    time.sleep(2)

    all_windows = driver.window_handles
    driver.switch_to.window(all_windows[-1])
    read_now = wait.until(EC.element_to_be_clickable((By.PARTIAL_LINK_TEXT, "すぐに読む")))
    read_now.click()
    time.sleep(3)

def create_save_folder():
    save_folder = "images" #設定資料夾名稱
    os.makedirs(save_folder, exist_ok=True) #如果沒有資料夾就建立
    return save_folder

def save_visible_images(driver,save_folder, total_image_count):
    img_elements = driver.find_elements(By.CSS_SELECTOR, "div.page_image img.image")#找出目前頁面上漫畫的圖片
    for image in img_elements:
        if image.is_displayed(): #只截圖看的到的
            file_path = os.path.join(save_folder,f"manga{total_image_count}.png")
            image.screenshot(file_path)
            print(f'成功儲存圖片:{file_path}')
            total_image_count += 1
    return total_image_count


def click_next_page(driver, wait):
    try:
        next_page = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR,"div.flip.flip-left")))
        next_page.click()
        print("已經翻到下一頁")
        time.sleep(2)
        return True
    except TimeoutException:
        print("已經到最後了")
        return False
    

def main():
    driver = create_driver()
    wait = WebDriverWait(driver, 10)

    open_book_page(driver, wait)
    save_folder = create_save_folder()
    total_image_count = 0

    
    while True:
        total_image_count = save_visible_images(driver, save_folder, total_image_count)
        has_next = click_next_page(driver, wait)
        if not has_next:
            break
    print(f"總共儲存 {total_image_count} 張圖片")    
    time.sleep(5)
    driver.quit()




if __name__ == "__main__":
    main()
