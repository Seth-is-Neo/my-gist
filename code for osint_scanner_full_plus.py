import os, re, time, requests
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bs4 import BeautifulSoup
from datetime import datetime
from io import BytesIO
from PIL import Image
import imagehash
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as PDFImage
from reportlab.lib.styles import getSampleStyleSheet

# ================= CONFIG =================
USERNAMES = ["exampleuser"]
OUTPUT_DIR = "osint_output"
EVIDENCE_FILE = "financial_evidence.csv"
HEADERS = {"User-Agent": "Mozilla/5.0"}

PLATFORMS = {
    "Twitter": "https://twitter.com/{}",
    "TikTok": "https://www.tiktok.com/@{}",
    "GitHub": "https://github.com/{}",
    "Reddit": "https://www.reddit.com/user/{}"
}

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ================= UTILITIES =================
def expand_username(u):
    b = u.lower().replace(".", "").replace("_", "")
    return list(set([b, f"{b}_fx", f"{b}_crypto", f"{b}.invest", f"{b}87"]))

def extract_links(t):
    return re.findall(r"https?://[^\s]+", t or "")

def extract_financial(t):
    venmo = re.findall(r"@[\w\d_]{3,}", t or "")
    cash = re.findall(r"\$[A-Za-z][\w\d_]{2,}", t or "")
    return list(set(venmo + cash))

def hash_image(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        img = Image.open(BytesIO(r.content))
        return str(imagehash.phash(img))
    except:
        return ""

# ================= OSINT SCAN =================
rows, texts = [], []

for u in USERNAMES:
    for name in expand_username(u):
        for p, tpl in PLATFORMS.items():
            url = tpl.format(name)
            try:
                r = requests.get(url, headers=HEADERS, timeout=10)
                if r.status_code != 200: continue
                soup = BeautifulSoup(r.text, "lxml")
                meta = soup.find("meta", {"name": "description"})
                bio = meta["content"] if meta else ""
                links = extract_links(bio)
                financial = extract_financial(bio)
                img = soup.find("img")
                img_hash = hash_image(img["src"]) if img else ""
                texts.append(bio)
                rows.append({
                    "username": name,
                    "platform": p,
                    "url": url,
                    "bio": bio,
                    "links": ", ".join(links),
                    "financial_handles": ", ".join(financial),
                    "image_hash": img_hash,
                    "timestamp_utc": datetime.utcnow()
                })
                time.sleep(2)
            except:
                pass

df = pd.DataFrame(rows)
df["duplicate_image"] = df["image_hash"].duplicated(keep=False)

# ================= VICTIM EVIDENCE =================
victim_df = pd.read_csv(EVIDENCE_FILE) if os.path.exists(EVIDENCE_FILE) else pd.DataFrame()

# ================= NETWORK GRAPH =================
G = nx.Graph()

for _, r in df.iterrows():
    acc = f"{r['platform']}:{r['username']}"
    G.add_node(acc, type="account")

for _, r in df.iterrows():
    for h in r["financial_handles"].split(","):
        if h.strip():
            G.add_node(h.strip(), type="financial")
            G.add_edge(acc, h.strip())

for _, r in victim_df.iterrows():
    G.add_node(r["handle"], type="financial")
    G.add_node("Victim Transaction", type="victim")
    G.add_edge("Victim Transaction", r["handle"])

plt.figure(figsize=(16,12))
pos = nx.spring_layout(G, seed=42)
nx.draw(G, pos, with_labels=True, font_size=8)
plt.savefig(os.path.join(OUTPUT_DIR, "network_graph.png"))
plt.close()

df.to_csv(os.path.join(OUTPUT_DIR, "osint_results.csv"), index=False)

# ================= PDF REPORT =================
pdf = SimpleDocTemplate(os.path.join(OUTPUT_DIR, "osint_investigation_report.pdf"))
styles = getSampleStyleSheet()
story = []

story.append(Paragraph("<b>OSINT Scam Investigation Report</b>", styles["Title"]))
story.append(Spacer(1, 12))

story.append(Paragraph(
"This report documents publicly available OSINT findings and victim-provided financial evidence. "
"No private systems, IP addresses, or restricted data were accessed.", styles["Normal"]
))

story.append(Spacer(1, 12))
story.append(Paragraph("<b>Key Findings</b>", styles["Heading2"]))
story.append(Paragraph(f"Accounts analyzed: {len(df)}", styles["Normal"]))
story.append(Paragraph(f"Victim financial entries: {len(victim_df)}", styles["Normal"]))

story.append(Spacer(1, 12))
story.append(Paragraph("<b>Network Correlation Graph</b>", styles["Heading2"]))
story.append(PDFImage(os.path.join(OUTPUT_DIR, "network_graph.png"), width=400, height=300))

pdf.build(story)

print("Scan complete.")
print("CSV, PNG, and PDF saved to osint_output/")
