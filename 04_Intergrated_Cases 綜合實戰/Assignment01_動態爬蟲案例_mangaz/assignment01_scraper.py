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
    )  # 不要讓 Chrome 的 Blink 引擎暴露是 Selenium 自動控制的
    driver = webdriver.Chrome(options=options)
