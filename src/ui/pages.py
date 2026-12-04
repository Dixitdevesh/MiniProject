"""Streamlit pages for the Milestone 9 integrated application."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st

from src.auth import authenticate_user, register_user
from src.database import (
    DATABASE_PATH,
    get_outfit_feedback,
    get_outfit_history,
    get_recently_worn_item_ids,
    record_outfit_feedback,
    record_outfit_worn,
    get_or_create_default_user,
)
from src.recommendation import generate_outfit_combinations
from src.wardrobe import add_clothing_item, delete_clothing_item, list_clothing_items, update_clothing_item
from src.weather import WeatherAPIError, fetch_current_weather, manual_weather, weather_clothing_advice


def get_current_user_id() -> int:
    user = st.session_state.get("current_user")
    if not user:
        # Streamlit is also used in bare mode by import tests. The app entry gate
        # prevents this fallback in every real browser session.
        try:
            from streamlit.runtime.scriptrunner import get_script_run_ctx
            if get_script_run_ctx() is None:
                return get_or_create_default_user(DATABASE_PATH)
        except Exception:
            pass
        raise RuntimeError("Authentication required.")
    return int(user["id"])


def render_home() -> None:
    user = st.session_state.get("current_user")
    user_id = get_current_user_id()
    items = list_clothing_items(DATABASE_PATH, user_id)
    history = get_outfit_history(DATABASE_PATH, user_id)
    recommendations = st.session_state.get("recommendations", [])

    hour = __import__("datetime").datetime.now().hour
    greeting = "Good morning." if hour < 12 else "Good evening." if hour >= 18 else "Good afternoon."
    st.markdown('<div class="editorial-kicker">Daily edit</div>', unsafe_allow_html=True)
    st.markdown(f"# {greeting}")
    st.markdown("<h2 style='margin-top:-20px'>Let's find something worth wearing.</h2>", unsafe_allow_html=True)

    weather = st.session_state.get("current_weather")
    weather_html = '<div class="weather-temp">22°</div><div style="font-weight:600">Mumbai · Clear</div><div class="item-detail">A light layer will keep you comfortable.</div>'
    if weather:
        advice = weather_clothing_advice(weather)
        weather_html = (
            f'<div class="weather-temp">{weather["temperature_c"]:.0f}°</div>'
            f'<div style="font-weight:600">{weather["city"]} · {weather["description"]}</div>'
            f'<div class="item-detail">{advice["advice"]}</div>'
        )

    left, right = st.columns([1.5, 0.65], gap="large")
    with left:
        st.markdown('<div class="weather-panel">' + weather_html + '</div>', unsafe_allow_html=True)
        if st.button("Plan today's outfit", type="primary", key="home_plan"):
            st.session_state["selected_page"] = "Outfit Recommendations"
            st.rerun()
    with right:
        st.markdown('<div class="profile-panel"><div class="editorial-kicker">Wardrobe</div>'
                    f'<div class="weather-temp" style="font-size:44px;margin:18px 0 8px">{len(items)}</div>'
                    '<div style="font-weight:600">pieces collected</div></div>', unsafe_allow_html=True)

    st.markdown('<div class="section-heading"><h2>Recently added</h2></div>', unsafe_allow_html=True)
    if not items:
        st.info("Your wardrobe is ready for its first piece.")
        if st.button("Add your first item", type="primary"):
            st.session_state["selected_page"] = "Add Clothing"
            st.rerun()
    else:
        cols = st.columns(4)
        for col, item in zip(cols, items[:4]):
            with col:
                if item.get("image_path") and Path(item["image_path"]).exists():
                    st.image(item["image_path"], use_container_width=True)
                st.markdown(f"<div class='item-name'>{item['name']}</div><div class='item-detail'>{item['category']} · {item.get('dominant_color') or 'Colour not set'}</div>", unsafe_allow_html=True)

    st.markdown('<div class="section-heading"><h2>At a glance</h2></div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("All items", len(items))
    c2.metric("Tops", sum("top" in str(i.get("category", "")).lower() or str(i.get("category", "")).lower() in {"shirt", "t-shirt", "sweater", "hoodie"} for i in items))
    c3.metric("Bottoms", sum(str(i.get("category", "")).lower() in {"pants", "jeans", "skirt", "shorts"} for i in items))
    c4.metric("Outfits worn", len(history))


def render_auth() -> None:
    st.markdown('<div class="editorial-kicker">Account</div>', unsafe_allow_html=True)
    st.markdown("# Profile / Settings")
    login, register = st.tabs(["Sign in", "Create account"])
    with login:
        with st.form("premium_login"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                user = authenticate_user(email, password, DATABASE_PATH)
                if user:
                    st.session_state["current_user"] = user
                    st.success(f"Welcome, {user['name']}.")
                    st.rerun()
                else:
                    st.error("The email or password is incorrect.")
    with register:
        with st.form("premium_register"):
            name = st.text_input("Name")
            email = st.text_input("Email address")
            password = st.text_input("Password", type="password")
            confirm = st.text_input("Confirm password", type="password")
            if st.form_submit_button("Create account", type="primary"):
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    try:
                        register_user(name, email, password, DATABASE_PATH)
                        st.success("Account created. Please sign in with your new credentials.")
                    except ValueError as exc:
                        st.error(str(exc))
    if st.session_state.get("current_user"):
        st.markdown("<hr>", unsafe_allow_html=True)
        st.markdown("<h3>Signed in</h3>", unsafe_allow_html=True)
        if st.button("Sign out"):
            st.session_state.pop("current_user", None)
            st.session_state["recommendations"] = []
            st.rerun()


def render_upload() -> None:
    st.markdown('<div class="editorial-kicker">Wardrobe library</div>', unsafe_allow_html=True)
    st.markdown("# Add a clothing piece")
    st.write("Build a clear, considered wardrobe. Good images help the stylist make better matches.")

    left, right = st.columns([0.85, 1.15], gap="large")
    with left:
        uploaded = st.file_uploader("Upload image", type=["png", "jpg", "jpeg", "webp"])
        if uploaded:
            st.image(uploaded, use_container_width=True)
        else:
            st.markdown('<div style="aspect-ratio:4/5;background:#EEEADF;border:1px dashed #CDC6BA;display:flex;align-items:center;justify-content:center;color:#77736D">Image preview</div>', unsafe_allow_html=True)
    with right:
        with st.form("premium_upload", clear_on_submit=True):
            name = st.text_input("Item name", placeholder="e.g. Ivory linen shirt")
            category = st.selectbox("Category", ["T-shirt", "Shirt", "Pants", "Jeans", "Dress", "Skirt", "Jacket", "Hoodie", "Sweater", "Shoes", "Sneakers", "Boots", "Sandals", "Accessory", "Other"])
            c1, c2 = st.columns(2)
            fabric = c1.selectbox("Fabric", ["Cotton", "Polyester", "Wool", "Silk", "Denim", "Linen", "Leather", "Other"])
            season = c2.selectbox("Season", ["Summer", "Winter", "Spring", "Autumn", "All-season"])
            occasion = st.selectbox("Occasion", ["Casual", "Formal", "Party", "Sports", "Business", "Beach", "Other"])
            submitted = st.form_submit_button("Save to wardrobe", type="primary")

    if submitted:
        if uploaded is None:
            st.error("Choose a clothing image before saving.")
        elif not name.strip():
            st.error("Add a name for this piece.")
        else:
            try:
                item = add_clothing_item(uploaded, name, category, fabric, season, occasion, DATABASE_PATH, get_current_user_id())
                st.success(f"Added {item['name']} to your wardrobe.")
            except Exception as exc:
                st.error(f"Could not save this item: {exc}")


def render_wardrobe() -> None:
    st.markdown('<div class="editorial-kicker">Collection</div>', unsafe_allow_html=True)
    st.markdown("# My wardrobe")
    items = list_clothing_items(DATABASE_PATH, get_current_user_id())
    if not items:
        st.info("Your wardrobe is empty. Add the pieces you wear most often.")
        if st.button("Add clothing", type="primary"):
            st.session_state["selected_page"] = "Add Clothing"
            st.rerun()
        return

    c1, c2, c3 = st.columns([1.4, 0.8, 0.8])
    search = c1.text_input("Search", placeholder="Search name or category")
    categories = ["All"] + sorted({str(i.get("category", "")) for i in items if i.get("category")})
    category = c2.selectbox("Category", categories)
    sort = c3.selectbox("Sort", ["Recently added", "Name"])

    filtered = [i for i in items if (not search or search.lower() in f"{i['name']} {i['category']}".lower())]
    if category != "All":
        filtered = [i for i in filtered if i.get("category") == category]
    if sort == "Name":
        filtered = sorted(filtered, key=lambda i: i["name"].lower())

    st.markdown(f'<div class="item-detail">{len(filtered)} pieces</div>', unsafe_allow_html=True)
    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    if not filtered:
        st.info("No pieces match this view.")
    else:
        for start in range(0, len(filtered), 4):
            cols = st.columns(4)
            for col, item in zip(cols, filtered[start:start+4]):
                with col:
                    if item.get("image_path") and Path(item["image_path"]).exists():
                        st.image(item["image_path"], use_container_width=True)
                    st.markdown(f"<div class='item-name'>{item['name']}</div>", unsafe_allow_html=True)
                    st.caption(f"{item['category']} · {item.get('dominant_color') or 'No colour'}")

    st.markdown('<div class="section-heading"><h2>Manage piece</h2></div>', unsafe_allow_html=True)
    c1, c2 = st.columns([1.4, 0.6])
    selected_id = c1.selectbox("Select item", [i["id"] for i in items], format_func=lambda id_: next(i["name"] for i in items if i["id"] == id_))
    action = c2.selectbox("Action", ["Update", "Delete"])
    selected = next(i for i in items if i["id"] == selected_id)
    if action == "Update":
        c1, c2 = st.columns(2)
        name = c1.text_input("Name", value=selected["name"])
        category_value = c2.text_input("Category", value=selected["category"])
        c1, c2, c3 = st.columns(3)
        fabric = c1.text_input("Fabric", value=selected["fabric"] or "")
        season = c2.text_input("Season", value=selected["season"] or "")
        occasion = c3.text_input("Occasion", value=selected["occasion"] or "")
        if st.button("Save changes", type="primary"):
            update_clothing_item(
                selected_id,
                {"name": name.strip(), "category": category_value.strip(), "fabric": fabric.strip(), "season": season.strip(), "occasion": occasion.strip()},
                DATABASE_PATH,
                get_current_user_id(),
            )
            st.success("Piece updated.")
            st.rerun()
    elif st.button("Delete selected item", type="primary"):
        delete_clothing_item(selected_id, DATABASE_PATH, get_current_user_id())
        st.success("Piece removed.")
        st.rerun()


def _outfit_images(outfit: Dict[str, Any]) -> None:
    columns = st.columns(len(outfit["items"]))
    for column, item in zip(columns, outfit["items"]):
        with column:
            if item.get("image_path") and Path(item["image_path"]).exists():
                st.image(item["image_path"], use_container_width=True)
            st.caption(f"**{item['name']}**")
            st.caption(f"{item['category']} • {item.get('dominant_color') or 'No colour'}")


def render_recommendations() -> None:
    st.markdown('<div class="editorial-kicker">Personal edit</div>', unsafe_allow_html=True)
    st.markdown("# Your outfit, thoughtfully selected.")
    items = list_clothing_items(DATABASE_PATH, get_current_user_id())

    if len(items) < 3:
        st.info("Add at least three pieces to compose a complete outfit.")
        if st.button("Build my wardrobe", type="primary"):
            st.session_state["selected_page"] = "Add Clothing"
            st.rerun()
        return

    controls = st.container(border=True)
    with controls:
        c1, c2, c3 = st.columns(3)
        city = c1.text_input("City", value=st.session_state.get("weather_city", "Mumbai"))
        occasion = c2.selectbox("Occasion", ["Any", "Casual", "Formal", "Party", "Sports", "Business", "Beach"])
        mood = c3.selectbox("Preference", ["Balanced", "Minimal", "Relaxed", "Refined"])

        weather_mode = st.radio("Weather source", ["OpenWeather", "Manual"], horizontal=True)
        if weather_mode == "OpenWeather":
            if st.button("Update weather", key="recommend_weather"):
                try:
                    weather = fetch_current_weather(city)
                    st.session_state["current_weather"] = weather
                    st.session_state["weather_city"] = city
                except WeatherAPIError as exc:
                    st.error(str(exc))
        else:
            c1, c2, c3 = st.columns(3)
            temperature = c1.number_input("Temperature (°C)", -50.0, 60.0, 20.0, 1.0)
            condition = c2.selectbox("Condition", ["Clear", "Clouds", "Rain", "Drizzle", "Thunderstorm", "Snow", "Fog"])
            raining = c3.checkbox("Raining")
            if st.button("Use manual weather", key="manual_weather_recommend"):
                st.session_state["current_weather"] = manual_weather(temperature, condition, raining)

        weather = st.session_state.get("current_weather")
        if weather:
            advice = weather_clothing_advice(weather)
            st.caption(f"{weather['city']} · {weather['temperature_c']:.1f}°C · {weather['description']} — {advice['advice']}")

    if st.button("Generate outfits", type="primary", key="generate_outfits"):
        preferences = {"preferred_categories": [], "preferred_fabrics": [], "preferred_colours": []}
        recommendations = generate_outfit_combinations(
            items,
            occasion=None if occasion == "Any" else occasion,
            top_n=5,
            weather=weather,
            preferences=preferences,
            recently_worn_ids=get_recently_worn_item_ids(DATABASE_PATH, get_current_user_id(), limit=10),
        )
        st.session_state["recommendations"] = recommendations

    recommendations = st.session_state.get("recommendations", [])
    if not recommendations:
        st.markdown('<div style="padding:70px 0;text-align:center;color:#77736D">A selection will appear here after you generate outfits.</div>', unsafe_allow_html=True)
        return

    for rank, outfit in enumerate(recommendations, start=1):
        st.markdown('<div class="editorial-kicker">' + ("Editor's selection" if rank == 1 else f"Alternative {rank}") + '</div>', unsafe_allow_html=True)
        left, right = st.columns([1.45, 0.55], gap="large")
        with left:
            c = st.columns(len(outfit["items"]))
            for col, item in zip(c, outfit["items"]):
                with col:
                    if item.get("image_path") and Path(item["image_path"]).exists():
                        st.image(item["image_path"], use_container_width=True)
                    st.markdown(f"<div class='item-name'>{item['name']}</div><div class='item-detail'>{item['category']} · {item.get('dominant_color') or 'No colour'}</div>", unsafe_allow_html=True)
        with right:
            st.markdown(f"<h3>{outfit['reason']}</h3>", unsafe_allow_html=True)
            st.write("Selected for balance across style, weather, occasion and wardrobe repetition.")
            compatibility = outfit.get("compatibility_probability", 0.5)
            weather_score = outfit.get("weather_suitability", 0.5)
            st.markdown(f'<div class="score-line"><div><div class="item-detail">Compatibility</div><div class="score-value">{compatibility:.0%}</div></div><div><div class="item-detail">Weather</div><div class="score-value">{weather_score:.0%}</div></div></div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button("View details", key=f"details_{rank}"):
                st.session_state["selected_outfit"] = outfit
                st.session_state["selected_page"] = "Outfit History"
                st.rerun()
            if b2.button("Mark worn", key=f"worn_{rank}", type="primary"):
                record_outfit_worn(DATABASE_PATH, get_current_user_id(), outfit["item_ids"])
                st.success("Saved to wear history.")
        st.markdown("<hr>", unsafe_allow_html=True)


def render_feedback_history() -> None:
    st.markdown('<div class="editorial-kicker">Personal record</div>', unsafe_allow_html=True)
    st.markdown("# Outfit history")
    user_id = get_current_user_id()

    selected = st.session_state.get("selected_outfit")
    if selected:
        st.markdown('<div class="section-heading"><h2>Rate this outfit</h2></div>', unsafe_allow_html=True)
        rating = st.slider("Rating", 1, 5, 4)
        comment = st.text_area("Comment", placeholder="What worked, what would you change?")
        if st.button("Save rating", type="primary"):
            numeric_rating = rating
            record_outfit_feedback(DATABASE_PATH, user_id, selected["item_ids"], numeric_rating, comment)
            st.success("Rating saved.")

    history = get_outfit_history(DATABASE_PATH, user_id)
    st.markdown('<div class="section-heading"><h2>Recently worn</h2></div>', unsafe_allow_html=True)
    if not history:
        st.info("Nothing has been marked as worn yet.")
    else:
        for entry in history:
            st.markdown(f'<div style="display:flex;justify-content:space-between;border-top:1px solid #DDD8CF;padding:16px 0"><div><div class="item-name">{entry.get("item_names", "Outfit")}</div><div class="item-detail">Outfit look</div></div><div class="item-detail">{entry["worn_at"]}</div></div>', unsafe_allow_html=True)

    feedback = get_outfit_feedback(DATABASE_PATH, user_id)
    if feedback:
        st.markdown('<div class="section-heading"><h2>Previous ratings</h2></div>', unsafe_allow_html=True)
        for entry in feedback:
            st.markdown(f"<div style='padding:10px 0;border-top:1px solid #DDD8CF'>{entry['rating']} / 5 · {entry.get('comment') or 'No comment'}</div>", unsafe_allow_html=True)


def render_outfit_details() -> None:
    st.markdown("## Outfit details")
    outfit = st.session_state.get("selected_outfit")
    if not outfit:
        st.info("Select an outfit from Recommendations to view its details.")
        return

    st.markdown(f"### {outfit['reason']}")
    _outfit_images(outfit)
    c1, c2, c3 = st.columns(3)
    c1.metric("Compatibility", f"{outfit.get('compatibility_probability', 0.5):.0%}")
    c2.metric("Weather", f"{outfit.get('weather_suitability', 0.5):.0%}")
    c3.metric("Overall", f"{outfit['score']:.2f}")

    st.markdown("### Recommendation explanation")
    st.write(f"The outfit is valid and balanced as **{outfit['reason']}**.")
    st.write("It combines style compatibility, weather suitability, occasion fit, preferences, and a penalty for recently worn items.")

    st.markdown("### Item breakdown")
    for item in outfit["items"]:
        st.write(f"- **{item['name']}** — {item['category']}, {item.get('fabric') or 'fabric not set'}, {item.get('season') or 'season not set'}")


def render_history_details() -> None:
    st.markdown("## Outfit history details")
    history_entry = st.session_state.get("selected_history_entry")
    if not history_entry:
        st.info("Select an outfit from History to view its details.")
        return

    st.markdown(f"### Worn on {history_entry['worn_at']}")
    items = [next((i for i in st.session_state.get("wardrobe_items", []) if i["id"] == item_id), None) for item_id in history_entry["item_ids"]]
    _outfit_images({"items": items})

    st.markdown("### Feedback")
    if history_entry.get("rating"):
        st.write(f"**Rating:** {'★' * history_entry['rating']}{'☆' * (5-history_entry['rating'])}")
    else:
        st.write("**Rating:** Not yet rated")
    st.write(f"**Comment:** {history_entry.get('comment') or 'No comment'}")


def render_feedback_details() -> None:
    st.markdown("## Feedback details")
    feedback_entry = st.session_state.get("selected_feedback_entry")
    if not feedback_entry:
        st.info("Select a feedback entry to view its details.")
        return

    st.markdown(f"### Rated on {feedback_entry['rated_at']}")
    items = [next((i for i in st.session_state.get("wardrobe_items", []) if i["id"] == item_id), None) for item_id in feedback_entry["item_ids"]]
    _outfit_images({"items": items})

    st.markdown("### Feedback")
    st.write(f"**Rating:** {'★' * feedback_entry['rating']}{'☆' * (5-feedback_entry['rating'])}")
    st.write(f"**Comment:** {feedback_entry.get('comment') or 'No comment'}")


def render_weather_occasion() -> None:
    """Compatibility wrapper; weather controls are integrated into recommendations."""
    render_recommendations()
