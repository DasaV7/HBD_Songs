import streamlit as st
import asyncio
import os
import time
import uuid
from datetime import datetime

from services.lyrics_service import generate_lyrics
from services.audio_service import generate_audio
from services.video_service import create_video, create_ambient_loop
from services.youtube_service import upload_video
from services.youtube_service import upload_short
from services.youtube_service import FULL_VIDEO_PLAYLISTS
from services.sheets_service import (
    get_stats,
    select_next_names,
    remove_name_from_remaining,
    add_to_history,
    reset_remaining_from_master,
    register_user,
    authenticate_user,
    add_video_request,
    get_user_details,
    add_instagram_queue,
    instagram_queue_names,
    get_pending_instagram_uploads,
    update_instagram_reel_status,
    update_instagram_post_status
)
from services.notification_service import (
    send_email_notification,
    #send_whatsapp_notification
)
from services.insta_service import (
    publish_instagram_reel,
    publish_instagram_post,
    build_caption
)
from services.cloudinary_service import (
    upload_reel_to_cloudinary,
    upload_post_to_cloudinary
)

from services.special_video_ui import render_name_wish_tab, render_relationship_tab
from services.retitle_service import render_retitle_panel
from services.reels_service import (
    create_instagram_reel,
    create_instagram_post
)

os.makedirs("generated", exist_ok=True)

# ====================== PAGE CONFIG ======================
st.set_page_config(
    page_title="Birthday Video Generator",
    page_icon="🎂",
    layout="centered",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-title {font-size: 2.2rem; font-weight: 700; text-align: center; margin-bottom: 0.2rem;}
    .sub-title {text-align: center; color: #888; margin-bottom: 1.5rem;}
    .stButton>button {border-radius: 8px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)

# ====================== LOGIN / REGISTRATION ======================

def check_login():

    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False

    if "role" not in st.session_state:
        st.session_state.role = None

    if "user_id" not in st.session_state:
        st.session_state.user_id = None

    if "email" not in st.session_state:
        st.session_state.email = None

    if "first_name" not in st.session_state:
        st.session_state.first_name = None

    if st.session_state.logged_in:
        return True

    st.markdown(
        '<div class="main-title">🎂 Birthday Video Generator</div>',
        unsafe_allow_html=True
    )

    login_tab, register_tab = st.tabs(
        ["🔐 Login", "📝 Register"]
    )

    # ================= LOGIN =================

    with login_tab:

        with st.form("login_form"):

            email = st.text_input("Email")

            password = st.text_input(
                "Password",
                type="password"
            )

            login_submit = st.form_submit_button(
                "Login",
                use_container_width=True
            )

            if login_submit:

                result = authenticate_user(
                    email,
                    password
                )

                if result["success"]:

                    st.session_state.logged_in = True
                    st.session_state.role = result["role"]
                    st.session_state.user_id = result["user_id"]
                    st.session_state.email = result["email"]
                    st.session_state.first_name = result["first_name"]

                    st.success(
                        f"Welcome {result['first_name']}"
                    )

                    st.rerun()

                else:

                    st.error(
                        "Invalid email or password."
                    )

    # ================= REGISTER =================

    with register_tab:

        with st.form("registration_form"):

            first_name = st.text_input(
                "First Name *"
            )

            last_name = st.text_input(
                "Last Name *"
            )

            email = st.text_input(
                "Email *"
            )

            phone = st.text_input(
                "Phone Number"
            )

            age = st.number_input(
                "Age",
                min_value=0,
                max_value=120,
                value=18
            )

            gender = st.selectbox(
                "Gender",
                [
                    "Male",
                    "Female",
                    "Non-Binary",
                    "Prefer Not To Disclose"
                ]
            )

            password = st.text_input(
                "Password *",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password *",
                type="password"
            )

            whatsapp_consent = st.checkbox(
                "I agree to receive video links via WhatsApp"
            )

            terms_accepted = st.checkbox(
                """
                I confirm that:

                • I own or have permission to use submitted content

                • I understand videos may be uploaded to YouTube

                • AI-generated media may be included

                • I accept the Terms & Conditions
                """
            )

            register_submit = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

            if register_submit:

                if not terms_accepted:

                    st.error(
                        "You must accept the terms."
                    )

                elif password != confirm_password:

                    st.error(
                        "Passwords do not match."
                    )

                elif len(password) < 6:

                    st.error(
                        "Password must be at least 6 characters."
                    )

                else:

                    success, message = register_user(
                        first_name,
                        last_name,
                        email,
                        phone,
                        age,
                        gender,
                        password,
                        whatsapp_consent
                    )

                    if success:

                        st.success(
                            """
                            Registration successful.
                            Please login.
                            """
                        )

                    else:

                        st.error(message)

    st.stop()


check_login()

# ====================== HEADER ======================
st.markdown('<div class="main-title">🎂 Birthday Video Generator</div>', unsafe_allow_html=True)
#st.markdown(f'<div class="sub-title">Logged in as: <b>{st.session_state.role.upper()}</b></div>', unsafe_allow_html=True)
st.markdown(f'''<div class="sub-title">Welcome <b>{st.session_state.first_name}</b>&nbsp; | &nbsp;Role: <b>{st.session_state.role.upper()}</b></div>''',unsafe_allow_html=True)

if st.sidebar.button("Logout"):

    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.email = None
    st.session_state.first_name = None

    st.rerun()

# ====================== SESSION STATE ======================
if "batch_running" not in st.session_state:
    st.session_state.batch_running = False
if "batch_names" not in st.session_state:
    st.session_state.batch_names = []
if "batch_index" not in st.session_state:
    st.session_state.batch_index = 0
if "batch_results" not in st.session_state:
    st.session_state.batch_results = []
if "current_video" not in st.session_state:
    st.session_state.current_video = None
if "stop_batch" not in st.session_state:
    st.session_state.stop_batch = False
if "stats" not in st.session_state:
    st.session_state.stats = {"master": 0, "remaining": 0, "history": 0}

# ====================== SIDEBAR ======================
with st.sidebar:
    st.header("📋 Name Lists")

    # Safer: only refresh when button is clicked
    if st.button("🔄 Refresh Stats"):
        try:
            st.session_state.stats = get_stats()
            st.success("Stats updated!")
        except Exception as e:
            st.error(f"Failed to refresh: {e}")

    stats = st.session_state.stats
    st.metric("Master List", stats.get("master", 0))
    st.metric("Remaining", stats.get("remaining", 0))
    st.metric("History (Uploaded)", stats.get("history", 0))

    if st.session_state.role == "admin":
        st.markdown("---")
        if st.button("🔄 Reset Remaining from Master"):
            try:
                count = reset_remaining_from_master()
                st.session_state.stats = get_stats()  # refresh after reset
                st.success(f"Reset done! {count} names copied.")
                time.sleep(1)
                st.rerun()
            except Exception as e:
                st.error(str(e))

# ====================== TABS ======================
if st.session_state.role == "admin":

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🚀 Manual Batch",
        "⏰ Daily Auto Mode",
        "📱 Instagram Queue",
        "🌟 Name Wish Video",
        "💝 Relationship Song"
    ])
else:
    tab1 = st.container()
    tab2 = None

# ====================== MANUAL BATCH ======================
with tab1:
    st.markdown("### Manual Batch Processing")

    names_input = st.text_area("Enter names (one per line)", height=140, placeholder="Vikram\nSai\nAbhinav")

    col1, col2, col3 = st.columns(3)
    with col1:
        max_videos = st.selectbox("Number of videos", [2, 5, 10], index=0, key="manual_max")
    with col2:
    
        if st.session_state.role == "admin":
    
            auto_upload = st.selectbox(
                "Auto Upload",
                ["Enabled", "Disabled"],
                index=0,
                key="manual_upload"
            )
    
        else:
    
            auto_upload = "Enabled"
    
            st.info(
                "Auto Upload is required for user accounts."
            )
    with col3:
        repeats = st.selectbox("Length Multiplier", [1, 2, 3], index=0, key="manual_repeats")

    one_hour_help = "Admin only. Renders a 60-minute screensaver version and uploads it to Elegant Birthday Screensavers."
    include_one_hour = False
    if st.session_state.role == "admin":
        include_one_hour = st.checkbox(
            "🎞️ Also create & upload 1-hour screensaver",
            value=False,
            key="manual_one_hour",
            help=one_hour_help,
        )

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        start_btn = st.button("🚀 Start Batch", type="primary", use_container_width=True,
                              disabled=st.session_state.batch_running, key="start_manual")
    with col_b:
        if st.button("🛑 Stop", use_container_width=True, key="stop_manual"):
            st.session_state.stop_batch = True
            st.session_state.batch_running = False
    with col_c:
        if st.button("🗑️ Clear Results", use_container_width=True, key="clear_manual"):
            st.session_state.batch_results = []
            st.session_state.current_video = None
            st.session_state.batch_index = 0
            st.rerun()

    if start_btn:
        names = [n.strip() for n in names_input.strip().split("\n") if n.strip()]
        if not names:
            st.error("Please enter at least one name.")
            st.stop()
        try:

            from services.cloudinary_service import (
                cleanup_old_instagram_assets
            )
        
            deleted = cleanup_old_instagram_assets(
                days_old=3
            )
        
            if deleted > 0:
        
                st.info(
                    f"Cloudinary cleanup removed "
                    f"{deleted} old assets."
                )
        
        except Exception as e:
        
            st.warning(
                f"Cloudinary cleanup failed: {e}"
            )

        st.session_state.batch_names = names[:max_videos]
        st.session_state.batch_index = 0
        st.session_state.batch_results = []
        st.session_state.batch_running = True
        st.session_state.stop_batch = False
        st.session_state.current_video = None
        st.session_state.auto_upload = (auto_upload == "Enabled")
        st.session_state.repeats = repeats
        st.session_state.is_daily_mode = False
        st.session_state.include_one_hour = include_one_hour and st.session_state.role == "admin"
        st.rerun()

# ====================== DAILY AUTO MODE (Admin only) ======================
if st.session_state.role == "admin" and tab2 is not None:
    with tab2:
        st.markdown("### Daily Automatic Mode")
        st.info("Takes next 2 names from Google Sheet → generates + uploads → moves to History.")

        col1, col2 = st.columns(2)
        with col1:
            auto_repeats = st.selectbox("Video Length", [1, 2, 3], index=0, key="auto_repeats")
        with col2:
            delay_minutes = st.number_input(
                "Delay between videos (minutes)",
                min_value=0,
                max_value=60,
                value=15,
                step=1,
                help="Set 0 for no waiting time"
            )

        st.write(f"**Remaining Names:** `{stats.get('remaining', 0)}`")

        include_one_hour_daily = st.checkbox(
            "🎞️ Also create & upload 1-hour screensaver",
            value=False,
            key="auto_one_hour",
            help="Admin only. Renders a 60-minute screensaver version and uploads it to Elegant Birthday Screensavers.",
        )

        if st.button("▶️ Run Daily Auto Batch Now", type="primary", use_container_width=True):
            today_names = select_next_names(count=2)
            if not today_names:
                st.error("No names left in Remaining sheet.")
                st.stop()

            st.session_state.batch_names = today_names
            st.session_state.batch_index = 0
            st.session_state.batch_results = []
            st.session_state.batch_running = True
            st.session_state.stop_batch = False
            st.session_state.current_video = None
            st.session_state.auto_upload = True
            st.session_state.repeats = auto_repeats
            st.session_state.is_daily_mode = True
            st.session_state.include_one_hour = include_one_hour_daily
            st.session_state.delay_minutes = delay_minutes
            st.rerun()

# ========================================
# SPECIAL VIDEOS (Admin only)
# ========================================
if st.session_state.role == "admin":
    with tab4:
        render_name_wish_tab()
    with tab5:
        render_relationship_tab()

    render_retitle_panel()

# ========================================
# INSTAGRAM QUEUE
# ========================================

if st.session_state.role == "admin":

    with tab3:

        st.markdown(
            "### Instagram Upload Queue"
        )

        try:

            pending_rows = (
                get_pending_instagram_uploads()
            )

            st.write(
                f"Pending uploads: "
                f"{len(pending_rows)}"
            )

            if pending_rows:

                st.dataframe(
                    pending_rows,
                    use_container_width=True
                )

            else:

                st.success(
                    "No pending Instagram uploads."
                )

        except Exception as e:

            st.error(str(e))
    if pending_rows:
    
        names = [
            r["name"]
            for r in pending_rows
        ]
    
        selected_name = st.selectbox(
            "Select Reel",
            names
        )
        if st.button(
            "🔄 Scan Cloudinary For Missing Items"
        ):
            from services.cloudinary_service import (
                get_all_cloudinary_assets
            )
            
            reels, posts = get_all_cloudinary_assets()
            
            existing = instagram_queue_names()
            
            added = 0
            
            for name, reel in reels.items():
            
                if name in existing:
                    continue
            
                post = posts.get(name)
            
                add_instagram_queue(
                    name=name,
                
                    youtube_link="",
                
                    reel_public_id=reel["reel_public_id"],
                    reel_public_url=reel["reel_url"],
                
                    post_public_id=(
                        post["post_public_id"]
                        if post else ""
                    ),
                
                    post_public_url=(
                        post["post_url"]
                        if post else ""
                    )
                )

            
                added += 1
            
            st.success(
                f"{added} missing entries added."
            )

        if st.button(
            "🧪 Test Upload Reel"
        ):
    
            row = next(
                r for r in pending_rows
                if r["name"] == selected_name
            )
    
            try:
    
                instagram_url = (
                    publish_instagram_reel(
                        row["reel_public_url"],
                        build_caption(
                            row["name"],
                            row["youtube_link"]
                        )
                    )
                )
    
                update_instagram_reel_status(
                    selected_name,
                    "Uploaded",
                    instagram_url
                )
    
                st.success(
                    "Reel Uploaded"
                )
    
            except Exception as e:
    
                update_instagram_reel_status(
                    selected_name,
                    "Failed",
                    error=str(e)
                )
    
                st.error(str(e))
                
    if st.button(
            "🚀 Upload All Pending Reels & Posts"
        ):
        
            reel_success = 0
            post_success = 0
            failed_count = 0
        
            for row in pending_rows:
        
                name = row["name"]
        
                caption = build_caption(
                    name,
                    row.get(
                        "youtube_link",
                        ""
                    )
                )
        
                # ====================================
                # REEL
                # ====================================
        
                try:
        
                    if str(
                        row.get(
                            "reel_status",
                            ""
                        )
                    ).lower() != "uploaded":
        
                        instagram_reel_url = (
                            publish_instagram_reel(
                                row["reel_public_url"],
                                caption
                            )
                        )
        
                        update_instagram_reel_status(
                            name,
                            "Uploaded",
                            instagram_reel_url,
                            ""
                        )
        
                        reel_success += 1
        
                except Exception as e:
        
                    update_instagram_reel_status(
                        name,
                        "Failed",
                        "",
                        str(e)
                    )
        
                    failed_count += 1
        
                # ====================================
                # POST
                # ====================================
        
                try:
        
                    if str(
                        row.get(
                            "post_status",
                            ""
                        )
                    ).lower() != "uploaded":
        
                        instagram_post_url = (
                            publish_instagram_post(
                                row["post_public_url"],
                                caption
                            )
                        )
        
                        update_instagram_post_status(
                            name,
                            "Uploaded",
                            instagram_post_url,
                            ""
                        )
        
                        post_success += 1
        
                except Exception as e:
        
                    update_instagram_post_status(
                        name,
                        "Failed",
                        "",
                        str(e)
                    )
        
                    failed_count += 1
        
            st.success(
                f"""
        ✅ Reels Uploaded: {reel_success}
        
        ✅ Posts Uploaded: {post_success}
        
        ❌ Failed: {failed_count}
        """
            )
        
            st.rerun()


# ====================== BATCH PROCESSING ENGINE ======================
if st.session_state.batch_running and not st.session_state.stop_batch:

    names = st.session_state.batch_names
    idx = st.session_state.batch_index
    current_repeats = st.session_state.get("repeats", 1)
    is_daily = st.session_state.get("is_daily_mode", False)

    if idx >= len(names):
        uploaded_count = sum(1 for r in st.session_state.batch_results if "Uploaded successfully" in r.get("status", ""))
        st.success(f"""
        ### Batch Completed!
        - Processed: **{len(st.session_state.batch_results)}**
        - Successfully uploaded: **{uploaded_count}**
        """)
        st.balloons()
        st.session_state.batch_running = False
        st.session_state.is_daily_mode = False
        st.rerun()

    current_name = names[idx]
    personalized_message = f"Happy Birthday {current_name}!"

    st.markdown(f"### Processing {idx + 1} of {len(names)}: `{current_name}`")
    st.progress(idx / max(len(names), 1))

    if st.session_state.current_video and os.path.exists(st.session_state.current_video):
        with st.expander("Previous Video", expanded=False):
            st.video(st.session_state.current_video)

    try:
        with st.status(f"Generating **{current_name}**...", expanded=True) as s:
            st.write("Creating lyrics & audio...")
            lyrics = generate_lyrics(current_name, personalized_message)
            safe_name = "".join(
                c for c in current_name if c.isalnum() or c in (" ", "_", "-")
            ).replace(" ", "_")
            generation_id = uuid.uuid4().hex[:8]
            audio_file = f"generated/{safe_name}_{generation_id}.mp3"
            asyncio.run(generate_audio(lyrics, audio_file))
            time.sleep(0.3)
        
            st.write("Rendering video...")
            video_path, used_files = create_video(
                current_name,
                personalized_message,
                audio_file,
                repeats=current_repeats
            )
            if used_files.get("overlays"):
                st.write(f"Animated overlay: {used_files['overlays'][0]}")
            for warning in used_files.get("overlay_warnings", []):
                st.warning(f"Overlay skipped: {warning}")
            st.write("Creating Instagram Reel...")
            reel_path = create_instagram_reel(
                current_name,
                audio_file
            )
            
            st.write("Creating Instagram Post...")
            
            post_path = create_instagram_post(
                current_name
            )
            s.update(label="Video ready", state="complete")
        
        # ===== Generate Thumbnail AFTER the status block (safer) =====
        thumb_path = None
        try:
            from services.youtube_service import create_thumbnail
            thumb_path = f"generated/{safe_name}_{generation_id}_thumbnail.jpg"
            create_thumbnail(current_name, output_path=thumb_path)
        except Exception as e:
            st.warning(f"Thumbnail skipped: {e}")

        link = None
        shorts_link = None

        instagram_reel_url = None
        instagram_post_url = None

        upload_status = "⏸️ Skipped"
        upload_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if st.session_state.get("auto_upload", True):
            with st.status("Uploading to YouTube...", expanded=True) as s:
                try:
                    link = upload_video(
                        video_path,
                        f"Happy Birthday {current_name}",
                        personalized_message,
                        name=current_name,
                        thumbnail_path=thumb_path,
                        chapters=used_files.get("chapters"),
                    )
                    # ==========================
                    # Upload YouTube Shorts
                    # ==========================
                    
                    
                    
                    try:
                    
                        shorts_link = upload_short(
                    
                            reel_path,
                    
                            f"Happy Birthday {current_name} Song 🎂 Birthday Wish #Shorts",
                    
                            f"""
                    Happy Birthday {current_name}!
                    
                    Watch the full birthday video here:
                    {link}
                    
                    Want a 1-hour version? Comment on the full video on YouTube and ask for it!
                    
                    #Shorts
                    #HappyBirthday
                    #BirthdayVideo
                    """
                        )
                    
                        st.success(
                            "📱 YouTube Shorts uploaded"
                        )
                    
                    except Exception as e:
                    
                        st.warning(
                            f"Shorts upload failed: {e}"
                        )
                    upload_status = "✅ Uploaded successfully"

                    # ==========================
                    # Upload 1-hour screensaver loop (admin opt-in only)
                    # ==========================
                    if st.session_state.get("include_one_hour") and st.session_state.role == "admin":
                        try:
                            loop_path = create_ambient_loop(video_path, minutes=60)
                            loop_link = upload_video(
                                loop_path,
                                f"1 Hour Birthday Screensaver for {current_name}",
                                personalized_message,
                                name=current_name,
                                thumbnail_path=thumb_path,
                                video_title=f"1 Hour Birthday Screensaver for {current_name} | Relaxing 4K Ambience",
                                playlist_titles=FULL_VIDEO_PLAYLISTS[:1],
                                post_comment=False,
                                add_one_hour_note=False,
                            )
                            st.success(f"🎞️ 1-hour screensaver uploaded: {loop_link}")
                        except Exception as e:
                            st.warning(f"1-hour screensaver upload skipped: {e}")
                    
                    # Always log to History
                    add_to_history(current_name, link or "")
                    try:
                        add_video_request(
                            st.session_state.user_id,
                            st.session_state.email,
                            current_name,
                            personalized_message,
                            os.path.basename(video_path),
                            link or "",
                            "Uploaded"
                        )
                    
                    except Exception as e:
                    
                        st.warning(
                            f"Video request log failed: {e}"
                        )
                        
                    try:
                        send_email_notification(
                            st.session_state.email,
                            current_name,
                            link
                        )
                    
                        st.success(
                            f"📧 Email sent to {st.session_state.email}"
                        )
                    
                    except Exception as e:
                        st.warning(
                            f"Notification failed: {e}"
                        )
                    # Only remove from Remaining in Daily mode
                    if is_daily:
                        remove_name_from_remaining(current_name)

                    s.update(label="Uploaded + History updated", state="complete")
                except Exception as e:
                    upload_status = f"❌ Upload failed: {e}"
                    s.update(label="Upload failed", state="error")
                # ===== Instagram Upload (after YouTube success) =====
                instagram_reel_url = None
                instagram_post_url = None
                
                if link and st.session_state.get("auto_upload", True):
                
                    try:
                        caption = build_caption(current_name, link)
                
                        # 1. Upload to Cloudinary
                        st.write("Uploading Reel to Cloudinary...")
                        reel_result = upload_reel_to_cloudinary(reel_path, current_name)
                        reel_public_url = reel_result["secure_url"]
                        st.write(f"Cloudinary Reel URL: {reel_public_url}")
                
                        st.write("Uploading Post to Cloudinary...")
                        post_result = upload_post_to_cloudinary(post_path, current_name)
                        post_public_url = post_result["secure_url"]
                        st.write(f"Cloudinary Post URL: {post_public_url}")
                        add_instagram_queue(
                            current_name,
                            link,
                        
                            reel_result["public_id"],
                            reel_result["secure_url"],
                        
                            post_result["public_id"],
                            post_result["secure_url"]
                        )


                        # 2. Publish to Instagram
                        st.write("Publishing Instagram Reel...")
                        instagram_reel_url = publish_instagram_reel(reel_public_url, caption)
                        st.success(f"Instagram Reel published: {instagram_reel_url}")
                
                        st.write("Publishing Instagram Post...")
                        instagram_post_url = publish_instagram_post(post_public_url, caption)
                        st.success(f"Instagram Post published: {instagram_post_url}")
                
                    except Exception as e:
                        st.error("Instagram upload failed")
                        st.exception(e)          # ← shows the full error
        
        result = {
            "name": current_name,
            "video_path": video_path,
            "thumbnail_path": thumb_path,
            "reel_path": reel_path,
            "post_path": post_path,
            "link": link,
            "shorts_link": shorts_link,
            "status": upload_status,
            "upload_time": upload_time
        }
        st.session_state.batch_results.append(result)
        st.session_state.current_video = video_path
        st.session_state.batch_index += 1

        st.success(f"Finished: **{current_name}**")
        st.video(video_path)
        st.write(upload_status)

        if is_daily and idx + 1 < len(names):
            delay = st.session_state.get("delay_minutes", 15) * 60
            st.warning(f"Waiting {st.session_state.get('delay_minutes', 15)} minutes...")
            time.sleep(delay)

        time.sleep(1.5)
        st.rerun()

    except Exception as e:
        st.error(f"Error on {current_name}: {e}")
        result = {
            "name": current_name,
            "video_path": None,
            "link": None,
            "status": f"❌ Error: {str(e)}",
            "upload_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        st.session_state.batch_results.append(result)
        st.session_state.batch_index += 1
        time.sleep(2)
        st.rerun()

# ====================== RESULTS ======================
if st.session_state.batch_results:
    st.markdown("---")
    st.markdown("### Results")

    for res in st.session_state.batch_results:
        st.markdown(f"#### {res['name']} — {res['status']}")

        #col1, col2 = st.columns(2)
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.markdown("**Video Preview**")
            if res.get("video_path") and os.path.exists(res["video_path"]):
                st.video(res["video_path"])
            else:
                st.info("Video not available")

        with col2:
            st.markdown("**Thumbnail Preview**")
            thumb_path = res.get("thumbnail_path")
            if thumb_path and os.path.exists(thumb_path):
                st.image(thumb_path, use_container_width=True)
            else:
                st.info("Thumbnail not available")
        with col3:
        
            st.markdown("**Instagram Reel**")
        
            reel_path = res.get("reel_path")
        
            if reel_path and os.path.exists(reel_path):
        
                st.video(reel_path)
        
            else:
        
                st.info("Reel not available")
        with col4:
            st.markdown("**Instagram Post**")
            post_path = res.get("post_path")
            if post_path and os.path.exists(post_path):
                st.image(
                    post_path,
                    use_container_width=True
                )
            else:
                st.info("Post not available")
        if res.get("link"):
            st.markdown(f"[▶ Watch on YouTube]({res['link']})")
        if res.get("shorts_link"):
            st.markdown(
                f"{res['shorts_link']}"
            )

        st.markdown("---")

    # Status Table
    st.markdown("#### Upload Status Table")
    table_data = []
    for res in st.session_state.batch_results:
        table_data.append({
            "Name": res["name"],
            "Status": res["status"],
            "Date & Time": res.get("upload_time", "-"),
            "YouTube Link": res["link"] if res.get("link") else "-"
        })

    st.dataframe(
        table_data,
        use_container_width=True,
        column_config={
            "YouTube Link": st.column_config.LinkColumn("YouTube Link")
        }
    )
