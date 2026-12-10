import os
import requests
import random
from dotenv import load_dotenv


class AssetManager:
    def __init__(self):
        load_dotenv()
        self.api_key = os.getenv("COVERR_API_KEY")
        if not self.api_key:
            raise RuntimeError(
                "COVERR_API_KEY is not set. Create a .env file or set the environment variable before running."
            )
        self.base_url = "https://api.coverr.co/videos"

        # Ensure download directory exists
        self.assets_dir = os.path.join(os.getcwd(), "assets", "video_clips")
        os.makedirs(self.assets_dir, exist_ok=True)

    def search_video(self, query, duration_min=4, vertical_only=True):
        """
        Searches Coverr for a free portrait video matching the query.
        Returns the download URL or None.
        """
        print(f"   🔍 Searching Coverr for: '{query}'...")

        filter_str = "is_vertical:true,is_premium:false" if vertical_only else "is_premium:false"
        params = {
            "api_key": self.api_key,
            "query": query,
            "urls": "true",
            "filter": filter_str,
            "page_size": 10,
        }

        try:
            response = requests.get(self.base_url, params=params, timeout=15)
            if response.status_code != 200:
                print(f"      ⚠️ Coverr API Error: {response.status_code}")
                return None

            data = response.json()
            hits = data.get("hits", [])

            if not hits:
                # Fallback 1: Try non-vertical free videos for the same query
                if vertical_only:
                    print(f"      ⚠️ No vertical clips for '{query}'. Broadening orientation...")
                    return self.search_video(query, duration_min=duration_min, vertical_only=False)

                # Fallback 2: Simplify multi-word query to its last keyword
                if " " in query:
                    simple_query = query.split()[-1]
                    print(f"      ⚠️ No results. Retrying with '{simple_query}'...")
                    return self.search_video(simple_query, duration_min=duration_min, vertical_only=True)
                return None

            # Prefer videos that aren't too short (at least duration_min seconds)
            valid_videos = [v for v in hits if v.get("duration", 0) >= duration_min]
            if not valid_videos:
                valid_videos = hits

            selected_video = random.choice(valid_videos)
            urls = selected_video.get("urls", {})
            download_link = urls.get("mp4_download") or urls.get("mp4")
            return download_link

        except Exception as e:
            print(f"      ❌ Error searching Coverr: {e}")
            return None

    def download_video(self, url, filename):
        """
        Downloads the video content to a local file.
        """
        save_path = os.path.join(self.assets_dir, filename)

        # Caching strategy
        if os.path.exists(save_path):
            return save_path

        try:
            with requests.get(url, stream=True, timeout=30) as r:
                r.raise_for_status()
                with open(save_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)
            return save_path
        except Exception as e:
            print(f"      ❌ Error downloading {filename}: {e}")
            return None

    def get_videos(self, script_data):
        """
        Downloads TWO videos per scene (A and B).
        Returns a list of tuples: [(path_a, path_b), (path_a, path_b), ...]
        """
        print("🎥 Starting Double-Feature Video Download...")
        video_pairs = []

        for scene in script_data:
            scene_id = scene["id"]

            # 1. Get Search Terms
            query_a = scene.get("visual_1", scene.get("keywords", "abstract"))
            query_b = scene.get("visual_2", query_a)

            # 2. Search & Download Clip A
            url_a = self.search_video(query_a)
            path_a = None
            if url_a:
                path_a = self.download_video(url_a, f"scene_{scene_id}_a.mp4")

            # 3. Search & Download Clip B
            url_b = self.search_video(query_b)
            path_b = None
            if url_b:
                path_b = self.download_video(url_b, f"scene_{scene_id}_b.mp4")

            # 4. Fallback Logic (Self-Healing)
            if not path_a and path_b:
                path_a = path_b
                print(f"      ⚠️ Scene {scene_id} Clip A missing. Using Clip B for both.")
            if not path_b and path_a:
                path_b = path_a
                print(f"      ⚠️ Scene {scene_id} Clip B missing. Using Clip A for both.")

            # 5. Final Check
            if path_a and path_b:
                video_pairs.append((path_a, path_b))
                print(f"   ✅ Scene {scene_id} Ready (A + B).")
            else:
                print(f"   ❌ Scene {scene_id} Completely Failed (No videos found).")
                video_pairs.append(None)

        return video_pairs


# --- TESTING ---
if __name__ == "__main__":
    manager = AssetManager()

    test_script = [
        {
            "id": 1,
            "visual_1": "cyberpunk city neon",
            "visual_2": "typing computer",
        }
    ]

    results = manager.get_videos(test_script)
    print("🎥 Assets Downloaded:", results)
