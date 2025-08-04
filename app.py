import streamlit as st
import requests
import pandas as pd
import json
import os
from datetime import datetime

FAVORITES_FILE = "favorites.json"
PREVIOUS_RESULTS_FILE = "previous_results.csv"

CATEGORY_MAP = {
    "All": None,
    "Electronics": 3,
    "Women": 1904,
    "Men": 1905,
    "Kids": 1906,
    "Home": 5,
    "Books & Entertainment": 16,
    "Pets": 2107,
}

CONDITION_MAP = {
    1: "New with tag",
    2: "New without tag",
    3: "Very good",
    4: "Good",
    5: "Satisfactory"
}

KEYWORDS = [
    "psp", "ps2", "ps3", "ps4", "ps5", "xbox", "xbox 360", "xbox one", "xbox series x",
    "nintendo switch", "switch lite", "switch oled", "ds", "3ds", "2ds", "gameboy",
    "steam deck", "iphone", "ipad", "macbook", "mac", "airpods", "samsung", "galaxy",
    "pixel", "camera", "drone", "laptop", "pc", "monitor", "keyboard", "mouse"
]

def fetch_vinted_items(search_term, category, limit=100, brand_filter="", condition_filter="All"):
    url = "https://www.vinted.fr/api/v2/catalog/items"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/115.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.vinted.fr/",
        "Origin": "https://www.vinted.fr"
    }

    items = []
    pages = (limit // 50) + 1
    fetched = 0

    for page in range(1, pages + 1):
        params = {
            "search_text": search_term,
            "per_page": 50,
            "page": page
        }
        if category != "All":
            params["catalog_ids"] = CATEGORY_MAP[category]

        try:
            res = requests.get(url, params=params, headers=headers)
            res.raise_for_status()
            data = res.json()
        except Exception as e:
            st.error(f"Failed to fetch data: {e}")
            break

        for item in data.get("items", []):
            item_brand = item.get("brand", {}).get("title", "Unknown")
            item_condition = CONDITION_MAP.get(item.get("status_id", 0), "Unknown")

            if brand_filter and brand_filter.lower() not in item_brand.lower():
                continue
            if condition_filter != "All" and item_condition != condition_filter:
                continue

            items.append({
                "ID": item["id"],
                "Title": item["title"],
                "Price (€)": item["price"],
                "Brand": item_brand,
                "Condition": item_condition,
                "Link": f"https://www.vinted.fr{item['url']}",
                "Created": item.get("created_at", ""),
            })
            fetched += 1
            if fetched >= limit:
                break

    df = pd.DataFrame(items)
    if not df.empty and "Created" in df.columns:
        df["Created"] = pd.to_datetime(df["Created"])
    else:
        st.warning("⚠️ No results fetched — check if your search term or filters are too narrow.")
    return df

def load_favorites():
    if os.path.exists(FAVORITES_FILE):
        with open(FAVORITES_FILE, "r") as f:
            return json.load(f)
    return {}

def save_favorite(name, query):
    favs = load_favorites()
    favs[name] = query
    with open(FAVORITES_FILE, "w") as f:
        json.dump(favs, f, indent=2)

def detect_new_items(current_df):
    if not os.path.exists(PREVIOUS_RESULTS_FILE):
        current_df.to_csv(PREVIOUS_RESULTS_FILE, index=False)
        return current_df

    prev_df = pd.read_csv(PREVIOUS_RESULTS_FILE)
    new_ids = set(current_df["ID"]) - set(prev_df["ID"])
    new_listings = current_df[current_df["ID"].isin(new_ids)]
    current_df.to_csv(PREVIOUS_RESULTS_FILE, index=False)
    return new_listings

st.title("🛍️ Vinted Deal Finder with Smart Filters")

tab1, tab2 = st.tabs(["🔍 Search", "⭐ Favorites"])

with tab1:
    selected_keyword = st.selectbox("🔎 Quick search", [""] + KEYWORDS)
    search = st.text_input("Search term", selected_keyword or "iphone")
    category = st.selectbox("Category", list(CATEGORY_MAP.keys()), index=1)
    brand = st.text_input("Filter by brand (optional)", "")
    condition = st.selectbox("Filter by condition", ["All"] + list(CONDITION_MAP.values()))
    max_results = st.slider("Results to fetch", 50, 200, 100)

    if st.button("Search Now"):
        df = fetch_vinted_items(search, category, max_results, brand_filter=brand, condition_filter=condition)

        if not df.empty:
            new_items = detect_new_items(df)
            st.success(f"Total listings: {len(df)}")
            if not new_items.empty:
                st.info(f"🆕 New listings since last check: {len(new_items)}")
                st.dataframe(new_items.drop(columns=["Created"]), use_container_width=True)
            else:
                st.write("No new listings since last time.")

            st.download_button("Download All", df.to_csv(index=False), file_name="vinted_all.csv")

            fav_name = st.text_input("Save this search as favorite (optional):")
            if fav_name and st.button("Save Favorite"):
                save_favorite(fav_name, {
                    "search": search,
                    "category": category,
                    "brand": brand,
                    "condition": condition
                })
                st.success(f"Saved '{fav_name}'!")
        else:
            st.warning("No listings found.")

with tab2:
    st.subheader("Your Favorite Searches")
    favorites = load_favorites()
    if favorites:
        for name, q in favorites.items():
            if st.button(f"Run '{name}'"):
                df = fetch_vinted_items(
                    q["search"], q["category"],
                    100, brand_filter=q.get("brand", ""), condition_filter=q.get("condition", "All")
                )
                new = detect_new_items(df)
                st.write(f"Results for: {name} ({q['search']})")
                st.write(f"New listings: {len(new)}")
                st.dataframe(new.drop(columns=["Created"]), use_container_width=True)
    else:
        st.info("No favorites saved yet.")