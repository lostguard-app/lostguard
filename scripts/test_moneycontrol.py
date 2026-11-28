import requests
from bs4 import BeautifulSoup
import re
import os
import json
from datetime import datetime

URL = "https://www.moneycontrol.com/stocks/marketstats/fii_dii_activity/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


def parse_number(value):
    value = value.strip().replace(",", "").replace("₹", "")

    if value in ("", "-", "--"):
        return None

    if value.startswith("(") and value.endswith(")"):
        return -float(value[1:-1])

    return float(value)


def scrape_moneycontrol():
    print("Fetching Moneycontrol...")

    response = requests.get(URL, headers=HEADERS, timeout=30)

    print("HTTP Status:", response.status_code)
    print("Page Size:", len(response.text))

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    tables = soup.find_all("table")

    print("Tables found:", len(tables))

    records = []

    date_pattern = re.compile(r"\d{1,2}-[A-Za-z]{3}-\d{4}")

    for table in tables:
        rows = table.find_all("tr")

        for row in rows:
            cells = row.find_all(["td", "th"])

            if not cells:
                continue

            texts = [cell.get_text(" ", strip=True) for cell in cells]
            row_text = " ".join(texts)

            date_match = date_pattern.search(row_text)

            if not date_match:
                continue

            date_text = date_match.group(0)

            numeric_values = []

            for text in texts:
                if date_pattern.fullmatch(text.strip()):
                    continue

                try:
                    value = parse_number(text)

                    if value is not None:
                        numeric_values.append(value)

                except (ValueError, TypeError):
                    continue

            if len(numeric_values) < 6:
                continue

            values = numeric_values[-6:]

            fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net = values

            # Validation
            if abs((fii_buy - fii_sell) - fii_net) > 1:
                continue

            if abs((dii_buy - dii_sell) - dii_net) > 1:
                continue

            records.append({
                "date": date_text,
                "fii_buy": fii_buy,
                "fii_sell": fii_sell,
                "fii_net": fii_net,
                "dii_buy": dii_buy,
                "dii_sell": dii_sell,
                "dii_net": dii_net
            })

    # Remove duplicate dates
    unique_records = {}

    for record in records:
        unique_records[record["date"]] = record

    records = list(unique_records.values())

    if not records:
        raise RuntimeError(
            "No valid FII/DII records found."
        )

    records.sort(
        key=lambda x: datetime.strptime(
            x["date"], "%d-%b-%Y"
        ),
        reverse=True
    )

    return records


def upload_to_google_sheet(records):

    script_url = os.environ.get("GOOGLE_SCRIPT_URL")
    secret = os.environ.get("FII_DII_SECRET")

    if not script_url:
        raise RuntimeError("GOOGLE_SCRIPT_URL missing")

    if not secret:
        raise RuntimeError("FII_DII_SECRET missing")

    payload = {
        "secret": secret,
        "records": records
    }

    print("\nUploading records to Google Sheets...")

    response = requests.post(
        script_url,
        json=payload,
        timeout=60
    )

    print("Upload HTTP Status:", response.status_code)

    response.raise_for_status()

    result = response.json()

    print("\n========== GOOGLE SHEETS RESULT ==========")
    print(json.dumps(result, indent=2))

    if not result.get("success"):
        raise RuntimeError(
            "Google Sheets upload failed: "
            + str(result)
        )

    print("\nGOOGLE SHEETS UPLOAD SUCCESS ✅")


if __name__ == "__main__":

    data = scrape_moneycontrol()

    print("\n========== MONEYCONTROL RESULT ==========")

    print("Records found:", len(data))

    print("\nLATEST RECORD:")
    print(data[0])

    print("\nRECENT HISTORY:")

    for record in data[:5]:
        print(record)

    print("\nSCRAPER SUCCESS ✅")

    # Upload ALL historical records
    upload_to_google_sheet(data)
