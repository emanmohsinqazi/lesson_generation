import json
from supabase import create_client, Client
SUPABASE_URL = "https://qyebolohwjvtngkwgsay.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InF5ZWJvbG9od2p2dG5na3dnc2F5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDcxMzU4NzgsImV4cCI6MjA2MjcxMTg3OH0.h2wuh5S6DwJBWaBHrceelFHqvO1btBjzFV6i0awURsk"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
with open("captions_with_links.json", "r", encoding="utf-8") as f:
    data = json.load(f)

for key, value in data.items():
    title = key.split("[")[0].strip() if "[" in key else key
    url = value.get("link")
    captions = value.get("captions")

    response = supabase.table("videos").insert({
        "title": title,
        "url": url,
        "captions": captions
    }).execute()

    print(f"Inserted: {title} -> {url}")
