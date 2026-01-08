import os
import re
import time
import requests
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use('Agg')  # ensures PNG can be saved without GUI
import matplotlib.pyplot as plt
from bs4 import BeautifulSoup
from datetime import datetime
from PIL import Image
from io import BytesIO
import imagehash
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ===================== CONFIG =====================
USERNAMES = ["exampleuser"]  # Change target usernames here
OUTPUT_DIR = "osint_output"
HEADERS = {"User-Agent": "Mozilla/5.0"}

PLATFORMS = {
    "GitHub": "https://github.com/{}",
    "Reddit": "https://www.reddit.com/user/{}",
    "Twitter": "https://twitter.com/{}",
    "TikTok": "https://www.tiktok.com/@{}"
}

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ===================== UTILITIES =====================
def expand_username(username):
    base = username.lower().replace(".", "").replace("_", "")
    return list(set([
        username.lower(),
        base,
        f"{base}_crypto",
        f"{base}_fx",
        f"{base}.invest",
        f"{base}87"
    ]))

def extract_links(text):
    if not text:
        return []
    return list(set(re.findall(r"https?://[^\s]+", text)))

def extract_handles(text):
    if not text:
        return []
    telegram = re.findall(r"@[\w\d_]{4,}", text)
    whatsapp = re.findall(r"\+\d{10,15}", text)
    return telegram + whatsapp

def hash_image_from_url(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        img = Image.open(BytesIO(r.content))
        return str(imagehash.phash(img))
    except:
        return ""

def stylometry_similarity(texts):
    clean = [t.lower() for t in texts if t]
    if len(clean) < 2:
        return None
    vectorizer = TfidfVectorizer(ngram_range=(2,3))
    tfidf = vectorizer.fit_transform(clean)
    return cosine_similarity(tfidf)

def infer_timezone(timestamps):
    if not timestamps:
        return "Unknown"
    hours = [t.hour for t in timestamps]
    avg = sum(hours) / len(hours)
    if avg <= 6:
        return "Asia / Africa"
    elif avg <= 12:
        return "Europe / Africa"
    elif avg <= 18:
        return "Europe / Americas"
    return "Americas"

def calculate_scam_score(row):
    score = 0
    if row.get("duplicate_image", False):
        score += 30
    if row.get("stylometry_score", 0) > 0.85:
        score += 25
    if row.get("handles"):
        score += 15
    if row.get("links"):
        score += 15
    if "crypto" in row.get("bio", "").lower() or "invest" in row.get("bio", "").lower():
        score += 15
    return min(score, 100)

# ===================== SCAN =====================
results = []
all_texts = []

expanded = []
for u in USERNAMES:
    expanded.extend(expand_username(u))
expanded = list(set(expanded))

for username in expanded:
    for platform, url_template in PLATFORMS.items():
        url = url_template.format(username)
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                continue

            soup = BeautifulSoup(r.text, "lxml")
            bio = soup.find("meta", {"name": "description"})
            bio_text = bio["content"] if bio else ""

            links = extract_links(bio_text)
            handles = extract_handles(bio_text)

            img_hash = ""
            img = soup.find("img")
            if img and img.get("src"):
                img_hash = hash_image_from_url(img["src"])

            all_texts.append(bio_text)

            results.append({
                "username": username,
                "platform": platform,
                "url": url,
                "bio": bio_text,
                "links": ", ".join(links),
                "handles": ", ".join(handles),
                "image_hash": img_hash,
                "timestamp_utc": datetime.utcnow(),
            })

            time.sleep(2)

        except Exception:
            pass

df = pd.DataFrame(results)
df["duplicate_image"] = df["image_hash"].duplicated(keep=False)

sim = stylometry_similarity(all_texts)
df["stylometry_score"] = sim.max(axis=1) if sim is not None else 0
df["timezone_inference"] = infer_timezone(list(df["timestamp_utc"]))
df["scam_confidence_score"] = df.apply(calculate_scam_score, axis=1)

# ===================== NETWORK GRAPH =====================
G = nx.Graph()
for _, r in df.iterrows():
    node = f"{r['platform']}:{r['username']}"
    G.add_node(node, score=r["scam_confidence_score"])
    for h in r["handles"].split(","):
        if h.strip():
            G.add_edge(node, h.strip())
    for l in r["links"].split(","):
        if l.strip():
            G.add_edge(node, l.strip())

# Ensure graph renders properly even if few nodes
plt.figure(figsize=(14,10))
if len(G.nodes) > 0:
    pos = nx.spring_layout(G, k=0.5, seed=42)
    nx.draw(G, pos, with_labels=True,
            node_size=[G.nodes[n].get("score",10)*20 for n in G.nodes],
            font_size=8)
else:
    plt.text(0.5, 0.5, "No nodes to display", ha="center", va="center", fontsize=14)
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, "network_graph.png"), format='png')
plt.close()

# ===================== SAVE CSV =====================
df.to_csv(os.path.join(OUTPUT_DIR, "osint_results.csv"), index=False)

print("Scan complete.")
print(f"CSV saved to: {OUTPUT_DIR}\\osint_results.csv")
print(f"Network graph saved to: {OUTPUT_DIR}\\network_graph.png")
