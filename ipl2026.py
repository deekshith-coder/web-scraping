from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import re
import time

def parse_batter_name_and_dismissal(raw: str):
 
    raw = raw.strip()
    if raw.lower().startswith("extras"):
        return raw, ""

    patterns = [
        # c & b (caught-and-bowled)
        r'^(.+?)\s+(c\s*&\s*b\s+.+)$',
        # caught: c <fielder> b <bowler>  (fielder may be multi-word)
        r'^(.+?)\s+(c\s+.+\s+b\s+.+)$',
        # lbw b <bowler>
        r'^(.+?)\s+(lbw\s+b\s+.+)$',
        # stumped: st <keeper> b <bowler>
        r'^(.+?)\s+(st\s+.+\s+b\s+.+)$',
        # run out
        r'^(.+?)\s+(run\s+out\s*.*)$',
        # hit wicket
        r'^(.+?)\s+(hit\s+wicket.*)$',
        # retired
        r'^(.+?)\s+(retired\s+.+)$',
        # bowled: b <bowler>  — last so it doesn't eat 'c ... b ...'
        r'^(.+?)\s+(b\s+\S.*)$',
        # not out (may have trailing spaces)
        r'^(.+?)\s+(not\s+out)$',
    ]

    for pat in patterns:
        m = re.match(pat, raw, re.IGNORECASE)
        if m:
            return m.group(1).strip(), m.group(2).strip()

    return raw, ""


def dismiss_cookie_popup(driver):
    try:
        btn = driver.find_element(By.XPATH,
            "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'abcdefghijklmnopqrstuvwxyz'),'accept')]"
        )
        driver.execute_script("arguments[0].click();", btn)
        time.sleep(1)
    except Exception:
        pass


def open_results_page(driver, wait):
    driver.get("https://www.iplt20.com/matches/results")
    time.sleep(3)
    dismiss_cookie_popup(driver)
    try:
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "a[href*='/matches/results/'],a[href*='/match-centre/']")
        ))
    except Exception:
        time.sleep(5)


def collect_links(driver):
    last_h = driver.execute_script("return document.body.scrollHeight")
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2.5)
        new_h = driver.execute_script("return document.body.scrollHeight")
        if new_h == last_h:
            break
        last_h = new_h

    seen, links = set(), []
    for a in driver.find_elements(By.TAG_NAME, "a"):
        try:
            href = a.get_attribute("href") or ""
            text = a.text.strip().lower()
            is_match = (
                ("/matches/results/" in href and
                 href.rstrip("/") != "https://www.iplt20.com/matches/results")
                or "/match-centre/" in href
                or "matchcentre" in href
            )
            has_text = "match centre" in text or "match center" in text
            if (is_match or has_text) and href and href not in seen:
                seen.add(href)
                links.append(href if href.startswith("http")
                             else "https://www.iplt20.com" + href)
        except Exception:
            continue
    return links


def open_match_centre(driver, wait, url):
    driver.get(url)
    time.sleep(3)
    dismiss_cookie_popup(driver)
    try:
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, ".match-centre,.scorecard,[class*='match'],[class*='score']")
        ))
    except Exception:
        time.sleep(5)


def click_scorecard(driver, wait):
    xpaths = [
        "//a[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'scorecard')]",
        "//li[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'scorecard')]",
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'scorecard')]",
        "//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'scorecard')]",
    ]
    for xpath in xpaths:
        try:
            tab = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
            driver.execute_script("arguments[0].scrollIntoView(true);", tab)
            time.sleep(0.5)
            driver.execute_script("arguments[0].click();", tab)
            time.sleep(2)
            return True
        except Exception:
            continue
    return False


def scroll_full_and_get_soup(driver):
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(0.4)
    total_h = driver.execute_script("return document.body.scrollHeight")
    for pos in range(400, total_h + 800, 350):
        driver.execute_script(f"window.scrollTo(0, {pos});")
        time.sleep(0.2)
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2.5)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(0.5)
    return BeautifulSoup(driver.page_source, "html.parser")


def get_innings_tabs(driver, wait):
    try:
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "a.ap-inner-tb-click")))
        tabs = driver.find_elements(By.CSS_SELECTOR, "a.ap-inner-tb-click")
        result = []
        for t in tabs:
            raw = t.text.strip().replace("\n", " ").strip()
            if not raw:
                continue
            words = raw.split()
            cleaned = []
            for w in words:
                if cleaned and w == cleaned[-1]:
                    continue
                cleaned.append(w)
            result.append((" ".join(cleaned), t))
        return result
    except Exception:
        return []


def _get_all_trs(table):
    return [tr for tr in table.find_all("tr") if tr.find("td")]

def read_batting(soup):
    batting = []

    cards = soup.find_all("div", class_=lambda c: c and "sc-bat-card" in c)
    tables = []
    for card in cards:
        t = card.find("table", class_=lambda c: c and "ap-scoreboard-table" in c)
        if t:
            tables.append(t)
    if not tables:
        tables = soup.find_all("table", class_=lambda c: c and "ap-scoreboard-table" in c)
    if not tables:
        tables = soup.find_all("table")

    for table in tables:
        temp = []
        for tr in _get_all_trs(table):
            tds = tr.find_all("td")
            if len(tds) < 5:
                continue
            raw_name = tds[0].get_text(separator=" ", strip=True)
            if not raw_name:
                continue

            col1 = tds[1].get_text(strip=True) if len(tds) > 1 else ""
            col1_is_numeric = col1.replace(".", "", 1).isdigit()

            if col1_is_numeric:
                r  = col1
                b  = tds[2].get_text(strip=True) if len(tds) > 2 else ""
                fs = tds[3].get_text(strip=True) if len(tds) > 3 else ""
                sx = tds[4].get_text(strip=True) if len(tds) > 4 else ""
                sr = tds[5].get_text(strip=True) if len(tds) > 5 else ""
            else:
                r  = tds[2].get_text(strip=True) if len(tds) > 2 else ""
                b  = tds[3].get_text(strip=True) if len(tds) > 3 else ""
                fs = tds[4].get_text(strip=True) if len(tds) > 4 else ""
                sx = tds[5].get_text(strip=True) if len(tds) > 5 else ""
                sr = tds[6].get_text(strip=True) if len(tds) > 6 else ""

            if r and not r.replace(".", "", 1).isdigit():
                continue

            player_name, dismissal = parse_batter_name_and_dismissal(raw_name)

            temp.append({
                "batter":     player_name,  
                "dismissal":  dismissal,     
                "runs":       r,
                "balls":      b,
                "fours":      fs,
                "sixes":      sx,
                "sr":         sr,
            })
        if temp:
            batting = temp
            break

    return batting


def read_bowling(soup):
    bowling = []

    cards = soup.find_all("div", class_=lambda c: c and "sc-bow-card" in c)
    tables = []
    for card in cards:
        t = card.find("table", class_=lambda c: c and "ap-scoreboard-table" in c)
        if t:
            tables.append(t)
    if not tables:
        tables = soup.find_all("table", class_=lambda c: c and "ap-scoreboard-table" in c)
    if not tables:
        tables = soup.find_all("table")

    for table in tables:
        temp = []
        for tr in _get_all_trs(table):
            tds = tr.find_all("td")
            if len(tds) < 4:
                continue
            name = tds[0].get_text(separator=" ", strip=True)
            if not name:
                continue

            col1 = tds[1].get_text(strip=True) if len(tds) > 1 else ""
            col2 = tds[2].get_text(strip=True) if len(tds) > 2 else ""

            col1_is_overs = col1.replace(".", "", 1).isdigit() and float(col1) <= 20
            col2_is_overs = col2.replace(".", "", 1).isdigit() and float(col2) <= 20 if col2 else False

            if col2_is_overs and not col1_is_overs:
                overs   = col2
                maidens = tds[3].get_text(strip=True) if len(tds) > 3 else ""
                runs    = tds[4].get_text(strip=True) if len(tds) > 4 else ""
                wickets = tds[5].get_text(strip=True) if len(tds) > 5 else ""
                economy = tds[6].get_text(strip=True) if len(tds) > 6 else ""
            elif col1_is_overs:
                overs   = col1
                maidens = tds[2].get_text(strip=True) if len(tds) > 2 else ""
                runs    = tds[3].get_text(strip=True) if len(tds) > 3 else ""
                wickets = tds[4].get_text(strip=True) if len(tds) > 4 else ""
                economy = tds[5].get_text(strip=True) if len(tds) > 5 else ""
            else:
                continue

            temp.append({
                "bowler":  name,
                "overs":   overs,
                "maidens": maidens,
                "runs":    runs,
                "wickets": wickets,
                "economy": economy,
            })
        if temp:
            bowling = temp

    return bowling


def get_match_result(driver):
    specific_selectors = [
        ".ap-match-status", ".vn-result", ".match-result",
        "[class*='matchresult']", "[class*='match_result']",
        "[class*='result-text']", "[class*='winningteam']",
        "[class*='winning-team']", "p[class*='result']",
        "span[class*='result']", "div[class*='result']",
    ]
    for sel in specific_selectors:
        try:
            for elem in driver.find_elements(By.CSS_SELECTOR, sel):
                text = elem.text.strip()
                if text and ("won" in text.lower() or "tied" in text.lower()
                             or "no result" in text.lower()):
                    return text
        except Exception:
            continue
    try:
        for elem in driver.find_elements(By.XPATH,
            "//*[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'abcdefghijklmnopqrstuvwxyz'),'won by') or "
            "contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'abcdefghijklmnopqrstuvwxyz'),'tied') or "
            "contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'abcdefghijklmnopqrstuvwxyz'),'no result')]"
        ):
            text = elem.text.strip()
            if text:
                return text
    except Exception:
        pass
    return "Result not found"


def scrape_innings(driver, wait):
    all_innings = {}
    for tab_text, tab_elem in get_innings_tabs(driver, wait):
        try:
            driver.execute_script("arguments[0].scrollIntoView(true);", tab_elem)
            time.sleep(0.5)
            driver.execute_script("arguments[0].click();", tab_elem)
            time.sleep(2.5)
            soup = scroll_full_and_get_soup(driver)
            all_innings[tab_text] = {
                "batting": read_batting(soup),
                "bowling": read_bowling(soup),
            }
        except Exception:
            pass
    return all_innings

def save_to_excel_single_sheet(all_data, filename="IPL_Scorecard.xlsx"):
    rows = []

    for match_url, match_data in all_data.items():
        result = match_data.get("result", "")

        for innings_name, innings in match_data.get("innings", {}).items():

            for batter in innings.get("batting", []):
                rows.append({
                    "Match URL":    match_url,
                    "Result":       result,
                    "Innings":      innings_name,
                    "Type":         "Batting",
                    "Player":       batter.get("batter", ""),       # clean name
                    "Dismissal":    batter.get("dismissal", ""),    # NEW
                    "Runs":         batter.get("runs", ""),
                    "Balls":        batter.get("balls", ""),
                    "Fours":        batter.get("fours", ""),
                    "Sixes":        batter.get("sixes", ""),
                    "Strike Rate":  batter.get("sr", ""),
                    "Overs":        "",
                    "Maidens":      "",
                    "Bowling Runs": "",
                    "Wickets":      "",
                    "Economy":      ""
                })

            for bowler in innings.get("bowling", []):
                rows.append({
                    "Match URL":    match_url,
                    "Result":       result,
                    "Innings":      innings_name,
                    "Type":         "Bowling",
                    "Player":       bowler.get("bowler", ""),
                    "Dismissal":    "",                             # N/A for bowlers
                    "Runs":         "",
                    "Balls":        "",
                    "Fours":        "",
                    "Sixes":        "",
                    "Strike Rate":  "",
                    "Overs":        bowler.get("overs", ""),
                    "Maidens":      bowler.get("maidens", ""),
                    "Bowling Runs": bowler.get("runs", ""),
                    "Wickets":      bowler.get("wickets", ""),
                    "Economy":      bowler.get("economy", "")
                })

    df = pd.DataFrame(rows)
    df.to_excel(filename, sheet_name="IPL_Data", index=False)
    print(f"Excel file saved: {filename}")


def print_innings(innings_dict):
    for inn_name, data in innings_dict.items():
        print(f"\n  ── {inn_name} ──")
        print(f"\n  BATTING")
        print(f"  {'Batter':<28} {'Dismissal':<35} {'R':>4}  {'B':>4}  {'4s':>3}  {'6s':>3}  {'SR':>7}")
        print("  " + "-" * 90)
        for b in data["batting"]:
            print(f"  {b['batter']:<28} {b['dismissal']:<35} {b['runs']:>4}  {b['balls']:>4}  "
                  f"{b['fours']:>3}  {b['sixes']:>3}  {b['sr']:>7}")
        if not data["batting"]:
            print("  (no batting data)")

        print(f"\n  BOWLING")
        print(f"  {'Bowler':<30} {'O':>5}  {'M':>3}  {'R':>4}  {'W':>3}  {'Eco':>7}")
        print("  " + "-" * 60)
        for b in data["bowling"]:
            print(f"  {b['bowler']:<30} {b['overs']:>5}  {b['maidens']:>3}  "
                  f"{b['runs']:>4}  {b['wickets']:>3}  {b['economy']:>7}")
        if not data["bowling"]:
            print("  (no bowling data)")


def main():
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-notifications")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )
    wait = WebDriverWait(driver, 20)
    all_data = {}

    try:
        open_results_page(driver, wait)
        match_links = collect_links(driver)

        print("\n" + "=" * 70)
        print("ALL MATCH LINKS COLLECTED")
        print("=" * 70)
        for i, url in enumerate(match_links, 1):
            print(f"  {i:>3}. {url}")

        print("\n" + "=" * 70)
        print("MATCH SCORECARDS & RESULTS")
        print("=" * 70)

        for i, url in enumerate(match_links, 1):
            print(f"\n{'─' * 70}")
            print(f"  [{i}/{len(match_links)}] {url}")
            try:
                open_match_centre(driver, wait, url)
                scorecard_ok = click_scorecard(driver, wait)
                innings = scrape_innings(driver, wait) if scorecard_ok else {}
                result  = get_match_result(driver)

                print(f"  Result: {result}")
                if innings:
                    print_innings(innings)
                else:
                    print("  (No scorecard data found)")

                all_data[url] = {"url": url, "result": result, "innings": innings}

            except Exception as e:
                print(f"  Error: {e}")
                all_data[url] = {"url": url, "result": f"Error: {e}", "innings": {}}

    finally:
        driver.quit()

    print(f"\n{'=' * 70}")
    print(f"SCRAPING COMPLETE — {len(all_data)} match(es) processed")
    print("=" * 70)
    save_to_excel_single_sheet(all_data)
    return all_data


if __name__ == "__main__":
    main()