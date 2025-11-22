import time
import random
import traceback
import json
import os
from typing import List, Dict, Optional, Any
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from config import settings


class BrowserScraper:
    
    def __init__(self, headless: bool = False):
        self.headless = headless
        self.driver = None
        self._init_driver()
    
    def _init_driver(self):
        print("[BROWSER] Initializing Chrome driver...")
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument("--headless")
        else:
            chrome_options.add_argument("--start-maximized")
        
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_experimental_option("detach", True)
        
        if not self.headless:
            chrome_options.add_experimental_option("detach", True)
            print("[BROWSER] Browser will stay open (detach mode enabled)")
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(30)
            self.driver.implicitly_wait(10)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            print("[BROWSER] Chrome driver initialized successfully")
            print(f"[BROWSER] Window size: {self.driver.get_window_size()}")
        except Exception as e:
            print(f"[BROWSER] ERROR: Failed to initialize Chrome driver: {e}")
            print(f"[BROWSER] Traceback: {traceback.format_exc()}")
            raise
    
    def close(self):
        if self.driver:
            try:
                self.driver.quit()
                print("[BROWSER] Browser closed")
            except Exception as e:
                print(f"[BROWSER] Error closing browser: {e}")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class InstagramBrowserScraper:
    
    def __init__(self, headless: bool = False, username: Optional[str] = None, password: Optional[str] = None):
        print("=" * 80)
        print("[INSTAGRAM SCRAPER] ========== INITIALIZING InstagramBrowserScraper ==========")
        self.headless = headless
        self.scraper = None
        self.username = username or settings.instagram_username
        self.password = password or settings.instagram_password
        self.logged_in = False
        
        session_path = settings.session_storage_path
        if not os.path.isabs(session_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            if session_path.startswith("./"):
                session_path = session_path[2:]
            elif session_path.startswith("."):
                session_path = session_path[1:].lstrip("/")
            self.session_storage_path = os.path.join(script_dir, session_path)
        else:
            self.session_storage_path = session_path
        
        self.session_storage_path = os.path.abspath(self.session_storage_path)
        print(f"[INSTAGRAM SCRAPER] Resolved session storage path to: {self.session_storage_path}")
        print(f"[INSTAGRAM SCRAPER] Session file will be saved/loaded from: {self.session_storage_path}")
        
        print(f"[INSTAGRAM SCRAPER] headless={headless}")
        print(f"[INSTAGRAM SCRAPER] username parameter: {username}")
        print(f"[INSTAGRAM SCRAPER] password parameter: {'*' * len(password) if password else 'None'}")
        print(f"[INSTAGRAM SCRAPER] settings.instagram_username: {settings.instagram_username}")
        print(f"[INSTAGRAM SCRAPER] settings.instagram_password: {'*' * len(settings.instagram_password) if settings.instagram_password else 'None'}")
        print(f"[INSTAGRAM SCRAPER] Final username: {self.username}")
        print(f"[INSTAGRAM SCRAPER] Final password: {'*' * len(self.password) if self.password else 'None'}")
        print(f"[INSTAGRAM SCRAPER] Session storage path: {self.session_storage_path}")
        print("=" * 80)
    
    def _save_session(self, driver):
        print("[INSTAGRAM SCRAPER] ========== SAVING SESSION ==========")
        try:
            current_url = driver.current_url
            print(f"[INSTAGRAM SCRAPER] Current URL before saving session: {current_url}")
            
            if current_url.startswith("data:"):
                print("[INSTAGRAM SCRAPER] Browser is on data: URL, navigating to Instagram first...")
                try:
                    driver.get("https://www.instagram.com/")
                    self._human_delay(2.0, 3.0)
                    current_url = driver.current_url
                    print(f"[INSTAGRAM SCRAPER] Navigated to: {current_url}")
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Warning: Could not navigate to Instagram: {e}")
            
            print("[INSTAGRAM SCRAPER] Getting cookies...")
            cookies = driver.get_cookies()
            print(f"[INSTAGRAM SCRAPER] Retrieved {len(cookies)} cookies")
            for cookie in cookies[:5]:
                print(f"[INSTAGRAM SCRAPER] Cookie: {cookie.get('name')} = {cookie.get('value', '')[:20]}...")
            
            print("[INSTAGRAM SCRAPER] Getting localStorage...")
            try:
                localStorage_data = driver.execute_script("""
                    try {
                        var items = {};
                        for (var i = 0; i < localStorage.length; i++) {
                            var key = localStorage.key(i);
                            items[key] = localStorage.getItem(key);
                        }
                        return items;
                    } catch (e) {
                        return {};
                    }
                """)
                print(f"[INSTAGRAM SCRAPER] Retrieved {len(localStorage_data)} localStorage items")
                for key in list(localStorage_data.keys())[:5]:
                    val = str(localStorage_data[key])
                    print(f"[INSTAGRAM SCRAPER] localStorage: {key} = {val[:30]}...")
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Warning: Could not read localStorage: {e}")
                localStorage_data = {}
            
            print("[INSTAGRAM SCRAPER] Getting sessionStorage...")
            try:
                sessionStorage_data = driver.execute_script("""
                    try {
                        var items = {};
                        for (var i = 0; i < sessionStorage.length; i++) {
                            var key = sessionStorage.key(i);
                            items[key] = sessionStorage.getItem(key);
                        }
                        return items;
                    } catch (e) {
                        return {};
                    }
                """)
                print(f"[INSTAGRAM SCRAPER] Retrieved {len(sessionStorage_data)} sessionStorage items")
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Warning: Could not read sessionStorage: {e}")
                sessionStorage_data = {}
            
            session_data = {
                "cookies": cookies,
                "localStorage": localStorage_data,
                "sessionStorage": sessionStorage_data,
                "saved_at": datetime.now().isoformat(),
                "username": self.username
            }
            
            session_dir = os.path.dirname(self.session_storage_path) if os.path.dirname(self.session_storage_path) else "."
            print(f"[INSTAGRAM SCRAPER] Creating directory if needed: {session_dir}")
            os.makedirs(session_dir, exist_ok=True)
            
            abs_path = os.path.abspath(self.session_storage_path)
            print(f"[INSTAGRAM SCRAPER] Writing session to: {abs_path}")
            with open(self.session_storage_path, 'w') as f:
                json.dump(session_data, f, indent=2)
            
            if os.path.exists(self.session_storage_path):
                file_size = os.path.getsize(self.session_storage_path)
                print(f"[INSTAGRAM SCRAPER] ✅ Session saved successfully!")
                print(f"[INSTAGRAM SCRAPER] 📁 File: {abs_path}")
                print(f"[INSTAGRAM SCRAPER] 📊 Size: {file_size} bytes")
                print(f"[INSTAGRAM SCRAPER] ⏰ Saved at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                print("[INSTAGRAM SCRAPER] ========== SESSION SAVE COMPLETE ==========")
                return True
            else:
                print(f"[INSTAGRAM SCRAPER] ❌ ERROR: Session file was not created at {abs_path}")
                return False
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] ERROR saving session: {e}")
            traceback.print_exc()
            print(f"[INSTAGRAM SCRAPER] Session storage path: {self.session_storage_path}")
            print(f"[INSTAGRAM SCRAPER] Current directory: {os.getcwd()}")
            return False
    
    def _load_session(self, driver):
        print("[INSTAGRAM SCRAPER] Attempting to load saved session...")
        try:
            if not os.path.exists(self.session_storage_path):
                print(f"[INSTAGRAM SCRAPER] No saved session found at: {self.session_storage_path}")
                return False
            
            print(f"[INSTAGRAM SCRAPER] Reading session file: {self.session_storage_path}")
            with open(self.session_storage_path, 'r') as f:
                session_data = json.load(f)
            
            print(f"[INSTAGRAM SCRAPER] Loaded session saved at: {session_data.get('saved_at')}")
            print(f"[INSTAGRAM SCRAPER] Session username: {session_data.get('username')}")
            
            print("[INSTAGRAM SCRAPER] Navigating to Instagram homepage...")
            driver.get("https://www.instagram.com/")
            self._human_delay(2.0, 3.0)
            
            if "cookies" in session_data and len(session_data['cookies']) > 0:
                print(f"[INSTAGRAM SCRAPER] Restoring {len(session_data['cookies'])} cookies...")
                cookies_added = 0
                for cookie in session_data['cookies']:
                    try:
                        if 'expiry' in cookie:
                            expiry = cookie['expiry']
                            if expiry and expiry < time.time():
                                print(f"[INSTAGRAM SCRAPER] Skipping expired cookie: {cookie.get('name')}")
                                continue
                        driver.add_cookie(cookie)
                        cookies_added += 1
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Warning: Could not add cookie {cookie.get('name')}: {e}")
                print(f"[INSTAGRAM SCRAPER] Successfully added {cookies_added} cookies")
            else:
                print("[INSTAGRAM SCRAPER] No cookies in session data")
            
            print("[INSTAGRAM SCRAPER] Refreshing page after adding cookies...")
            driver.get("https://www.instagram.com/")
            self._human_delay(2.0, 3.0)
            
            if "localStorage" in session_data and len(session_data['localStorage']) > 0:
                print(f"[INSTAGRAM SCRAPER] Restoring {len(session_data['localStorage'])} localStorage items...")
                for key, value in session_data['localStorage'].items():
                    try:
                        if value is None:
                            value = ""
                        driver.execute_script(f"localStorage.setItem({json.dumps(key)}, {json.dumps(value)});")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Warning: Could not restore localStorage key {key}: {e}")
            
            if "sessionStorage" in session_data and len(session_data['sessionStorage']) > 0:
                print(f"[INSTAGRAM SCRAPER] Restoring {len(session_data['sessionStorage'])} sessionStorage items...")
                for key, value in session_data['sessionStorage'].items():
                    try:
                        if value is None:
                            value = ""
                        driver.execute_script(f"sessionStorage.setItem({json.dumps(key)}, {json.dumps(value)});")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Warning: Could not restore sessionStorage key {key}: {e}")
            
            print("[INSTAGRAM SCRAPER] Refreshing page after restoring storage...")
            driver.refresh()
            self._human_delay(3.0, 5.0)
            
            print("[INSTAGRAM SCRAPER] Checking if session is valid...")
            current_url = driver.current_url
            print(f"[INSTAGRAM SCRAPER] Current URL after session load: {current_url}")
            
            is_on_login = self._is_actually_on_login_page(current_url, driver)
            print(f"[INSTAGRAM SCRAPER] Is on login page: {is_on_login}")
            
            if not is_on_login:
                print("[INSTAGRAM SCRAPER] Session restored successfully! Already logged in.")
                self.logged_in = True
                return True
            else:
                print("[INSTAGRAM SCRAPER] Session expired or invalid, need to login again")
                return False
                
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] ERROR loading session: {e}")
            traceback.print_exc()
            return False
    
    def _is_actually_on_login_page(self, url, driver):
        from urllib.parse import urlparse
        try:
            parsed = urlparse(url)
            path = parsed.path.lower()
            
            if path == "/accounts/login/" or path == "/accounts/login":
                return True
            
            if path.startswith("/accounts/auth/"):
                return True
            
            if "challenge" in url.lower():
                return True
            
            try:
                login_inputs = driver.find_elements(By.CSS_SELECTOR, "input[name='username'], input[name='password']")
                if len(login_inputs) >= 2:
                    page_title = driver.title.lower()
                    if "log in" in page_title or "login" in page_title:
                        return True
            except Exception:
                pass
            
            return False
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] Error checking login page: {e}")
            return False
    
    def _human_delay(self, min_seconds: float = 1.0, max_seconds: float = 3.0):
        delay = random.uniform(min_seconds, max_seconds)
        print(f"[INSTAGRAM SCRAPER] Human delay: {delay:.2f}s")
        time.sleep(delay)
    
    def _scroll_page(self, driver, scrolls: int = 3):
        print(f"[INSTAGRAM SCRAPER] Scrolling page {scrolls} times")
        for i in range(scrolls):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            self._human_delay(1.0, 2.0)
    
    def _login(self, driver):
        print("=" * 80)
        print("[INSTAGRAM SCRAPER] ========== LOGIN FUNCTION CALLED ==========")
        print(f"[INSTAGRAM SCRAPER] logged_in status: {self.logged_in}")
        print(f"[INSTAGRAM SCRAPER] username provided: {bool(self.username)}")
        print(f"[INSTAGRAM SCRAPER] password provided: {bool(self.password)}")
        print(f"[INSTAGRAM SCRAPER] Using existing driver instance: {driver is not None}")
        print(f"[INSTAGRAM SCRAPER] Driver current URL: {driver.current_url if driver else 'N/A'}")
        print("=" * 80)
        
        if self.logged_in:
            print("[INSTAGRAM SCRAPER] Already logged in, skipping login")
            return True
        
        if not driver:
            print("[INSTAGRAM SCRAPER] ERROR: No driver provided to _login")
            return False
        
        if not self.username or not self.password:
            print("[INSTAGRAM SCRAPER] ERROR: No username/password provided, skipping login")
            print(f"[INSTAGRAM SCRAPER] username: {self.username}")
            print(f"[INSTAGRAM SCRAPER] password: {'*' * len(self.password) if self.password else 'None'}")
            return False
        
        print(f"[INSTAGRAM SCRAPER] Attempting to login with username: {self.username}")
        
        try:
            login_url = "https://www.instagram.com/accounts/login/"
            print(f"[INSTAGRAM SCRAPER] Opening login page: {login_url}")
            driver.get(login_url)
            self._human_delay(3.0, 5.0)
            
            print("[INSTAGRAM SCRAPER] Current page title:", driver.title)
            print("[INSTAGRAM SCRAPER] Current URL:", driver.current_url)
            
            try:
                screenshot_path = "/tmp/instagram_login_before.png"
                driver.save_screenshot(screenshot_path)
                print(f"[INSTAGRAM SCRAPER] Screenshot saved to: {screenshot_path}")
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Could not save screenshot: {e}")
            
            try:
                all_inputs = driver.find_elements(By.TAG_NAME, "input")
                print(f"[INSTAGRAM SCRAPER] Found {len(all_inputs)} input elements on page")
                for idx, inp in enumerate(all_inputs[:5]):
                    try:
                        inp_type = inp.get_attribute("type")
                        inp_name = inp.get_attribute("name")
                        inp_placeholder = inp.get_attribute("placeholder")
                        inp_aria_label = inp.get_attribute("aria-label")
                        print(f"[INSTAGRAM SCRAPER] Input {idx}: type={inp_type}, name={inp_name}, placeholder={inp_placeholder}, aria-label={inp_aria_label}")
                    except Exception:
                        pass
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Could not inspect inputs: {e}")
            
            try:
                print("[INSTAGRAM SCRAPER] Waiting for page to fully load...")
                WebDriverWait(driver, 15).until(
                    lambda d: d.execute_script("return document.readyState") == "complete"
                )
                self._human_delay(1.0, 2.0)
                
                print("[INSTAGRAM SCRAPER] Looking for username input field (trying multiple selectors)...")
                username_input = None
                selectors = [
                    (By.NAME, "username"),
                    (By.CSS_SELECTOR, "input[name='username']"),
                    (By.CSS_SELECTOR, "input[aria-label*='Phone number']"),
                    (By.CSS_SELECTOR, "input[aria-label*='Username']"),
                    (By.XPATH, "//input[@name='username']"),
                ]
                
                for selector_type, selector_value in selectors:
                    try:
                        username_input = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((selector_type, selector_value))
                        )
                        print(f"[INSTAGRAM SCRAPER] Found username input using: {selector_type}={selector_value}")
                        print(f"[INSTAGRAM SCRAPER] Username input is_displayed: {username_input.is_displayed()}, is_enabled: {username_input.is_enabled()}")
                        break
                    except TimeoutException:
                        continue
                
                if not username_input:
                    print("[INSTAGRAM SCRAPER] ERROR: Could not find username input field")
                    print("[INSTAGRAM SCRAPER] Page source snippet:", driver.page_source[:1000])
                    return False
                
                print("[INSTAGRAM SCRAPER] Entering username...")
                print(f"[INSTAGRAM SCRAPER] Username to enter: '{self.username}'")
                
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", username_input)
                    self._human_delay(0.3, 0.5)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Scroll failed: {e}")
                
                actions = ActionChains(driver)
                
                try:
                    actions.move_to_element(username_input).click().perform()
                    self._human_delay(0.3, 0.5)
                    print("[INSTAGRAM SCRAPER] Clicked username field using ActionChains")
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] ActionChains click failed: {e}")
                    try:
                        username_input.click()
                        print("[INSTAGRAM SCRAPER] Clicked username field directly")
                    except Exception as e2:
                        print(f"[INSTAGRAM SCRAPER] Direct click also failed: {e2}")
                
                self._human_delay(0.5, 1.0)
                
                try:
                    username_input.send_keys(Keys.CONTROL + "a")
                    username_input.send_keys(Keys.DELETE)
                    self._human_delay(0.2, 0.3)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Clear with keys failed: {e}")
                
                try:
                    driver.execute_script("arguments[0].value = '';", username_input)
                    driver.execute_script("arguments[0].focus();", username_input)
                    self._human_delay(0.2, 0.3)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] JavaScript clear failed: {e}")
                
                print("[INSTAGRAM SCRAPER] Typing username character by character...")
                for i, char in enumerate(self.username):
                    try:
                        username_input.send_keys(char)
                        time.sleep(random.uniform(0.08, 0.2))
                        if i % 3 == 0:
                            entered_so_far = username_input.get_attribute("value")
                            print(f"[INSTAGRAM SCRAPER] Typed {i+1}/{len(self.username)} chars, current value: '{entered_so_far}'")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Error typing char {i}: {e}")
                
                self._human_delay(0.5, 1.0)
                
                entered_username = username_input.get_attribute("value")
                print(f"[INSTAGRAM SCRAPER] Username entered. Field value: '{entered_username}'")
                print(f"[INSTAGRAM SCRAPER] Expected: '{self.username}', Got: '{entered_username}'")
                
                if not entered_username or entered_username != self.username:
                    print("[INSTAGRAM SCRAPER] Username not properly entered, trying JavaScript method...")
                    try:
                        driver.execute_script(f"""
                            var input = arguments[0];
                            input.value = '{self.username}';
                            input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('keyup', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('blur', {{ bubbles: true }}));
                        """, username_input)
                        self._human_delay(0.5, 1.0)
                        entered_username = username_input.get_attribute("value")
                        print(f"[INSTAGRAM SCRAPER] After JavaScript: Field value: '{entered_username}'")
                        
                        if not entered_username or entered_username != self.username:
                            print("[INSTAGRAM SCRAPER] Trying to find actual input element...")
                            try:
                                actual_input = driver.execute_script("""
                                    var input = arguments[0];
                                    var realInput = input.querySelector('input') || input;
                                    return realInput;
                                """, username_input)
                                if actual_input:
                                    driver.execute_script(f"arguments[0].value = '{self.username}';", actual_input)
                                    self._human_delay(0.5, 1.0)
                                    entered_username = username_input.get_attribute("value")
                                    print(f"[INSTAGRAM SCRAPER] After finding real input: Field value: '{entered_username}'")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] Error finding real input: {e}")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] JavaScript method failed: {e}")
                        traceback.print_exc()
                
                print("[INSTAGRAM SCRAPER] Looking for password input field...")
                password_input = None
                password_selectors = [
                    (By.NAME, "password"),
                    (By.CSS_SELECTOR, "input[name='password']"),
                    (By.CSS_SELECTOR, "input[type='password']"),
                    (By.CSS_SELECTOR, "input[aria-label*='Password']"),
                    (By.CSS_SELECTOR, "input[aria-label*='password']"),
                    (By.CSS_SELECTOR, "input[placeholder*='Password']"),
                    (By.XPATH, "//input[@name='password']"),
                    (By.XPATH, "//input[@type='password']"),
                ]
                
                for selector_type, selector_value in password_selectors:
                    try:
                        password_input = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((selector_type, selector_value))
                        )
                        print(f"[INSTAGRAM SCRAPER] Found password input using: {selector_type}={selector_value}")
                        print(f"[INSTAGRAM SCRAPER] Password input is_displayed: {password_input.is_displayed()}, is_enabled: {password_input.is_enabled()}")
                        break
                    except (NoSuchElementException, TimeoutException):
                        continue
                
                if not password_input:
                    print("[INSTAGRAM SCRAPER] ERROR: Could not find password input field")
                    return False
                
                print("[INSTAGRAM SCRAPER] Entering password...")
                print(f"[INSTAGRAM SCRAPER] Password length: {len(self.password)} chars")
                
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", password_input)
                    self._human_delay(0.3, 0.5)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Scroll failed: {e}")
                
                actions = ActionChains(driver)
                
                try:
                    actions.move_to_element(password_input).click().perform()
                    self._human_delay(0.3, 0.5)
                    print("[INSTAGRAM SCRAPER] Clicked password field using ActionChains")
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] ActionChains click failed: {e}")
                    try:
                        password_input.click()
                        print("[INSTAGRAM SCRAPER] Clicked password field directly")
                    except Exception as e2:
                        print(f"[INSTAGRAM SCRAPER] Direct click also failed: {e2}")
                
                self._human_delay(0.5, 1.0)
                
                try:
                    password_input.send_keys(Keys.CONTROL + "a")
                    password_input.send_keys(Keys.DELETE)
                    self._human_delay(0.2, 0.3)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Clear with keys failed: {e}")
                
                try:
                    driver.execute_script("arguments[0].value = '';", password_input)
                    driver.execute_script("arguments[0].focus();", password_input)
                    self._human_delay(0.2, 0.3)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] JavaScript clear failed: {e}")
                
                print("[INSTAGRAM SCRAPER] Typing password character by character...")
                for i, char in enumerate(self.password):
                    try:
                        password_input.send_keys(char)
                        time.sleep(random.uniform(0.08, 0.2))
                        if i % 5 == 0:
                            entered_so_far = password_input.get_attribute("value")
                            entered_len = len(entered_so_far) if entered_so_far else 0
                            print(f"[INSTAGRAM SCRAPER] Typed {i+1}/{len(self.password)} chars, current length: {entered_len}")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Error typing char {i}: {e}")
                
                self._human_delay(0.5, 1.0)
                
                entered_password = password_input.get_attribute("value")
                password_length = len(entered_password) if entered_password else 0
                print(f"[INSTAGRAM SCRAPER] Password entered. Field length: {password_length} chars")
                print(f"[INSTAGRAM SCRAPER] Expected length: {len(self.password)}, Got length: {password_length}")
                
                if not entered_password or len(entered_password) != len(self.password):
                    print("[INSTAGRAM SCRAPER] Password not properly entered, trying JavaScript method...")
                    try:
                        driver.execute_script(f"""
                            var input = arguments[0];
                            input.value = '{self.password}';
                            input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('keyup', {{ bubbles: true }}));
                            input.dispatchEvent(new Event('blur', {{ bubbles: true }}));
                        """, password_input)
                        self._human_delay(0.5, 1.0)
                        entered_password = password_input.get_attribute("value")
                        password_length = len(entered_password) if entered_password else 0
                        print(f"[INSTAGRAM SCRAPER] After JavaScript: Field length: {password_length} chars")
                        
                        if not entered_password or len(entered_password) != len(self.password):
                            print("[INSTAGRAM SCRAPER] Trying to find actual password input element...")
                            try:
                                actual_input = driver.execute_script("""
                                    var input = arguments[0];
                                    var realInput = input.querySelector('input') || input;
                                    return realInput;
                                """, password_input)
                                if actual_input:
                                    driver.execute_script(f"arguments[0].value = '{self.password}';", actual_input)
                                    self._human_delay(0.5, 1.0)
                                    entered_password = password_input.get_attribute("value")
                                    password_length = len(entered_password) if entered_password else 0
                                    print(f"[INSTAGRAM SCRAPER] After finding real input: Field length: {password_length} chars")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] Error finding real password input: {e}")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] JavaScript method failed: {e}")
                        traceback.print_exc()
                
                print("[INSTAGRAM SCRAPER] Looking for login button...")
                login_button = None
                button_selectors = [
                    (By.CSS_SELECTOR, "button[type='submit']"),
                    (By.XPATH, "//button[contains(text(), 'Log in')]"),
                    (By.XPATH, "//button[contains(text(), 'Log In')]"),
                    (By.CSS_SELECTOR, "button._acan._acap._acas._aj1-"),
                    (By.XPATH, "//div[contains(@class, 'x1i10hfl')]//button"),
                ]
                
                for selector_type, selector_value in button_selectors:
                    try:
                        login_button = driver.find_element(selector_type, selector_value)
                        if login_button.is_displayed() and login_button.is_enabled():
                            print(f"[INSTAGRAM SCRAPER] Found login button using: {selector_type}={selector_value}")
                            break
                    except (NoSuchElementException, Exception):
                        continue
                
                if not login_button:
                    print("[INSTAGRAM SCRAPER] ERROR: Could not find login button")
                    print("[INSTAGRAM SCRAPER] Available buttons:", [btn.text for btn in driver.find_elements(By.TAG_NAME, "button")])
                    return False
                
                print("[INSTAGRAM SCRAPER] Clicking login button...")
                driver.execute_script("arguments[0].scrollIntoView(true);", login_button)
                self._human_delay(0.3, 0.5)
                login_button.click()
                print("[INSTAGRAM SCRAPER] Login button clicked, waiting for login to complete...")
                print("[INSTAGRAM SCRAPER] Browser will stay open until login/auth pages are finished...")
                
                max_wait_time = 300
                check_interval = 2
                waited_time = 0
                consecutive_off_login = 0
                required_consecutive_checks = 3
                
                while waited_time < max_wait_time:
                    self._human_delay(check_interval, check_interval + 1)
                    waited_time += check_interval
                    
                    current_url = driver.current_url
                    is_on_login = self._is_actually_on_login_page(current_url, driver)
                    
                    print(f"[INSTAGRAM SCRAPER] Waiting... ({waited_time}s/{max_wait_time}s)")
                    print(f"[INSTAGRAM SCRAPER] Current URL: {current_url}")
                    print(f"[INSTAGRAM SCRAPER] Actually on login page: {is_on_login}")
                    
                    if not is_on_login:
                        consecutive_off_login += 1
                        print(f"[INSTAGRAM SCRAPER] Off login page ({consecutive_off_login}/{required_consecutive_checks} consecutive checks)")
                        
                        if consecutive_off_login >= required_consecutive_checks:
                            print("[INSTAGRAM SCRAPER] Login confirmed successful! Exiting login wait loop.")
                            break
                    else:
                        consecutive_off_login = 0
                        
                        if "challenge" in current_url.lower():
                            print("[INSTAGRAM SCRAPER] Challenge page detected - waiting for manual verification...")
                            print("[INSTAGRAM SCRAPER] Please complete verification in the browser...")
                            print("[INSTAGRAM SCRAPER] (Browser will continue waiting)")
                        
                        try:
                            error_elements = driver.find_elements(By.CSS_SELECTOR, "#slfErrorAlert, div[role='alert'], div[class*='error']")
                            for error_elem in error_elements:
                                if error_elem.is_displayed():
                                    error_text = error_elem.text
                                    if error_text and len(error_text) > 0:
                                        print(f"[INSTAGRAM SCRAPER] Error detected: {error_text}")
                                        if "incorrect" in error_text.lower() or "wrong" in error_text.lower():
                                            print("[INSTAGRAM SCRAPER] Login failed - incorrect credentials")
                                            return False
                        except Exception:
                            pass
                
                if waited_time >= max_wait_time:
                    print(f"[INSTAGRAM SCRAPER] WARNING: Maximum wait time ({max_wait_time}s) reached")
                    current_url = driver.current_url
                    is_still_on_login = self._is_actually_on_login_page(current_url, driver)
                    if is_still_on_login:
                        print("[INSTAGRAM SCRAPER] Still on login/auth page - login may have failed")
                        return False
                    else:
                        print("[INSTAGRAM SCRAPER] Not on login page - considering login successful")
                
                print("[INSTAGRAM SCRAPER] Checking final login status...")
                current_url = driver.current_url
                print(f"[INSTAGRAM SCRAPER] Final URL: {current_url}")
                
                is_still_on_login = self._is_actually_on_login_page(current_url, driver)
                
                if is_still_on_login:
                    print("[INSTAGRAM SCRAPER] ERROR: Still on login/auth page after wait")
                    return False
                
                print(f"[INSTAGRAM SCRAPER] Login successful! Redirected to: {current_url}")
                self.logged_in = True
                
                print("[INSTAGRAM SCRAPER] Saving session IMMEDIATELY after login...")
                try:
                    session_saved = self._save_session(driver)
                    if session_saved:
                        print("[INSTAGRAM SCRAPER] Session saved successfully!")
                    else:
                        print("[INSTAGRAM SCRAPER] WARNING: Session save failed, will retry after modal handling...")
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] ERROR saving session: {e}")
                    traceback.print_exc()
                
                self._human_delay(2.0, 3.0)
                
                print("[INSTAGRAM SCRAPER] Handling post-login prompts and modals...")
                max_prompt_checks = 15
                modals_closed = False
                for check_num in range(max_prompt_checks):
                    try:
                        modals = driver.find_elements(By.CSS_SELECTOR, "[role='dialog'], div[class*='modal'], div[class*='popup']")
                        visible_modals = [m for m in modals if m.is_displayed()]
                        
                        if len(visible_modals) > 0:
                            print(f"[INSTAGRAM SCRAPER] Found {len(visible_modals)} visible modal(s), attempting to close...")
                            
                            for modal in visible_modals:
                                try:
                                    close_selectors = [
                                        ".//button[contains(@aria-label, 'Close')]",
                                        ".//button[contains(@aria-label, 'close')]",
                                        ".//button[contains(@class, 'close')]",
                                        ".//*[contains(text(), '✕')]",
                                        ".//*[contains(text(), '×')]",
                                        ".//*[@aria-label='Close']",
                                        ".//svg[contains(@aria-label, 'Close')]",
                                    ]
                                    
                                    closed = False
                                    for selector in close_selectors:
                                        try:
                                            close_btn = modal.find_element(By.XPATH, selector)
                                            if close_btn.is_displayed():
                                                print(f"[INSTAGRAM SCRAPER] Clicking close button using selector: {selector}")
                                                driver.execute_script("arguments[0].click();", close_btn)
                                                self._human_delay(1.0, 2.0)
                                                closed = True
                                                modals_closed = True
                                                break
                                        except Exception:
                                            continue
                                    
                                    if not closed:
                                        print("[INSTAGRAM SCRAPER] No close button found, hiding modal with JavaScript...")
                                        driver.execute_script("arguments[0].style.display = 'none';", modal)
                                        driver.execute_script("arguments[0].remove();", modal)
                                        modals_closed = True
                                        self._human_delay(1.0, 2.0)
                                except Exception as e:
                                    print(f"[INSTAGRAM SCRAPER] Error closing modal: {e}")
                                    try:
                                        driver.execute_script("arguments[0].style.display = 'none';", modal)
                                        modals_closed = True
                                    except Exception:
                                        pass
                        else:
                            if modals_closed or check_num > 3:
                                print("[INSTAGRAM SCRAPER] No more visible modals found")
                                break
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Error checking modals: {e}")
                    
                    try:
                        save_info_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Not Now') or contains(text(), 'Not now')]")
                        for btn in save_info_buttons:
                            if btn.is_displayed():
                                print("[INSTAGRAM SCRAPER] Clicking 'Not Now' on save info prompt")
                                driver.execute_script("arguments[0].click();", btn)
                                self._human_delay(1.0, 2.0)
                                modals_closed = True
                                break
                    except Exception:
                        pass
                    
                    try:
                        notification_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), 'Not Now') or contains(text(), 'Not now')]")
                        for btn in notification_buttons:
                            if btn.is_displayed():
                                print("[INSTAGRAM SCRAPER] Clicking 'Not Now' on notification prompt")
                                driver.execute_script("arguments[0].click();", btn)
                                self._human_delay(1.0, 2.0)
                                modals_closed = True
                                break
                    except Exception:
                        pass
                    
                    if check_num >= 5 and modals_closed:
                        break
                    
                    self._human_delay(1.0, 2.0)
                
                print("[INSTAGRAM SCRAPER] Re-saving session after modal handling...")
                try:
                    session_saved = self._save_session(driver)
                    if session_saved:
                        print("[INSTAGRAM SCRAPER] Session re-saved successfully!")
                    else:
                        print("[INSTAGRAM SCRAPER] WARNING: Session re-save failed")
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] ERROR re-saving session: {e}")
                    traceback.print_exc()
                
                print("[INSTAGRAM SCRAPER] Login process completed successfully!")
                print("[INSTAGRAM SCRAPER] Browser will remain open for scraping...")
                return True
                    
            except TimeoutException as e:
                print(f"[INSTAGRAM SCRAPER] Timeout waiting for login elements: {e}")
                print("[INSTAGRAM SCRAPER] Page source snippet:", driver.page_source[:500])
                return False
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Unexpected error during login: {e}")
                traceback.print_exc()
                print("[INSTAGRAM SCRAPER] Page source snippet:", driver.page_source[:500])
                return False
                
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] ERROR during login: {e}")
            traceback.print_exc()
            return False
    
    def search_hashtag(self, brand: str, keyword: str, limit: int = 10) -> List[Dict[str, Any]]:
        print("=" * 80)
        print(f"[INSTAGRAM SCRAPER] ========== SEARCH_HASHTAG CALLED ==========")
        print(f"[INSTAGRAM SCRAPER] brand={brand}, keyword={keyword}, limit={limit}")
        print(f"[INSTAGRAM SCRAPER] headless={self.headless}")
        print(f"[INSTAGRAM SCRAPER] username={self.username}")
        print(f"[INSTAGRAM SCRAPER] password={'*' * len(self.password) if self.password else 'None'}")
        print("=" * 80)
        
        try:
            if not self.scraper:
                print("[INSTAGRAM SCRAPER] Creating BrowserScraper instance...")
                self.scraper = BrowserScraper(headless=self.headless)
                print("[INSTAGRAM SCRAPER] BrowserScraper created successfully")
            else:
                print("[INSTAGRAM SCRAPER] Reusing existing BrowserScraper instance...")
            
            driver = self.scraper.driver
            print(f"[INSTAGRAM SCRAPER] Driver ready, current URL: {driver.current_url}")
            
            print(f"[INSTAGRAM SCRAPER] logged_in status before login check: {self.logged_in}")
            
            session_file_exists = os.path.exists(self.session_storage_path)
            print(f"[INSTAGRAM SCRAPER] Session file exists: {session_file_exists}")
            if session_file_exists:
                print(f"[INSTAGRAM SCRAPER] Session file found at: {self.session_storage_path}")
            else:
                print(f"[INSTAGRAM SCRAPER] Session file NOT found at: {self.session_storage_path}")
                print("[INSTAGRAM SCRAPER] Will need to login and create session file")
            
            login_completed = False
            session_saved = False
            
            if not self.logged_in:
                print("[INSTAGRAM SCRAPER] Not logged in, attempting to load saved session...")
                session_loaded = self._load_session(driver)
                
                if not session_loaded:
                    print("[INSTAGRAM SCRAPER] No valid session found, attempting login...")
                    
                    if not self.username or not self.password:
                        print("=" * 80)
                        print("[INSTAGRAM SCRAPER] ⚠️ CREDENTIALS MISSING!")
                        print("[INSTAGRAM SCRAPER] Username and password are required for login.")
                        print("")
                        print("[INSTAGRAM SCRAPER] To fix this, add these lines to your .env file:")
                        print("[INSTAGRAM SCRAPER]   INSTAGRAM_USERNAME=your_instagram_username")
                        print("[INSTAGRAM SCRAPER]   INSTAGRAM_PASSWORD=your_instagram_password")
                        print("")
                        env_path = os.path.abspath(".env")
                        print(f"[INSTAGRAM SCRAPER] Current .env file location: {env_path}")
                        print(f"[INSTAGRAM SCRAPER] .env file exists: {os.path.exists(env_path)}")
                        print("")
                        print("[INSTAGRAM SCRAPER] After adding credentials, restart the application.")
                        print("[INSTAGRAM SCRAPER] Browser will remain open - you can manually login if needed.")
                        print("[INSTAGRAM SCRAPER] After manual login, the session will be saved automatically.")
                        print("=" * 80)
                        print("[INSTAGRAM SCRAPER] Waiting 10 seconds for credentials or manual login...")
                        self._human_delay(10.0, 10.0)
                        
                        print("[INSTAGRAM SCRAPER] Checking if login occurred manually...")
                        try:
                            if driver.current_url.startswith("data:"):
                                print("[INSTAGRAM SCRAPER] Navigating to Instagram from data: URL...")
                                driver.get("https://www.instagram.com/")
                                self._human_delay(2.0, 3.0)
                        except Exception as e:
                            print(f"[INSTAGRAM SCRAPER] Warning: Could not navigate to Instagram: {e}")
                        
                        current_url = driver.current_url
                        is_on_login = self._is_actually_on_login_page(current_url, driver)
                        if not is_on_login:
                            print("[INSTAGRAM SCRAPER] ✅ Detected manual login! Saving session...")
                            try:
                                session_saved = self._save_session(driver)
                                if session_saved:
                                    print("[INSTAGRAM SCRAPER] ✅ Session saved successfully!")
                                    login_completed = True
                                    self.logged_in = True
                                    session_saved = True
                                else:
                                    print("[INSTAGRAM SCRAPER] ⚠️ Failed to save session, but continuing...")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] ⚠️ Error saving session: {e}")
                                traceback.print_exc()
                        else:
                            print("[INSTAGRAM SCRAPER] Still on login page. Cannot proceed without credentials.")
                            print("[INSTAGRAM SCRAPER] Browser will remain open. Please:")
                            print("[INSTAGRAM SCRAPER] 1. Add INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD to .env file, OR")
                            print("[INSTAGRAM SCRAPER] 2. Manually login in the browser window")
                            print("[INSTAGRAM SCRAPER] Then retry the ingestion request.")
                            print(f"[INSTAGRAM SCRAPER] Browser instance ID: {id(self.scraper)}")
                            print(f"[INSTAGRAM SCRAPER] Driver instance ID: {id(driver)}")
                            print("[INSTAGRAM SCRAPER] Browser will NOT be closed - it will remain open for reuse")
                            return []
                    
                    print("[INSTAGRAM SCRAPER] Calling _login() function...")
                    login_success = self._login(driver)
                    print(f"[INSTAGRAM SCRAPER] Login function returned: {login_success}")
                    if not login_success:
                        print("[INSTAGRAM SCRAPER] ERROR: Login failed, cannot proceed")
                        print("[INSTAGRAM SCRAPER] Browser will remain open for debugging")
                        print(f"[INSTAGRAM SCRAPER] Browser instance ID: {id(self.scraper)}")
                        print(f"[INSTAGRAM SCRAPER] Driver instance ID: {id(driver)}")
                        print("[INSTAGRAM SCRAPER] Browser will NOT be closed - it will remain open for reuse")
                        return []
                    else:
                        print("[INSTAGRAM SCRAPER] Login successful!")
                        login_completed = True
                        self.logged_in = True
                        
                        print("[INSTAGRAM SCRAPER] ========== WAITING FOR SESSION FILE TO BE SAVED ==========")
                        print("[INSTAGRAM SCRAPER] Login completed, now ensuring session file is saved...")
                        max_session_check_attempts = 30
                        session_saved = False
                        
                        for attempt in range(max_session_check_attempts):
                            if os.path.exists(self.session_storage_path):
                                file_size = os.path.getsize(self.session_storage_path)
                                if file_size > 0:
                                    print(f"[INSTAGRAM SCRAPER] ✅ Session file confirmed saved! Size: {file_size} bytes")
                                    print(f"[INSTAGRAM SCRAPER] Session file path: {os.path.abspath(self.session_storage_path)}")
                                    session_saved = True
                                    break
                                else:
                                    print(f"[INSTAGRAM SCRAPER] Session file exists but is empty (attempt {attempt + 1}/{max_session_check_attempts})")
                            else:
                                print(f"[INSTAGRAM SCRAPER] Waiting for session file to be created... (attempt {attempt + 1}/{max_session_check_attempts})")
                            
                            if attempt < max_session_check_attempts - 1:
                                print("[INSTAGRAM SCRAPER] Attempting to save session file now...")
                                try:
                                    self._save_session(driver)
                                except Exception as e:
                                    print(f"[INSTAGRAM SCRAPER] Error saving session: {e}")
                                
                                print(f"[INSTAGRAM SCRAPER] Waiting before next check...")
                                self._human_delay(2.0, 3.0)
                        
                        if not session_saved:
                            print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Session file still not found after {max_session_check_attempts} attempts")
                            print("[INSTAGRAM SCRAPER] Making final attempt to save session...")
                            try:
                                final_save = self._save_session(driver)
                                if final_save and os.path.exists(self.session_storage_path):
                                    file_size = os.path.getsize(self.session_storage_path)
                                    if file_size > 0:
                                        print("[INSTAGRAM SCRAPER] ✅ Session file saved successfully on final attempt!")
                                        session_saved = True
                                    else:
                                        print("[INSTAGRAM SCRAPER] ⚠️ Session file created but is empty")
                                else:
                                    print("[INSTAGRAM SCRAPER] ⚠️ Final save attempt failed")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] ⚠️ Error in final save attempt: {e}")
                                traceback.print_exc()
                        
                        if session_saved:
                            print("[INSTAGRAM SCRAPER] ========== SESSION FILE CONFIRMED SAVED ==========")
                        else:
                            print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Proceeding without confirmed session file, but login was successful")
                            print("[INSTAGRAM SCRAPER] Browser will remain open and session will be saved on next operation")
                else:
                    print("[INSTAGRAM SCRAPER] Session loaded successfully, already logged in!")
                    login_completed = True
                    self.logged_in = True
                    session_saved = True
                    
                    print("[INSTAGRAM SCRAPER] Verifying session is still valid by checking current page...")
                    try:
                        current_url = driver.current_url
                        print(f"[INSTAGRAM SCRAPER] Current URL after session load: {current_url}")
                        is_on_login = self._is_actually_on_login_page(current_url, driver)
                        if is_on_login:
                            print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Session loaded but still on login page!")
                            print("[INSTAGRAM SCRAPER] Session may be invalid or expired. Will attempt fresh login if credentials available.")
                            if self.username and self.password:
                                print("[INSTAGRAM SCRAPER] Credentials available, attempting fresh login...")
                                login_success = self._login(driver)
                                if login_success:
                                    print("[INSTAGRAM SCRAPER] Fresh login successful!")
                                    login_completed = True
                                    self.logged_in = True
                                else:
                                    print("[INSTAGRAM SCRAPER] Fresh login failed!")
                                    login_completed = False
                            else:
                                print("[INSTAGRAM SCRAPER] No credentials available for fresh login")
                                login_completed = False
                        else:
                            print("[INSTAGRAM SCRAPER] ✅ Session is valid - not on login page")
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Error verifying session: {e}")
                        traceback.print_exc()
            else:
                print("[INSTAGRAM SCRAPER] Already logged in, skipping login")
                login_completed = True
                session_saved = os.path.exists(self.session_storage_path)
                if not session_saved:
                    print("[INSTAGRAM SCRAPER] WARNING: Logged in but session file missing, saving now...")
                    session_saved = self._save_session(driver)
                    if session_saved and os.path.exists(self.session_storage_path):
                        print("[INSTAGRAM SCRAPER] ✅ Session file saved successfully")
                    else:
                        print("[INSTAGRAM SCRAPER] WARNING: Could not save session file")
            
            if not login_completed:
                print("[INSTAGRAM SCRAPER] ERROR: Login not completed, cannot proceed with scraping")
                print("[INSTAGRAM SCRAPER] Browser will remain open, please check login status")
                return []
            
            if not session_saved:
                print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Session file not confirmed saved, but login completed successfully")
                print("[INSTAGRAM SCRAPER] Proceeding with scraping - session will be saved automatically")
                print("[INSTAGRAM SCRAPER] Browser will remain open")
            
            print("[INSTAGRAM SCRAPER] ========== CONTINUING SCRAPING IN SAME BROWSER (NO NEW BROWSER) ==========")
            print(f"[INSTAGRAM SCRAPER] Login status: {login_completed}, Session saved: {session_saved}")
            print(f"[INSTAGRAM SCRAPER] IMPORTANT: Using the EXACT SAME browser instance that was used for login")
            print(f"[INSTAGRAM SCRAPER] Driver instance ID: {id(driver)}")
            print(f"[INSTAGRAM SCRAPER] Scraper driver ID: {id(self.scraper.driver)}")
            print(f"[INSTAGRAM SCRAPER] Same instance check: {driver is self.scraper.driver}")
            print(f"[INSTAGRAM SCRAPER] Current URL before navigation: {driver.current_url}")
            
            if driver is not self.scraper.driver:
                print("[INSTAGRAM SCRAPER] WARNING: Driver reference mismatch! Reassigning to scraper's driver...")
                driver = self.scraper.driver
                print(f"[INSTAGRAM SCRAPER] Now using driver ID: {id(driver)}")
            
            print(f"[INSTAGRAM SCRAPER] VERIFIED: Using same browser instance for scraping")
            
            search_query = f"{brand}{keyword}".replace(" ", "")
            url = f"https://www.instagram.com/explore/tags/{search_query}/"
            
            print(f"[INSTAGRAM SCRAPER] Preparing to navigate to hashtag page: {url}")
            print(f"[INSTAGRAM SCRAPER] Browser is ready: {driver is not None}")
            print(f"[INSTAGRAM SCRAPER] Browser title before navigation: {driver.title}")
            print(f"[INSTAGRAM SCRAPER] Current URL before navigation: {driver.current_url}")
            
            if not self.logged_in:
                print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Not marked as logged in, but proceeding anyway")
            
            print(f"[INSTAGRAM SCRAPER] Opening URL in SAME browser: {url}")
            try:
                driver.get(url)
                print(f"[INSTAGRAM SCRAPER] Navigation complete, waiting for page load...")
                self._human_delay(3.0, 5.0)
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Error navigating to URL: {e}")
                traceback.print_exc()
                return []
            
            print(f"[INSTAGRAM SCRAPER] Current URL after navigation: {driver.current_url}")
            print(f"[INSTAGRAM SCRAPER] Page title after navigation: {driver.title}")
            print(f"[INSTAGRAM SCRAPER] Still using same driver instance: {id(driver)}")
            
            print("[INSTAGRAM SCRAPER] Waiting for page to load and checking for redirects/modals...")
            
            max_redirect_checks = 10
            for check_num in range(max_redirect_checks):
                current_url = driver.current_url
                print(f"[INSTAGRAM SCRAPER] Check {check_num + 1}/{max_redirect_checks}: Current URL = {current_url}")
                
                if self._is_actually_on_login_page(current_url, driver):
                    print("[INSTAGRAM SCRAPER] Redirected to login page! This means we're not logged in.")
                    print(f"[INSTAGRAM SCRAPER] logged_in status: {self.logged_in}")
                    print(f"[INSTAGRAM SCRAPER] Attempting to login again...")
                    
                    if self.username and self.password:
                        print("[INSTAGRAM SCRAPER] Credentials available, performing login...")
                        login_success = self._login(driver)
                        if login_success:
                            print("[INSTAGRAM SCRAPER] Login successful, saving session before navigation...")
                            try:
                                self._save_session(driver)
                                print("[INSTAGRAM SCRAPER] Session saved successfully")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] Warning: Could not save session: {e}")
                            
                            print("[INSTAGRAM SCRAPER] Navigating to hashtag page...")
                            driver.get(url)
                            self._human_delay(3.0, 5.0)
                            current_url = driver.current_url
                            print(f"[INSTAGRAM SCRAPER] URL after navigation: {current_url}")
                            
                            if not self._is_actually_on_login_page(current_url, driver):
                                print("[INSTAGRAM SCRAPER] Successfully navigated to hashtag page after login")
                                self.logged_in = True
                                break
                            else:
                                print("[INSTAGRAM SCRAPER] ⚠️ Still redirected to login page after login!")
                                print("[INSTAGRAM SCRAPER] This may indicate:")
                                print("[INSTAGRAM SCRAPER] 1. Login didn't complete successfully")
                                print("[INSTAGRAM SCRAPER] 2. Instagram detected automation")
                                print("[INSTAGRAM SCRAPER] 3. Account requires additional verification")
                                if check_num < max_redirect_checks - 1:
                                    print("[INSTAGRAM SCRAPER] Retrying navigation...")
                                    self._human_delay(2.0, 3.0)
                        else:
                            print("[INSTAGRAM SCRAPER] Login failed, cannot proceed")
                            return []
                    else:
                        print("=" * 80)
                        print("[INSTAGRAM SCRAPER] ⚠️ CREDENTIALS MISSING!")
                        print("[INSTAGRAM SCRAPER] No credentials available, cannot login automatically.")
                        print("[INSTAGRAM SCRAPER] Browser will remain open - you can manually login if needed.")
                        print("[INSTAGRAM SCRAPER] Please set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD environment variables.")
                        print("=" * 80)
                        return []
                
                try:
                    modals = driver.find_elements(By.CSS_SELECTOR, "[role='dialog'], div[class*='modal'], div[class*='popup']")
                    visible_modals = [m for m in modals if m.is_displayed()]
                    if len(visible_modals) > 0:
                        print(f"[INSTAGRAM SCRAPER] Found {len(visible_modals)} visible modal(s), closing...")
                        for modal in visible_modals:
                            try:
                                close_buttons = modal.find_elements(By.XPATH, ".//button[contains(@aria-label, 'Close')] | .//*[contains(text(), '✕')] | .//*[contains(text(), '×')]")
                                if close_buttons:
                                    driver.execute_script("arguments[0].click();", close_buttons[0])
                                else:
                                    driver.execute_script("arguments[0].style.display = 'none';", modal)
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] Error closing modal: {e}")
                                try:
                                    driver.execute_script("arguments[0].style.display = 'none';", modal)
                                except Exception:
                                    pass
                        self._human_delay(1.0, 2.0)
                except Exception as e:
                    print(f"[INSTAGRAM SCRAPER] Error checking modals: {e}")
                
                if "/explore/tags/" in current_url or "/p/" in current_url or "/explore/" in current_url:
                    print("[INSTAGRAM SCRAPER] Successfully navigated to content page")
                    break
                
                if check_num < max_redirect_checks - 1:
                    self._human_delay(2.0, 3.0)
            
            print("[INSTAGRAM SCRAPER] Waiting for page content to load...")
            try:
                WebDriverWait(driver, 20).until(
                    lambda d: d.execute_script("return document.readyState") == "complete"
                )
                print("[INSTAGRAM SCRAPER] Page DOM ready")
                
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.TAG_NAME, "article"))
                )
                print("[INSTAGRAM SCRAPER] Page content loaded successfully")
            except TimeoutException:
                print("[INSTAGRAM SCRAPER] Page elements not found, trying alternative selectors...")
                try:
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='main'], main, [role='main']"))
                    )
                    print("[INSTAGRAM SCRAPER] Found alternative page structure")
                except TimeoutException:
                    print("[INSTAGRAM SCRAPER] WARNING: Could not find expected page elements, but continuing...")
            
            print("[INSTAGRAM SCRAPER] Scrolling page to load more content...")
            self._scroll_page(driver, scrolls=5)
            print("[INSTAGRAM SCRAPER] Scrolling complete")
            
            posts = []
            print("[INSTAGRAM SCRAPER] Searching for post links...")
            try:
                post_elements = driver.find_elements(By.CSS_SELECTOR, "article a[href*='/p/']")
                print(f"[INSTAGRAM SCRAPER] Found {len(post_elements)} post links using primary selector")
                
                if len(post_elements) == 0:
                    print("[INSTAGRAM SCRAPER] Trying alternative selectors...")
                    post_elements = driver.find_elements(By.CSS_SELECTOR, "a[href*='/p/']")
                    print(f"[INSTAGRAM SCRAPER] Found {len(post_elements)} post links using alternative selector")
                
                if len(post_elements) == 0:
                    print("[INSTAGRAM SCRAPER] No post links found, checking page source...")
                    page_source_preview = driver.page_source[:500]
                    print(f"[INSTAGRAM SCRAPER] Page source preview: {page_source_preview}")
                    print(f"[INSTAGRAM SCRAPER] Current URL: {driver.current_url}")
                    print(f"[INSTAGRAM SCRAPER] Page title: {driver.title}")
                
                seen_urls = set()
                for idx, element in enumerate(post_elements[:limit * 2]):
                    try:
                        post_url = element.get_attribute("href")
                        if post_url and post_url not in seen_urls:
                            seen_urls.add(post_url)
                            post_id = post_url.split("/p/")[-1].split("/")[0]
                            
                            posts.append({
                                "post_id": post_id,
                                "url": post_url
                            })
                            
                            if len(posts) >= limit:
                                break
                    except Exception as e:
                        print(f"[INSTAGRAM SCRAPER] Error extracting post {idx}: {e}")
                        continue
                
                print(f"[INSTAGRAM SCRAPER] Extracted {len(posts)} unique posts")
                
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Error finding posts: {e}")
                traceback.print_exc()
            
            print(f"[INSTAGRAM SCRAPER] ========== SCRAPING COMPLETE ==========")
            print(f"[INSTAGRAM SCRAPER] Found {len(posts)} posts")
            print(f"[INSTAGRAM SCRAPER] Browser will remain open for future operations")
            return posts
            
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] ERROR in search_hashtag: {e}")
            traceback.print_exc()
            print(f"[INSTAGRAM SCRAPER] Browser will remain open despite error")
            if self.scraper:
                print(f"[INSTAGRAM SCRAPER] Browser instance ID: {id(self.scraper)}")
                print(f"[INSTAGRAM SCRAPER] Driver instance ID: {id(self.scraper.driver) if self.scraper.driver else 'None'}")
            print("[INSTAGRAM SCRAPER] Browser will NOT be closed - it will remain open for reuse")
            return []
        
        finally:
            print("[INSTAGRAM SCRAPER] ========== SEARCH_HASHTAG FUNCTION COMPLETE ==========")
            if self.scraper:
                print(f"[INSTAGRAM SCRAPER] Browser instance preserved: {id(self.scraper)}")
                print("[INSTAGRAM SCRAPER] Browser will remain open for future operations")
            else:
                print("[INSTAGRAM SCRAPER] WARNING: Browser instance is None")
    
    def fetch_post_details(self, post_url: str) -> Dict[str, Any]:
        print(f"[INSTAGRAM SCRAPER] Fetching post details: {post_url}")
        
        try:
            if not self.scraper:
                print("[INSTAGRAM SCRAPER] Creating new browser for post details (no existing browser found)")
                self.scraper = BrowserScraper(headless=self.headless)
            else:
                print("[INSTAGRAM SCRAPER] Reusing existing browser instance for post details")
            
            driver = self.scraper.driver
            print(f"[INSTAGRAM SCRAPER] Using driver instance ID: {id(driver)}")
            
            session_file_exists = os.path.exists(self.session_storage_path)
            print(f"[INSTAGRAM SCRAPER] Session file exists: {session_file_exists}")
            if session_file_exists:
                print(f"[INSTAGRAM SCRAPER] Session file found at: {self.session_storage_path}")
            else:
                print(f"[INSTAGRAM SCRAPER] Session file NOT found at: {self.session_storage_path}")
                print("[INSTAGRAM SCRAPER] Will need to login and create session file")
            
            login_completed = False
            session_saved = False
            
            if not self.logged_in:
                print("[INSTAGRAM SCRAPER] Not logged in, attempting to load saved session...")
                session_loaded = self._load_session(driver)
                
                if not session_loaded:
                    print("[INSTAGRAM SCRAPER] No valid session found, attempting login...")
                    login_success = self._login(driver)
                    if not login_success:
                        print("[INSTAGRAM SCRAPER] ERROR: Login failed, cannot proceed")
                        return {
                            "post_id": post_url.split("/p/")[-1].split("/")[0] if "/p/" in post_url else "unknown",
                            "platform": "instagram",
                            "caption": "",
                            "comments": [],
                            "author": "",
                            "url": post_url,
                            "video_title": None
                        }
                    else:
                        login_completed = True
                        self.logged_in = True
                        
                        print("[INSTAGRAM SCRAPER] ========== WAITING FOR SESSION FILE TO BE SAVED ==========")
                        print("[INSTAGRAM SCRAPER] Login completed, now ensuring session file is saved...")
                        max_session_check_attempts = 30
                        session_saved = False
                        
                        for attempt in range(max_session_check_attempts):
                            if os.path.exists(self.session_storage_path):
                                file_size = os.path.getsize(self.session_storage_path)
                                if file_size > 0:
                                    print(f"[INSTAGRAM SCRAPER] ✅ Session file confirmed saved! Size: {file_size} bytes")
                                    print(f"[INSTAGRAM SCRAPER] Session file path: {os.path.abspath(self.session_storage_path)}")
                                    session_saved = True
                                    break
                                else:
                                    print(f"[INSTAGRAM SCRAPER] Session file exists but is empty (attempt {attempt + 1}/{max_session_check_attempts})")
                            else:
                                print(f"[INSTAGRAM SCRAPER] Waiting for session file to be created... (attempt {attempt + 1}/{max_session_check_attempts})")
                            
                            if attempt < max_session_check_attempts - 1:
                                print("[INSTAGRAM SCRAPER] Attempting to save session file now...")
                                try:
                                    self._save_session(driver)
                                except Exception as e:
                                    print(f"[INSTAGRAM SCRAPER] Error saving session: {e}")
                                
                                print(f"[INSTAGRAM SCRAPER] Waiting before next check...")
                                self._human_delay(2.0, 3.0)
                        
                        if not session_saved:
                            print(f"[INSTAGRAM SCRAPER] ⚠️ WARNING: Session file still not found after {max_session_check_attempts} attempts")
                            print("[INSTAGRAM SCRAPER] Making final attempt to save session...")
                            try:
                                final_save = self._save_session(driver)
                                if final_save and os.path.exists(self.session_storage_path):
                                    file_size = os.path.getsize(self.session_storage_path)
                                    if file_size > 0:
                                        print("[INSTAGRAM SCRAPER] ✅ Session file saved successfully on final attempt!")
                                        session_saved = True
                                    else:
                                        print("[INSTAGRAM SCRAPER] ⚠️ Session file created but is empty")
                                else:
                                    print("[INSTAGRAM SCRAPER] ⚠️ Final save attempt failed")
                            except Exception as e:
                                print(f"[INSTAGRAM SCRAPER] ⚠️ Error in final save attempt: {e}")
                                traceback.print_exc()
                        
                        if session_saved:
                            print("[INSTAGRAM SCRAPER] ========== SESSION FILE CONFIRMED SAVED ==========")
                        else:
                            print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Proceeding without confirmed session file, but login was successful")
                            print("[INSTAGRAM SCRAPER] Browser will remain open and session will be saved on next operation")
                else:
                    print("[INSTAGRAM SCRAPER] Session loaded successfully!")
                    login_completed = True
                    self.logged_in = True
                    session_saved = True
            else:
                print("[INSTAGRAM SCRAPER] Already logged in, skipping login")
                login_completed = True
                session_saved = os.path.exists(self.session_storage_path)
                if not session_saved:
                    print("[INSTAGRAM SCRAPER] WARNING: Logged in but session file missing, saving now...")
                    session_saved = self._save_session(driver)
                    if session_saved and os.path.exists(self.session_storage_path):
                        print("[INSTAGRAM SCRAPER] ✅ Session file saved successfully")
                    else:
                        print("[INSTAGRAM SCRAPER] WARNING: Could not save session file")
            
            if not login_completed:
                print("[INSTAGRAM SCRAPER] ERROR: Login not completed, cannot proceed")
                print("[INSTAGRAM SCRAPER] Browser will remain open, please check login status")
                return {
                    "post_id": post_url.split("/p/")[-1].split("/")[0] if "/p/" in post_url else "unknown",
                    "platform": "instagram",
                    "caption": "",
                    "comments": [],
                    "author": "",
                    "url": post_url,
                    "video_title": None
                }
            
            if not session_saved:
                print("[INSTAGRAM SCRAPER] ⚠️ WARNING: Session file not confirmed saved, but login completed successfully")
                print("[INSTAGRAM SCRAPER] Proceeding with scraping - session will be saved automatically")
                print("[INSTAGRAM SCRAPER] Browser will remain open")
            
            print(f"[INSTAGRAM SCRAPER] Login status: {login_completed}, Session saved: {session_saved}")
            
            print(f"[INSTAGRAM SCRAPER] Opening post URL: {post_url}")
            driver.get(post_url)
            self._human_delay(2.0, 4.0)
            
            post_id = post_url.split("/p/")[-1].split("/")[0]
            result = {
                "post_id": post_id,
                "platform": "instagram",
                "caption": "",
                "comments": [],
                "author": "",
                "url": post_url,
                "video_title": None
            }
            
            try:
                caption_element = driver.find_element(By.CSS_SELECTOR, "h1, span[dir='auto']")
                result["caption"] = caption_element.text
                print(f"[INSTAGRAM SCRAPER] Caption extracted: {len(result['caption'])} chars")
            except NoSuchElementException:
                print("[INSTAGRAM SCRAPER] Caption not found")
            
            try:
                author_element = driver.find_element(By.CSS_SELECTOR, "header a, h2")
                result["author"] = author_element.text
                print(f"[INSTAGRAM SCRAPER] Author extracted: {result['author']}")
            except NoSuchElementException:
                print("[INSTAGRAM SCRAPER] Author not found")
            
            try:
                comment_elements = driver.find_elements(By.CSS_SELECTOR, "ul li span[dir='auto']")
                comments = []
                for comment_elem in comment_elements[:20]:
                    try:
                        comment_text = comment_elem.text
                        if comment_text and len(comment_text) > 0:
                            comments.append({
                                "text": comment_text,
                                "author": ""
                            })
                    except Exception:
                        continue
                
                result["comments"] = comments
                print(f"[INSTAGRAM SCRAPER] Extracted {len(comments)} comments")
            except Exception as e:
                print(f"[INSTAGRAM SCRAPER] Error extracting comments: {e}")
            
            print("[INSTAGRAM SCRAPER] Post details fetch completed")
            print("[INSTAGRAM SCRAPER] Browser will remain open...")
            return result
            
        except Exception as e:
            print(f"[INSTAGRAM SCRAPER] ERROR in fetch_post_details: {e}")
            traceback.print_exc()
            print("[INSTAGRAM SCRAPER] Browser will remain open for debugging...")
            post_id = post_url.split("/p/")[-1].split("/")[0]
            return {
                "post_id": post_id,
                "platform": "instagram",
                "caption": "",
                "comments": [],
                "author": "",
                "url": post_url,
                "video_title": None
            }
        finally:
            print("[INSTAGRAM SCRAPER] Note: Browser is kept open - do not close manually")

