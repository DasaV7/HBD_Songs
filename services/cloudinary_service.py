import cloudinary
import cloudinary.uploader
import cloudinary.api


import streamlit as st

from datetime import datetime
from datetime import timedelta

from services.sheets_service import (
    get_spreadsheet
)

cloudinary.config(
    cloud_name=st.secrets["cloudinary"]["cloud_name"],
    api_key=st.secrets["cloudinary"]["api_key"],
    api_secret=st.secrets["cloudinary"]["api_secret"]
)

def upload_reel_to_cloudinary(
    reel_path,
    name
):

    result = cloudinary.uploader.upload_large(
        reel_path,
        resource_type="video",
        folder="birthday_reels",
        public_id=f"{name}_reel",
        overwrite=True
    )

    return result

def upload_post_to_cloudinary(
    image_path,
    name
):

    result = cloudinary.uploader.upload(
        image_path,
        folder="birthday_posts",
        public_id=f"{name}_post",
        overwrite=True
    )

    return result

def delete_cloudinary_asset(
    public_id,
    resource_type="image"
):

    try:

        result = cloudinary.uploader.destroy(
            public_id,
            resource_type=resource_type
        )

        return result

    except Exception as e:

        print(
            f"Delete failed: {public_id}"
        )

        print(e)

        return None

def cleanup_old_instagram_assets(
    days_old=3
):

    spreadsheet = get_spreadsheet()

    ws = spreadsheet.worksheet(
        "InstagramAssets"
    )

    records = ws.get_all_records()

    cutoff_date = (
        datetime.now()
        - timedelta(days=days_old)
    )

    deleted_count = 0

    for idx, row in enumerate(
        records,
        start=2
    ):

        try:

            if row.get("status") == "Deleted":
                continue

            created = datetime.strptime(
                row["created_date"],
                "%Y-%m-%d %H:%M:%S"
            )

            if created > cutoff_date:
                continue

            reel_id = row.get(
                "reel_public_id",
                ""
            )

            post_id = row.get(
                "post_public_id",
                ""
            )

            if reel_id:

                delete_cloudinary_asset(
                    reel_id,
                    resource_type="video"
                )

            if post_id:

                delete_cloudinary_asset(
                    post_id,
                    resource_type="image"
                )

            ws.update_cell(
                idx,
                5,
                "Deleted"
            )

            deleted_count += 1

        except Exception as e:

            print(
                f"Cleanup failed row {idx}: {e}"
            )

    return deleted_count



def get_all_cloudinary_assets():

    reels = cloudinary.api.resources(
        resource_type="video",
        type="upload",
        prefix="birthday_reels/",
        max_results=500
    )

    posts = cloudinary.api.resources(
        resource_type="image",
        type="upload",
        prefix="birthday_posts/",
        max_results=500
    )

    reel_assets = {}

    for item in reels.get("resources", []):

        public_id = item["public_id"]

        name = (
            public_id
            .replace("birthday_reels/", "")
            .replace("_reel", "")
        )

        reel_assets[name] = {
            "reel_url": item["secure_url"],
            "reel_public_id": public_id,
            "created_at": item["created_at"],
        }

    post_assets = {}

    for item in posts.get("resources", []):

        public_id = item["public_id"]

        name = (
            public_id
            .replace("birthday_posts/", "")
            .replace("_post", "")
        )

        post_assets[name] = {
            "post_url": item["secure_url"],
            "post_public_id": public_id,
            "created_at": item["created_at"],
        }

    return reel_assets, post_assets

    
